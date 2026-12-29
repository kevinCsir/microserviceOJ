import base64
import binascii
import json
from datetime import date, timedelta
from pathlib import Path

import pika
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .config import QUEUE_NAME, RABBITMQ_URL
from .contests import (
    CONTEST_TASK_ACCESS, Id, bind_task, contest_submission_block, router, submission_progress,
)
from .database import connection
from .pb import (
    decode_record_info,
    decode_task_info,
    decode_user_info,
    encode_task_info,
    encode_user_info,
)
from .security import (
    create_token,
    current_user,
    hash_password,
    optional_user,
    require_admin,
    verify_password,
)

BASE_DIR = Path(__file__).parent
WEB_DIR = BASE_DIR / "web"
app = FastAPI(title="Microservice OJ API")
app.include_router(router)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
if WEB_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="web-assets")


class RegisterRequest(BaseModel):
    user_name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    user_name: str
    password: str


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    display_name: str = Field(default="", max_length=32)
    signature: str = Field(default="", max_length=160)
    birthday: date | None = None
    avatar: str = Field(default="", max_length=len("data:image/jpeg;base64,") + 4 * ((64 * 1024 + 2) // 3))


class TaskRequest(BaseModel):
    task_name: str = Field(min_length=1, max_length=128)
    description: str
    tests: list[dict]
    difficulty: int | None = Field(None, strict=True, ge=-2147483648, le=2147483647)
    contest_id: Id | None = None


class SubmissionRequest(BaseModel):
    task_id: int
    source_code: str = Field(min_length=1)
    contest_id: Id | None = None


def publish_submission(record_id: int) -> None:
    parameters = pika.URLParameters(RABBITMQ_URL)
    connection_object = pika.BlockingConnection(parameters)
    try:
        channel = connection_object.channel()
        channel.queue_declare(queue=QUEUE_NAME, durable=True)
        channel.confirm_delivery()
        channel.basic_publish(
            exchange="",
            routing_key=QUEUE_NAME,
            body=json.dumps({"record_id": record_id}).encode(),
            properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
            mandatory=True,
        )
    finally:
        connection_object.close()


@app.get("/contests", include_in_schema=False)
@app.get("/contests/{contest_id}", include_in_schema=False)
@app.get("/admin/contests", include_in_schema=False)
@app.get("/admin/contests/new", include_in_schema=False)
@app.get("/admin/contests/{contest_id}/edit", include_in_schema=False)
@app.get("/", include_in_schema=False)
@app.get("/problems", include_in_schema=False)
@app.get("/problems/{task_id}", include_in_schema=False)
@app.get("/submissions", include_in_schema=False)
@app.get("/submissions/{record_id}", include_in_schema=False)
@app.get("/profile", include_in_schema=False)
@app.get("/profile/edit", include_in_schema=False)
@app.get("/admin", include_in_schema=False)
@app.get("/admin/tasks/new", include_in_schema=False)
@app.get("/admin/tasks/{task_id}/edit", include_in_schema=False)
def home():
    directory = WEB_DIR if WEB_DIR.is_dir() else BASE_DIR / "static"
    return FileResponse(directory / "index.html")


@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register(request: RegisterRequest):
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT user_id FROM users WHERE user_name = %s", (request.user_name,))
            if cursor.fetchone():
                raise HTTPException(status_code=409, detail="用户 ID 已存在")
            cursor.execute(
                "INSERT INTO users (user_name, password_hash) VALUES (%s, %s)",
                (request.user_name, hash_password(request.password)),
            )
            user_id = cursor.lastrowid
        db.commit()
        return {"user_id": user_id, "user_name": request.user_name}
    finally:
        db.close()


@app.post("/api/auth/login")
def login(request: LoginRequest):
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT user_id, password_hash FROM users WHERE user_name = %s", (request.user_name,))
            user = cursor.fetchone()
        if not user or not verify_password(request.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="用户 ID 或密码错误")
        return {"access_token": create_token(user["user_id"]), "token_type": "bearer"}
    finally:
        db.close()


@app.get("/api/auth/me")
def get_current_account(user_id: int = Depends(current_user)):
    account = get_profile(user_id)
    return {key: account[key] for key in ("user_id", "user_name", "is_admin", "display_name", "avatar")}


def read_profile(cursor, user_id: int) -> dict:
    cursor.execute(
        "SELECT user_id, user_name, is_admin, user_info, created_at FROM users WHERE user_id = %s",
        (user_id,),
    )
    user = cursor.fetchone()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号不存在，请重新登录")
    user["is_admin"] = bool(user["is_admin"])
    return {**decode_user_info(user.pop("user_info")), **user}


@app.get("/api/users/me/profile")
def get_profile(user_id: int = Depends(current_user)):
    db = connection()
    try:
        with db.cursor() as cursor:
            return read_profile(cursor, user_id)
    finally:
        db.close()


@app.put("/api/users/me/profile")
def update_profile(request: ProfileUpdate, user_id: int = Depends(current_user)):
    if request.birthday and request.birthday > date.today():
        raise HTTPException(status_code=422, detail="生日不能晚于今天")
    if request.avatar:
        prefix = "data:image/jpeg;base64,"
        try:
            if not request.avatar.startswith(prefix):
                raise ValueError
            image = base64.b64decode(request.avatar[len(prefix):], validate=True)
            if len(image) > 64 * 1024 or not image.startswith(b"\xff\xd8\xff") or not image.endswith(b"\xff\xd9"):
                raise ValueError
        except (ValueError, binascii.Error):
            raise HTTPException(status_code=422, detail="头像必须是 64 KiB 以内的 JPEG 图片")

    data = encode_user_info(
        birthday=request.birthday.isoformat() if request.birthday else "",
        signature=request.signature,
        display_name=request.display_name,
        avatar=request.avatar,
    )
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute("UPDATE users SET user_info = %s WHERE user_id = %s", (data, user_id))
            user = read_profile(cursor, user_id)
        db.commit()
        return user
    finally:
        db.close()


@app.get("/api/users/me/activity")
def get_activity(user_id: int = Depends(current_user)):
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT CURRENT_DATE() AS today FROM users WHERE user_id = %s", (user_id,))
            user = cursor.fetchone()
            if not user:
                raise HTTPException(status_code=401, detail="账号不存在，请重新登录")
            end = user["today"]
            start = end - timedelta(days=364)
            cursor.execute(
                """
                SELECT DATE(created_at) AS date, COUNT(*) AS count
                FROM submissions
                WHERE user_id = %s AND created_at >= %s AND created_at < %s
                GROUP BY DATE(created_at)
                ORDER BY date
                """,
                (user_id, start, end + timedelta(days=1)),
            )
            days = cursor.fetchall()
            cursor.execute(
                """
                SELECT COUNT(DISTINCT task_id) AS solved FROM submissions
                WHERE user_id = %s AND status = 'SUCCESS' AND result = 'ACCEPTED'
                """,
                (user_id,),
            )
            solved = cursor.fetchone()["solved"]
            cursor.execute(
                """
                SELECT t.task_id, t.task_name, recent.created_at
                FROM (
                    SELECT task_id, MAX(created_at) AS created_at FROM submissions
                    WHERE user_id = %s AND status = 'SUCCESS' AND result = 'ACCEPTED'
                    GROUP BY task_id
                    ORDER BY MAX(created_at) DESC, task_id DESC
                    LIMIT 5
                ) AS recent
                JOIN tasks AS t ON t.task_id = recent.task_id
                ORDER BY recent.created_at DESC, t.task_id DESC
                """,
                (user_id,),
            )
            recent = cursor.fetchall()

        longest = streak = 0
        previous = None
        for day in days:
            current = day["date"]
            streak = streak + 1 if previous == current - timedelta(days=1) else 1
            longest = max(longest, streak)
            previous = current
        return {
            "start": start,
            "end": end,
            "days": days,
            "total": sum(day["count"] for day in days),
            "active_days": len(days),
            "longest_streak": longest,
            "solved": solved,
            "recent": recent,
        }
    finally:
        db.close()


@app.get("/api/tasks")
def list_tasks(keyword: str | None = None, min_difficulty: int | None = None, max_difficulty: int | None = None):
    conditions = []
    args = []
    if keyword:
        conditions.append("task_name LIKE %s")
        args.append(f"%{keyword}%")
    if min_difficulty is not None:
        conditions.append("difficulty >= %s")
        args.append(min_difficulty)
    if max_difficulty is not None:
        conditions.append("difficulty <= %s")
        args.append(max_difficulty)
    with connection() as db, db.cursor() as cursor:
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        cursor.execute(
            "SELECT task_id, task_name, difficulty, created_at FROM tasks" + where + " ORDER BY task_id",
            args,
        )
        return cursor.fetchall()


@app.get("/api/tasks/{task_id}")
def get_task(task_id: int, contest_id: Id | None = None, user_id: int | None = Depends(optional_user)):
    with connection() as db, db.cursor() as cursor:
        if contest_id is None:
            cursor.execute(
                """SELECT task_id, task_name, task_info, difficulty,
                          NULL AS contest_id, NULL AS seconds_to_end
                   FROM tasks WHERE task_id=%s""",
                (task_id,),
            )
        else:
            cursor.execute(f"""SELECT t.task_id, t.task_name, t.task_info, t.contest_id, t.difficulty,
                           CEIL(TIMESTAMPDIFF(MICROSECOND, UTC_TIMESTAMP(6), contest.end_time) / 1000000) AS seconds_to_end,
                           (contest.start_time <= UTC_TIMESTAMP() AND UTC_TIMESTAMP() < contest.end_time) AS contest_open,
                           EXISTS (SELECT 1 FROM contest_users u
                                   WHERE u.contest_id=t.contest_id AND u.user_id=%s) AS registered
                           FROM tasks t JOIN contests contest ON contest.contest_id=t.contest_id
                           WHERE t.task_id=%s AND t.contest_id=%s AND {CONTEST_TASK_ACCESS}""",
                           (user_id, task_id, contest_id, user_id, user_id))
        task = cursor.fetchone()
        if not task:
            raise HTTPException(404, "题目不存在或当前无权访问")
        description, tests = decode_task_info(task.pop("task_info"))
        if contest_id is not None:
            contest_open = task.pop("contest_open")
            registered = task.pop("registered")
            progress = submission_progress(cursor, contest_id, user_id, [task_id]).get(task_id)
            task["contest_progress"] = progress
            task["submission_block"] = (
                "当前不在比赛提交时间内" if not contest_open
                else "请先报名比赛" if not registered
                else contest_submission_block(progress)
            )
        return {**task, "description": description, "test_count": len(tests)}


@app.get("/api/admin/tasks")
def list_admin_tasks(contest_id: Id | None = None, _: int = Depends(require_admin)):
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute("""
                SELECT t.task_id, t.task_name, t.difficulty, t.contest_id,
                       COUNT(DISTINCT s.user_id) AS submitter_count,
                       COUNT(s.record_id) AS submission_count,
                       COUNT(DISTINCT CASE WHEN s.status = 'SUCCESS' AND s.result = 'ACCEPTED'
                                           THEN s.user_id END) AS accepted_user_count,
                       COUNT(CASE WHEN s.status = 'SUCCESS' AND s.result = 'ACCEPTED' THEN 1 END)
                           AS accepted_count,
                       COUNT(CASE WHEN s.status = 'SUCCESS' AND s.result <> 'SYSTEM_ERROR' THEN 1 END)
                           AS judged_count
                FROM tasks AS t
                LEFT JOIN submissions AS s ON s.task_id = t.task_id
                WHERE %s IS NULL OR t.contest_id = %s
                GROUP BY t.task_id, t.task_name, t.difficulty, t.contest_id
                ORDER BY t.task_id
            """, (contest_id, contest_id))
            return cursor.fetchall()
    finally:
        db.close()


@app.get("/api/admin/tasks/{task_id}")
def get_admin_task(task_id: int, _: int = Depends(require_admin)):
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT task_id, task_name, difficulty, contest_id, task_info FROM tasks WHERE task_id = %s", (task_id,))
            task = cursor.fetchone()
        if not task:
            raise HTTPException(status_code=404, detail="题目不存在")
        description, tests = decode_task_info(task.pop("task_info"))
        return {**task, "description": description, "tests": tests}
    finally:
        db.close()


@app.post("/api/admin/tasks", status_code=status.HTTP_201_CREATED)
def create_task(request: TaskRequest, _: int = Depends(require_admin)):
    if not request.tests:
        raise HTTPException(status_code=400, detail="至少需要一个测试点")
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "INSERT INTO tasks (task_name, task_info, difficulty) VALUES (%s, %s, %s)",
                (request.task_name, encode_task_info(request.description, request.tests), request.difficulty),
            )
            task_id = cursor.lastrowid
            if request.contest_id is not None:
                bind_task(cursor, task_id, None, request.contest_id)
        db.commit()
        return {"task_id": task_id, "task_name": request.task_name}
    finally:
        db.close()


@app.put("/api/admin/tasks/{task_id}")
def update_task(task_id: int, request: TaskRequest, _: int = Depends(require_admin)):
    if not request.tests:
        raise HTTPException(status_code=400, detail="至少需要一个测试点")
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT contest_id FROM tasks WHERE task_id = %s", (task_id,))
            task = cursor.fetchone()
            if not task:
                raise HTTPException(404, "题目不存在")
            if "contest_id" in request.model_fields_set and task["contest_id"] != request.contest_id:
                bind_task(cursor, task_id, task["contest_id"], request.contest_id)
            cursor.execute(
                """UPDATE tasks SET task_name=%s, task_info=%s, difficulty=IF(%s, %s, difficulty)
                   WHERE task_id=%s""",
                (request.task_name, encode_task_info(request.description, request.tests),
                 "difficulty" in request.model_fields_set, request.difficulty, task_id),
            )
            cursor.execute("SELECT difficulty FROM tasks WHERE task_id = %s", (task_id,))
            saved_difficulty = cursor.fetchone()["difficulty"]
            if "difficulty" in request.model_fields_set and saved_difficulty != request.difficulty:
                raise HTTPException(409, "题目难度未写入，请重试")
        db.commit()
        return {"task_id": task_id, "task_name": request.task_name, "difficulty": saved_difficulty}
    finally:
        db.close()


@app.delete("/api/admin/tasks/{task_id}")
def delete_task(task_id: int, _: int = Depends(require_admin)):
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT contest_id FROM tasks WHERE task_id=%s FOR UPDATE", (task_id,))
            task = cursor.fetchone()
            if task and task["contest_id"] is not None:
                raise HTTPException(409, "请先将题目移出比赛")
            cursor.execute("SELECT COUNT(*) AS count FROM submissions WHERE task_id = %s", (task_id,))
            if cursor.fetchone()["count"]:
                raise HTTPException(status_code=409, detail="题目已经存在提交记录，不能删除")
            cursor.execute("DELETE FROM tasks WHERE task_id = %s", (task_id,))
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="题目不存在")
        db.commit()
        return {"deleted": True}
    finally:
        db.close()


