"""ACM standings derived from contest membership and submission timestamps."""

from threading import Lock
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Query

from .contests import Id
from .database import connection
from .pb import decode_contest_info, decode_user_info
from .security import current_user, optional_user

router = APIRouter(prefix="/api/contests")
# One entry per stripe bounds the cache and coalesces concurrent rebuilds.
_locks = [Lock() for _ in range(32)]
_cache = [None] * len(_locks)


def label(index):
    result = ""
    while index >= 0:
        index, digit = divmod(index, 26)
        result = chr(65 + digit) + result
        index -= 1
    return result


def score(task_ids, players, submissions, start, rule):
    """Submissions must be ordered by (created_at, record_id), never judge time."""
    wrong = {"WRONG_ANSWER", "TIME_LIMIT_EXCEEDED", "RUNTIME_ERROR"}
    if rule["penalize_compile_error"]:
        wrong.add("COMPILE_ERROR")
    columns = {
        tid: dict(label=label(i), accepted_count=0, attempted_count=0)
        for i, tid in enumerate(task_ids)
    }
    rows = {}
    private = {}
    for player in players:
        uid = player["user_id"]
        cells = {
            tid: dict(
                label=col["label"],
                accepted=False,
                accepted_minutes=None,
                wrong_count=0,
                penalty=0,
                first_blood=False,
                pending=False,
            )
            for tid, col in columns.items()
        }
        rows[uid] = dict(**player, solved_count=0, penalty=0, last_ac=None, cells=cells)
        private[uid] = {}

    pending = 0
    for sub in submissions:
        uid, tid = sub["user_id"], sub["task_id"]
        row = rows[uid]
        cell = row["cells"][tid]
        col = columns[tid]
        if tid not in private[uid]:
            col["attempted_count"] += 1
            private[uid][tid] = dict(submitted=0, judged=0, accepted=0, pending=0)
        stats = private[uid][tid]
        status, result = sub["status"], sub["result"]
        stats.update(record_id=sub["record_id"], status=status, result=result)
        stats["submitted"] += 1
        if status in ("QUEUED", "JUDGING"):
            stats["pending"] += 1
            pending += 1
            if not cell["accepted"]:
                cell["pending"] = True
            continue
        if status != "SUCCESS" or result == "SYSTEM_ERROR":
            continue
        stats["judged"] += 1
        stats["accepted"] += int(result == "ACCEPTED")
        if cell["accepted"]:
            continue
        if result in wrong:
            cell["wrong_count"] += 1
        if result == "ACCEPTED":
            minutes = int((sub["created_at"] - start).total_seconds() // 60)
            penalty = minutes + cell["wrong_count"] * rule["penalty_minutes"]
            cell.update(
                accepted=True,
                accepted_minutes=minutes,
                penalty=penalty,
                first_blood=col["accepted_count"] == 0,
            )
            col["accepted_count"] += 1
            row["solved_count"] += 1
            row["penalty"] += penalty
            row["last_ac"] = sub["created_at"]

    def order(row):
        return (-row["solved_count"], row["penalty"], row["last_ac"])

    ordered = sorted(rows.values(), key=lambda row: (*order(row), row["user_id"]))
    previous = None
    for position, row in enumerate(ordered, 1):
        key = order(row)
        if key != previous:
            rank = position
            previous = key
        row["rank"] = rank
        row.pop("last_ac")
        row["task_results"] = list(row.pop("cells").values())
    return (
        dict(items=ordered, tasks=list(columns.values()), pending_count=pending),
        rows,
        private,
    )


# Use identical membership and time boundaries for the board and personal history.
ATTEMPTS = """
    FROM submissions s
    JOIN tasks t ON t.task_id=s.task_id
    JOIN contests c ON c.contest_id=t.contest_id
    JOIN contest_users cu ON cu.contest_id=c.contest_id AND cu.user_id=s.user_id
    JOIN users u ON u.user_id=s.user_id
    WHERE c.contest_id=%s AND NOT u.is_admin
      AND s.created_at>=c.start_time AND s.created_at>=cu.created_at AND s.created_at<c.end_time
"""


def standings(contest_id, user_id):
    slot = contest_id % len(_locks)
    with _locks[slot], connection() as db, db.cursor() as cursor:
        cursor.execute(
            """SELECT c.start_time,c.end_time,c.contest_info,UTC_TIMESTAMP() AS now_utc,
                      EXISTS(SELECT 1 FROM users WHERE user_id=%s AND is_admin) AS admin
                      FROM contests c WHERE c.contest_id=%s""",
            (user_id, contest_id),
        )
        contest = cursor.fetchone()
        if not contest:
            raise HTTPException(404, "比赛不存在")
        start, end, now = contest["start_time"], contest["end_time"], contest["now_utc"]
        if now < start and not contest["admin"]:
            raise HTTPException(403, "排行榜将在开赛后开放")
        status = "UPCOMING" if now < start else "RUNNING" if now < end else "ENDED"
        key = (contest_id, start, end, status, contest["contest_info"])
        cached = _cache[slot]
        if cached and cached[0] == key and monotonic() < cached[1]:
            board, rows, private = cached[2]
            if user_id is None or user_id in rows or contest["admin"]:
                return board, rows, private
            # A new registration should see their own row immediately.
            cursor.execute(
                "SELECT 1 FROM contest_users WHERE contest_id=%s AND user_id=%s",
                (contest_id, user_id),
            )
            if not cursor.fetchone():
                return board, rows, private
        _, ids, rule = decode_contest_info(contest["contest_info"])
        cursor.execute(
            """SELECT u.user_id,u.user_name,u.user_info FROM contest_users cu
                          JOIN users u ON u.user_id=cu.user_id
                          WHERE cu.contest_id=%s AND NOT u.is_admin""",
            (contest_id,),
        )
        players = cursor.fetchall()
        for player in players:
            player["display_name"] = decode_user_info(player.pop("user_info"))[
                "display_name"
            ]
        cursor.execute(
            "SELECT s.user_id,s.task_id,s.created_at,s.record_id,s.status,s.result "
            + ATTEMPTS
            + " ORDER BY s.created_at,s.record_id",
            (contest_id,),
        )
        board, rows, private = score(ids, players, cursor.fetchall(), start, rule)
        final = status == "ENDED" and not board["pending_count"]
        board.update(
            contest_id=contest_id,
            status=status,
            is_final=final,
            participant_count=len(rows),
            **rule,
        )
        _cache[slot] = (
            key,
            monotonic() + (600 if final else 5),
            (board, rows, private),
        )
        return board, rows, private


@router.get("/{contest_id}/ranking")
def ranking(
    contest_id: Id,
    keyword: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    user_id: int | None = Depends(optional_user),
):
    board, rows, _ = standings(contest_id, user_id)
    items = board["items"]
    search = keyword.strip().casefold()
    if search:
        items = [
            r
            for r in items
            if search in r["user_name"].casefold()
            or search in r["display_name"].casefold()
        ]
    offset = (page - 1) * page_size
    mine = rows.get(user_id)
    return {
        **board,
        "items": items[offset : offset + page_size],
        "total": len(items),
        "page": page,
        "page_size": page_size,
        "my_rank": mine["rank"] if mine else None,
        "me": mine,
    }


@router.get("/{contest_id}/me")
def personal_score(contest_id: Id, user_id: int = Depends(current_user)):
    board, rows, private = standings(contest_id, user_id)
    if user_id not in rows:
        raise HTTPException(403, "仅正式参赛用户有个人成绩")
    return {
        **rows[user_id],
        "contest_id": contest_id,
        "participant_count": len(rows),
        "task_count": len(board["tasks"]),
        "progress": private[user_id],
        "is_final": board["is_final"],
    }


@router.get("/{contest_id}/submissions")
def personal_submissions(
    contest_id: Id,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user_id: int = Depends(current_user),
):
    with connection() as db, db.cursor() as cursor:
        cursor.execute(
            """SELECT c.contest_info FROM contests c JOIN contest_users cu USING(contest_id)
                      WHERE c.contest_id=%s AND cu.user_id=%s AND c.start_time<=UTC_TIMESTAMP()""",
            (contest_id, user_id),
        )
        contest = cursor.fetchone()
        if not contest:
            raise HTTPException(403, "开赛后可查看本人的比赛提交")
        _, ids, _ = decode_contest_info(contest["contest_info"])
        labels = {tid: label(i) for i, tid in enumerate(ids)}
        source = ATTEMPTS + " AND s.user_id=%s"
        args = (contest_id, user_id)
        cursor.execute("SELECT COUNT(*) AS total " + source, args)
        total = cursor.fetchone()["total"]
        cursor.execute(
            "SELECT s.task_id,s.record_id,s.created_at,s.status,s.result "
            + source
            + " ORDER BY s.created_at DESC,s.record_id DESC LIMIT %s OFFSET %s",
            (*args, page_size, (page - 1) * page_size),
        )
        items = cursor.fetchall()
        for item in items:
            item["label"] = labels[item.pop("task_id")]
            item["created_at"] = item["created_at"].isoformat() + "Z"
        return {"items": items, "total": total, "page": page, "page_size": page_size}
