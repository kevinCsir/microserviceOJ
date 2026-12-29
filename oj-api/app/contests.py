from datetime import timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

from .database import connection
from .pb import decode_contest_info, encode_contest_info
from .security import current_user, optional_user, require_admin

router = APIRouter(prefix="/api")
ContestStatus = Literal["UPCOMING", "RUNNING", "ENDED"]
Id = Annotated[int, Field(gt=0, le=2**63 - 1)]
WINDOWS = {
    "UPCOMING": "c.start_time > UTC_TIMESTAMP()",
    "RUNNING": "c.start_time <= UTC_TIMESTAMP() AND UTC_TIMESTAMP() < c.end_time",
    "ENDED": "c.end_time <= UTC_TIMESTAMP()",
}

# Access to the contest view of a task. Practice uses the public task view.
CONTEST_TASK_ACCESS = f"""(EXISTS (SELECT 1 FROM users WHERE user_id=%s AND is_admin)
    OR EXISTS (SELECT 1 FROM contests c JOIN contest_users u USING (contest_id)
               WHERE c.contest_id=t.contest_id AND u.user_id=%s AND {WINDOWS["RUNNING"]}))"""


def submission_progress(cursor, contest_id, user_id, task_ids):
    if user_id is None or not task_ids:
        return {}
    cursor.execute(
        """
        SELECT task_id, record_id, status, result, submitted, accepted, judged, pending
        FROM (
            SELECT s.task_id, s.record_id, s.status, s.result,
                   ROW_NUMBER() OVER (PARTITION BY s.task_id ORDER BY s.record_id DESC) AS position,
                   COUNT(*) OVER (PARTITION BY s.task_id) AS submitted,
                   COUNT(CASE WHEN s.status = 'SUCCESS' AND s.result = 'ACCEPTED' THEN 1 END)
                       OVER (PARTITION BY s.task_id) AS accepted,
                   COUNT(CASE WHEN s.status = 'SUCCESS' AND s.result <> 'SYSTEM_ERROR' THEN 1 END)
                       OVER (PARTITION BY s.task_id) AS judged,
                   COUNT(CASE WHEN s.status IN ('QUEUED', 'JUDGING') THEN 1 END)
                       OVER (PARTITION BY s.task_id) AS pending
            FROM submissions s
            WHERE s.contest_id = %s AND s.user_id = %s AND s.task_id IN %s
        ) AS progress
        WHERE position = 1
        """,
        (contest_id, user_id, tuple(task_ids)),
    )
    return {row.pop("task_id"): row for row in cursor.fetchall()}


def contest_submission_block(progress):
    if progress and progress["accepted"]:
        return "该题已通过，无法再次提交"
    if progress and progress["pending"]:
        return "已有提交正在等待判题"
    return None


class ContestRequest(BaseModel):
    contest_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)
    ]
    description: str = Field(default="", max_length=1000000)
    start_time: AwareDatetime
    end_time: AwareDatetime
    task_ids: list[Id]


def lock_contest(cursor, contest_id):
    cursor.execute(
        "SELECT contest_info FROM contests WHERE contest_id=%s FOR UPDATE",
        (contest_id,),
    )
    row = cursor.fetchone()
    if not row:
        raise HTTPException(404, "比赛不存在")
    return decode_contest_info(row["contest_info"])


def bind_task(cursor, task_id, old_id, new_id):
    """Task editor: lock contests in ID order before touching the task row."""
    for cid in sorted({old_id, new_id} - {None}):
        description, ids = lock_contest(cursor, cid)
        if cid == old_id:
            if task_id not in ids:
                raise HTTPException(409, "题目归属已变化，请刷新后重试")
            ids.remove(task_id)
        else:
            ids.append(task_id)
        cursor.execute(
            "UPDATE contests SET contest_info=%s WHERE contest_id=%s",
            (encode_contest_info(description, ids), cid),
        )
    cursor.execute(
        "UPDATE tasks SET contest_id=%s WHERE task_id=%s AND contest_id <=> %s",
        (new_id, task_id, old_id),
    )
    if cursor.rowcount != 1:
        raise HTTPException(409, "题目归属已变化，请刷新后重试")


def save_contest(request, contest_id=None):
    start, end = [
        dt.astimezone(timezone.utc).replace(tzinfo=None, microsecond=0)
        for dt in (request.start_time, request.end_time)
    ]
    if start.year < 1000 or start >= end:
        raise HTTPException(422, "结束时间必须晚于开始时间")
    ids = request.task_ids
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "比赛题目不能重复")
    values = (
        request.contest_name,
        start,
        end,
        encode_contest_info(request.description, ids),
    )
    with connection() as db, db.cursor() as cursor:
        previous_ids = []
        if contest_id is None:
            cursor.execute(
                "INSERT INTO contests (contest_name,start_time,end_time,contest_info) VALUES (%s,%s,%s,%s)",
                values,
            )
            contest_id = cursor.lastrowid
        else:
            _, previous_ids = lock_contest(cursor, contest_id)
            cursor.execute(
                "UPDATE contests SET contest_name=%s,start_time=%s,end_time=%s,contest_info=%s WHERE contest_id=%s",
                (*values, contest_id),
            )
        if ids:
            cursor.execute(
                "SELECT task_id,contest_id FROM tasks WHERE task_id IN %s ORDER BY task_id FOR UPDATE",
                (ids,),
            )
            tasks = cursor.fetchall()
            if len(tasks) != len(ids):
                raise HTTPException(422, "所选题目不存在")
            if any(t["contest_id"] not in (None, contest_id) for t in tasks):
                raise HTTPException(409, "所选题目已属于其他比赛")
        removed = sorted(set(previous_ids) - set(ids))
        if removed:
            cursor.execute(
                "UPDATE tasks SET contest_id=NULL WHERE contest_id=%s AND task_id IN %s",
                (contest_id, removed),
            )
        added = sorted(set(ids) - set(previous_ids))
        if added:
            cursor.execute(
                "UPDATE tasks SET contest_id=%s WHERE task_id IN %s", (contest_id, added)
            )
        db.commit()
    return {"contest_id": contest_id}


