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

# All public task reads and submission checks use the same access predicate.
TASK_ACCESS = f"""(t.contest_id IS NULL
    OR EXISTS (SELECT 1 FROM users WHERE user_id=%s AND is_admin)
    OR EXISTS (SELECT 1 FROM contests c JOIN contest_users u USING (contest_id)
               WHERE c.contest_id=t.contest_id AND u.user_id=%s AND {WINDOWS["RUNNING"]}))"""


class ScoreRule(BaseModel):
    score_mode: Literal["ACM"] = "ACM"
    penalty_minutes: int = Field(default=20, ge=0, le=4294967295, strict=True)
    penalize_compile_error: bool = False


class ContestRequest(BaseModel):
    score_rule: ScoreRule | None = None
    contest_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)
    ]
    description: str = Field(default="", max_length=1000000)
    start_time: AwareDatetime
    end_time: AwareDatetime
    task_ids: list[Id]


def lock_contest(cursor, contest_id):
    cursor.execute(
        "SELECT contest_info,start_time,end_time,UTC_TIMESTAMP() AS now_utc FROM contests WHERE contest_id=%s FOR UPDATE",
        (contest_id,),
    )
    row = cursor.fetchone()
    if not row:
        raise HTTPException(404, "比赛不存在")
    return row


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
    with connection() as db, db.cursor() as cursor:
        previous_ids = []
        rule = (request.score_rule or ScoreRule()).model_dump()
        if contest_id is not None:
            current = lock_contest(cursor, contest_id)
            _, previous_ids, old_rule = decode_contest_info(current["contest_info"])
            if request.score_rule is None:
                rule = old_rule
            if current["now_utc"] >= current["start_time"]:
                if (
                    start != current["start_time"]
                    or ids != previous_ids
                    or rule != old_rule
                ):
                    raise HTTPException(409, "开赛后不能修改题单、开始时间或计分规则")
                if end != current["end_time"] and (
                    current["now_utc"] >= current["end_time"]
                    or end < current["end_time"]
                ):
                    raise HTTPException(409, "仅进行中的比赛可以延长结束时间")
        values = (
            request.contest_name,
            start,
            end,
            encode_contest_info(request.description, ids, rule),
        )
        if contest_id is None:
            cursor.execute(
                "INSERT INTO contests (contest_name,start_time,end_time,contest_info) VALUES (%s,%s,%s,%s)",
                values,
            )
            contest_id = cursor.lastrowid
        else:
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
                "UPDATE tasks SET contest_id=%s WHERE task_id IN %s",
                (contest_id, added),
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
    row["description"], ids, row["score_rule"] = decode_contest_info(
        row.pop("contest_info")
    )
    row["task_count"] = len(ids)
    return ids


def contest_page(user_id, keyword, status, registered, page, page_size, nearest=False):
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
    order = "c.start_time DESC,c.contest_id DESC"
    if nearest:
        order = (
            "registered DESC,c.end_time,c.contest_id"
            if status == "RUNNING"
            else "c.start_time,c.contest_id"
        )
    source = SOURCE + " WHERE " + " AND ".join(conditions)
    with connection() as db, db.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) AS total" + source, args)
        total = cursor.fetchone()["total"]
        cursor.execute(
            "SELECT "
            + FIELDS
            + source
            + f" ORDER BY {order} LIMIT %s OFFSET %s",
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
    nearest: bool = False,
    user_id: int | None = Depends(optional_user),
):
    return contest_page(user_id, keyword, status, registered, page, page_size, nearest)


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
        if row.pop("admin") or (row["registered"] and row["status"] == "RUNNING"):
            cursor.execute(
                "SELECT task_id,task_name,difficulty FROM tasks WHERE contest_id=%s",
                (contest_id,),
            )
            tasks = {t["task_id"]: t for t in cursor.fetchall()}
            row["tasks"] = [tasks[i] for i in ids if i in tasks]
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