@app.post("/api/submissions", status_code=status.HTTP_201_CREATED)
def create_submission(request: SubmissionRequest, user_id: int = Depends(current_user)):
    db = connection()
    record_id = None
    try:
        with db.cursor() as cursor:
            # Each read after the registration lock must see earlier submissions
            # committed by another request for this contestant.
            cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            contest_id = request.contest_id
            if contest_id is not None:
                # Lock the contest before its tasks, as the contest editor does.
                cursor.execute("SELECT contest_id FROM contests WHERE contest_id=%s FOR SHARE", (contest_id,))
                if not cursor.fetchone():
                    raise HTTPException(404, "比赛不存在")
                cursor.execute(
                    "SELECT user_id FROM contest_users WHERE contest_id=%s AND user_id=%s FOR UPDATE",
                    (contest_id, user_id),
                )
                if not cursor.fetchone():
                    raise HTTPException(403, "请先报名比赛")
            cursor.execute("SELECT contest_id FROM tasks WHERE task_id=%s FOR SHARE", (request.task_id,))
            locked_task = cursor.fetchone()
            if not locked_task:
                raise HTTPException(404, "题目不存在")
            if contest_id is not None and locked_task["contest_id"] != contest_id:
                raise HTTPException(409, "该题不属于这场比赛")

            if contest_id is None:
                cursor.execute(
                    "INSERT INTO submissions (user_id, task_id, source_code, status) VALUES (%s, %s, %s, 'QUEUED')",
                    (user_id, request.task_id, request.source_code),
                )
            else:
                progress = submission_progress(cursor, contest_id, user_id, [request.task_id]).get(request.task_id)
                blocked = contest_submission_block(progress)
                if blocked:
                    raise HTTPException(409, blocked)
                cursor.execute(
                    """INSERT INTO submissions (user_id, task_id, source_code, status, contest_id)
                       SELECT %s, %s, %s, 'QUEUED', c.contest_id FROM contests c
                       WHERE c.contest_id=%s AND c.start_time<=UTC_TIMESTAMP()
                         AND UTC_TIMESTAMP()<c.end_time""",
                    (user_id, request.task_id, request.source_code, contest_id),
                )
                if cursor.rowcount != 1:
                    raise HTTPException(409, "当前不在比赛提交时间内")
            record_id = cursor.lastrowid
        db.commit()
    finally:
        db.close()
    try:
        publish_submission(record_id)
    except Exception as exc:
        cleanup_db = connection()
        try:
            with cleanup_db.cursor() as cursor:
                cursor.execute("DELETE FROM submissions WHERE record_id = %s AND status = 'QUEUED'", (record_id,))
            cleanup_db.commit()
        finally:
            cleanup_db.close()
        raise HTTPException(status_code=503, detail="判题队列暂时不可用") from exc
    return {"record_id": record_id, "status": "QUEUED"}