@router.post("/admin/contests", status_code=201)
def create_contest(request: ContestRequest, _: int = Depends(require_admin)):
    return save_contest(request)


@router.put("/admin/contests/{contest_id}")
def update_contest(
    contest_id: Id, request: ContestRequest, _: int = Depends(require_admin)
):
    return save_contest(request, contest_id)


FIELDS = f"""c.contest_id,c.contest_name,c.start_time,c.end_time,c.contest_info,UTC_TIMESTAMP() AS server_time,
    CASE WHEN {WINDOWS["UPCOMING"]} THEN 'UPCOMING'
         WHEN {WINDOWS["ENDED"]} THEN 'ENDED' ELSE 'RUNNING' END AS status,
    u.user_id IS NOT NULL AS registered,
    (SELECT COUNT(*) FROM contest_users WHERE contest_id=c.contest_id) AS participant_count"""
SOURCE = " FROM contests c LEFT JOIN contest_users u ON u.contest_id=c.contest_id AND u.user_id=%s"


def unpack(row):
    row["registered"] = bool(row["registered"])
    for key in ("start_time", "end_time", "server_time"):
        row[key] = row[key].replace(tzinfo=timezone.utc)
    row["description"], ids = decode_contest_info(row.pop("contest_info"))
    row["task_count"] = len(ids)
    return ids


def contest_page(user_id, keyword, status, registered, page, page_size):
    conditions = ["1=1"]
    args = [user_id]
    if keyword:
        conditions.append("c.contest_name LIKE %s")
        args.append(f"%{keyword}%")
    if status:
        conditions.append(WINDOWS[status])
    if registered is not None:
        conditions.append(
            "u.user_id IS NOT NULL" if registered else "u.user_id IS NULL"
        )
    source = SOURCE + " WHERE " + " AND ".join(conditions)
    with connection() as db, db.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) AS total" + source, args)
        total = cursor.fetchone()["total"]
        cursor.execute(
            "SELECT "
            + FIELDS
            + source
            + " ORDER BY c.start_time DESC,c.contest_id DESC LIMIT %s OFFSET %s",
            [*args, page_size, (page - 1) * page_size],
        )
        rows = cursor.fetchall()
        for row in rows:
            unpack(row)
        return {"items": rows, "total": total, "page": page, "page_size": page_size}


@router.get("/contests")
def list_contests(
    keyword: str = "",
    status: ContestStatus | None = None,
    registered: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user_id: int | None = Depends(optional_user),
):
    return contest_page(user_id, keyword, status, registered, page, page_size)


@router.get("/admin/contests")
def admin_contests(
    keyword: str = "",
    status: ContestStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user_id: int = Depends(require_admin),
):
    return contest_page(user_id, keyword, status, None, page, page_size)


def contest_detail(contest_id, user_id, editing=False):
    with connection() as db, db.cursor() as cursor:
        cursor.execute(
            "SELECT "
            + FIELDS
            + ", EXISTS(SELECT 1 FROM users WHERE user_id=%s AND is_admin) AS admin"
            + SOURCE
            + " WHERE c.contest_id=%s",
            (user_id, user_id, contest_id),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(404, "比赛不存在")
        ids = unpack(row)
        row["tasks"] = []
        if editing:
            row["task_ids"] = ids
        is_admin = row.pop("admin")
        if is_admin or (row["registered"] and row["status"] != "UPCOMING"):
            cursor.execute(
                "SELECT task_id,task_name,difficulty FROM tasks WHERE contest_id=%s",
                (contest_id,),
            )
            tasks = {t["task_id"]: t for t in cursor.fetchall()}
            row["tasks"] = [tasks[i] for i in ids if i in tasks]
            if not editing:
                progress = submission_progress(cursor, contest_id, user_id, tasks)
                for task in row["tasks"]:
                    task["progress"] = progress.get(task["task_id"])
        return row


@router.get("/contests/{contest_id}")
def get_contest(contest_id: Id, user_id: int | None = Depends(optional_user)):
    return contest_detail(contest_id, user_id)


@router.get("/admin/contests/{contest_id}")
def get_admin_contest(contest_id: Id, user_id: int = Depends(require_admin)):
    return contest_detail(contest_id, user_id, True)


@router.post("/contests/{contest_id}/register")
def register_contest(contest_id: Id, user_id: int = Depends(current_user)):
    with connection() as db, db.cursor() as cursor:
        cursor.execute(
            "SELECT end_time<=UTC_TIMESTAMP() AS ended FROM contests WHERE contest_id=%s FOR SHARE",
            (contest_id,),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(404, "比赛不存在")
        if row["ended"]:
            raise HTTPException(409, "比赛已结束")
        cursor.execute(
            """INSERT INTO contest_users (contest_id,user_id) VALUES (%s,%s)
                          ON DUPLICATE KEY UPDATE user_id=%s""",
            (contest_id, user_id, user_id),
        )
        db.commit()
    return {"registered": True}
