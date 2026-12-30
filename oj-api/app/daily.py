"""Rolling 24-hour standings, including both practice and contest submissions."""

from threading import Lock
from time import monotonic

from fastapi import APIRouter, Depends

from .database import connection
from .security import optional_user

router = APIRouter()
_lock = Lock()
_snapshot = None


def standings():
    global _snapshot
    with _lock:
        if _snapshot and monotonic() < _snapshot[0]:
            return _snapshot[1:]
        with connection() as db, db.cursor() as cursor:
            cursor.execute("""
                SELECT u.user_id, u.user_name, COUNT(*) AS solved
                FROM (
                    SELECT user_id, task_id, MIN(created_at) AS first_ac
                    FROM submissions
                    WHERE created_at >= CURRENT_TIMESTAMP - INTERVAL 24 HOUR
                      AND created_at <= CURRENT_TIMESTAMP
                      AND status='SUCCESS' AND result='ACCEPTED'
                    GROUP BY user_id, task_id
                ) AS solves
                JOIN users u ON u.user_id=solves.user_id
                WHERE u.is_admin=0
                GROUP BY u.user_id, u.user_name
                ORDER BY solved DESC, MAX(first_ac), u.user_id
            """)
            rows = cursor.fetchall()
        by_user = {}
        for rank, row in enumerate(rows, 1):
            row["rank"] = rank
            by_user[row["user_id"]] = row
        _snapshot = (monotonic() + 60, rows[:10], by_user)
        return _snapshot[1:]


@router.get("/api/ranking/daily")
def daily_ranking(user_id: int | None = Depends(optional_user)):
    items, by_user = standings()
    return {"items": items, "me": by_user.get(user_id)}