@app.get("/api/submissions/{record_id}")
def get_submission(record_id: int, user_id: int = Depends(current_user)):
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT * FROM submissions WHERE record_id = %s", (record_id,))
            record = cursor.fetchone()
        if not record:
            raise HTTPException(status_code=404, detail="提交记录不存在")
        with db.cursor() as cursor:
            cursor.execute("SELECT is_admin FROM users WHERE user_id = %s", (user_id,))
            is_admin = bool(cursor.fetchone()["is_admin"])
        if record["user_id"] != user_id and not is_admin:
            raise HTTPException(status_code=404, detail="提交记录不存在")
        result_info = decode_record_info(record["record_info"]) if record["record_info"] else []
        record.pop("source_code", None)
        record["record_info"] = result_info
        return record
    finally:
        db.close()


@app.get("/api/submissions")
def list_submissions(
    task_id: int | None = None,
    contest_id: Id | None = None,
    practice_only: bool = False,
    user_id_filter: int | None = Query(default=None, alias="user_id"),
    status_filter: str | None = Query(default=None, alias="status"),
    result: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user_id: int = Depends(current_user),
):
    conditions = ["user_id = %s"]
    values: list = [user_id]
    db = connection()
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT is_admin FROM users WHERE user_id = %s", (user_id,))
            is_admin = bool(cursor.fetchone()["is_admin"])
            if is_admin:
                conditions = []
                values = []
                if user_id_filter is not None:
                    conditions.append("user_id = %s")
                    values.append(user_id_filter)
            if task_id is not None:
                conditions.append("task_id = %s")
                values.append(task_id)
            if contest_id is not None:
                conditions.append("contest_id = %s")
                values.append(contest_id)
            elif practice_only:
                conditions.append("contest_id IS NULL")
            if status_filter:
                conditions.append("status = %s")
                values.append(status_filter)
            if result:
                conditions.append("result = %s")
                values.append(result)
            where = " WHERE " + " AND ".join(conditions) if conditions else ""
            cursor.execute(f"SELECT COUNT(*) AS total FROM submissions{where}", values)
            total = cursor.fetchone()["total"]
            offset = (page - 1) * page_size
            cursor.execute(
                f"SELECT record_id, user_id, task_id, status, result, created_at, started_at, finished_at FROM submissions{where} ORDER BY created_at DESC, record_id DESC LIMIT %s OFFSET %s",
                values + [page_size, offset],
            )
            return {"items": cursor.fetchall(), "total": total, "page": page, "page_size": page_size}
    finally:
        db.close()
