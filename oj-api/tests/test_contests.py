"""Run with httpx and OJ_TEST_MYSQL_SOCKET pointing at a temporary MySQL 8 instance."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pymysql
from fastapi.testclient import TestClient

from app.database import connection
from app.main import app
from app.migrate import migrate
from app.security import create_token


@unittest.skipUnless(os.getenv("OJ_TEST_MYSQL_SOCKET"), "requires local test MySQL")
class ContestTest(unittest.TestCase):
    def setUp(self):
        name = "oj_test_" + uuid4().hex
        connect = pymysql.connect
        options = dict(user="root", unix_socket=os.environ["OJ_TEST_MYSQL_SOCKET"])
        db = connect(**options)
        self.addCleanup(db.close)
        cursor = db.cursor()
        cursor.execute(f"CREATE DATABASE {name}")
        self.addCleanup(cursor.execute, f"DROP DATABASE {name}")
        cursor.execute(f"USE {name}")
        sql = Path("../migrations/001_init.sql").read_text()
        for statement in sql.split(";"):
            if statement.strip():
                cursor.execute(statement)
        cursor.execute(
            "INSERT INTO users(user_name,password_hash,is_admin) VALUES ('admin','x',1),('member','x',0),('other','x',0)"
        )
        cursor.execute("INSERT INTO tasks(task_name,task_info) VALUES ('old','')")
        db.commit()
        self.enterContext(
            patch(
                "app.database.pymysql.connect",
                lambda **kw: connect(
                    **options, database=name, cursorclass=pymysql.cursors.DictCursor
                ),
            )
        )
        migrate()
        migrate()
        self.enterContext(patch("app.scoreboard._cache", [None] * 32))
        self.publish = self.enterContext(patch("app.main.publish_submission"))
        self.client = TestClient(app)
        self.task = dict(
            task_name="比赛题",
            tests=[dict(input="1", output="2")],
            description="secret",
            difficulty=1200,
        )
        self.contest = dict(
            contest_name="比赛",
            description="**规则**",
            start_time="2090-01-01T08:00:00+08:00",
            end_time="2091-01-01T08:00:00+08:00",
            task_ids=[2, 1],
        )

    def call(self, path, user=None, body=None, method=None, code=200):
        headers = {"Authorization": "Bearer " + create_token(user)} if user else {}
        response = self.client.request(
            method or ("POST" if body is not None else "GET"),
            "/api/" + path,
            json=body,
            headers=headers,
        )
        self.assertEqual(response.status_code, code, response.text)
        return response.json()

    def test_home(self):
        self.enterContext(patch("app.daily._snapshot", None))
        self.call("admin/tasks", 1, self.task, code=201)
        with connection() as db, db.cursor() as cursor:
            cursor.execute("""
                INSERT INTO submissions(user_id,task_id,source_code,status,result,created_at) VALUES
                (1,1,'','SUCCESS','ACCEPTED',NOW()),
                (2,1,'','SUCCESS','ACCEPTED',NOW()-INTERVAL 25 HOUR),
                (2,2,'','SUCCESS','ACCEPTED',NOW()-INTERVAL 2 HOUR),
                (2,2,'','SUCCESS','ACCEPTED',NOW()),
                (3,1,'','SUCCESS','ACCEPTED',NOW()-INTERVAL 3 HOUR),
                (3,2,'','SUCCESS','WRONG_ANSWER',NOW()),
                (3,2,'','SUCCESS','SYSTEM_ERROR',NOW())
            """)
            db.commit()
        latest = self.call("tasks?latest=1")
        self.assertEqual(len(latest), 1)
        self.assertEqual(latest[0]["accepted_count"], 2)
        self.assertEqual(latest[0]["judged_count"], 3)
        self.call("admin/contests", 1, self.contest, code=201)
        self.assertEqual(self.call("tasks?latest=6"), [])
        board = self.call("ranking/daily")
        self.assertIsNone(board["me"])
        self.assertEqual(
            [(r["user_id"], r["solved"]) for r in board["items"]], [(3, 1), (2, 1)]
        )
        self.assertEqual(self.call("ranking/daily", 2)["me"]["rank"], 2)
        self.assertIsNone(self.call("ranking/daily", 1)["me"])

    def test_home_schedule(self):
        for start, end in [(2090, 2091), (2092, 2093), (2020, 2080), (2020, 2070)]:
            self.call(
                "admin/contests",
                1,
                dict(
                    self.contest,
                    task_ids=[],
                    start_time=f"{start}-01-01T00:00:00Z",
                    end_time=f"{end}-01-01T00:00:00Z",
                ),
                code=201,
            )

        def first(status, user=None):
            return self.call(
                f"contests?nearest=true&page_size=1&status={status}", user
            )["items"][0]["contest_id"]

        self.assertEqual(first("UPCOMING"), 1)
        self.assertEqual(first("RUNNING"), 4)
        self.call("contests/3/register", 2, {})
        self.assertEqual(first("RUNNING", 2), 3)

    def test_lifecycle(self):
        self.assertIsNone(self.call("tasks")[0]["difficulty"])
        self.call("admin/tasks", 1, self.task, code=201)
        self.assertEqual(len(self.call("tasks?min_difficulty=1000")), 1)
        self.call("admin/contests", 2, self.contest, code=403)
        self.call("admin/contests", 1, self.contest, code=201)
        self.assertFalse(self.call("tasks"))
        self.assertEqual(self.call("contests/1")["tasks"], [])
        self.assertEqual(self.call("admin/contests/1", 1)["task_ids"], [2, 1])
        self.assertEqual(self.call("admin/tasks?contest_id=1", 1)[0]["contest_id"], 1)
        self.call("admin/tasks/2", 1, method="DELETE", code=409)
        self.call("contests/1/register", code=401, method="POST")
        for _ in range(2):
            self.call("contests/1/register", 2, {})
        self.assertEqual(
            self.call("contests?registered=true&status=UPCOMING", 2)["items"][0][
                "participant_count"
            ],
            1,
        )
        submission = dict(task_id=2, source_code="test")
        self.call("tasks/2", 2, code=404)
        self.call("submissions", 2, submission, code=404)
        self.call("tasks/2", 1)
        self.contest.update(start_time="2020-01-01T00:00:00Z")
        self.call("admin/contests/1", 1, self.contest, "PUT")
        self.call("tasks/2", code=404)
        self.call("tasks/2", 3, code=404)
        self.call("submissions", 3, submission, code=404)
        self.assertEqual(self.call("contests/1", 3)["tasks"], [])
        self.assertEqual(
            [t["task_id"] for t in self.call("contests/1", 2)["tasks"]], [2, 1]
        )
        self.assertEqual(self.call("tasks/2", 2)["difficulty"], 1200)
        self.call("submissions", 2, submission, code=201)
        self.call("users/me/activity", 2)
        self.contest.update(end_time="2021-01-01T00:00:00Z")
        self.call("admin/contests/1", 1, self.contest, "PUT", code=409)
        # Simulate time passing without permitting a running contest to be shortened.
        with connection() as db, db.cursor() as cursor:
            cursor.execute(
                "UPDATE contests SET end_time='2021-01-01' WHERE contest_id=1"
            )
            db.commit()
        self.call("contests/1/register", 3, {}, code=409)
        self.call("tasks/2", 2, code=404)
        self.call("submissions", 2, submission, code=404)
        self.publish.assert_called_once()

    def test_bindings(self):
        self.call("admin/contests", 1, self.contest, code=422)
        self.call("admin/contests", 1, {**self.contest, "task_ids": [1, 1]}, code=422)
        self.contest.update(task_ids=[1])
        cid = self.call("admin/contests", 1, self.contest, code=201)["contest_id"]
        self.call("admin/contests", 1, self.contest, code=409)
        self.assertEqual(self.call("admin/contests", 1)["total"], 1)
        self.call("admin/tasks", 1, {**self.task, "contest_id": cid}, code=422)
        self.call("admin/tasks", 1, self.task, code=201)
        self.assertIsNone(self.call("admin/tasks/2", 1)["contest_id"])
        path = f"admin/contests/{cid}"
        self.call(path, 1, {**self.contest, "task_ids": [1, 2]}, "PUT")
        tasks = self.call(f"admin/tasks?contest_id={cid}", 1)
        self.assertEqual([t["contest_name"] for t in tasks], ["比赛", "比赛"])
        self.assertEqual(self.call(path, 1)["task_ids"], [1, 2])
        self.call("admin/tasks/2", 1, self.task, "PUT")
        self.assertEqual(self.call("admin/tasks/2", 1)["contest_id"], cid)
        self.call(
            "admin/tasks/2", 1, {**self.task, "contest_id": None}, "PUT", code=422
        )
        self.assertEqual(self.call(path, 1)["task_ids"], [1, 2])
        self.call(path, 1, self.contest, "PUT")
        self.assertIsNone(self.call("admin/tasks/2", 1)["contest_id"])
        self.assertEqual(self.call(path, 1)["task_ids"], [1])
        self.call(path, 1, {**self.contest, "task_ids": []}, "PUT")
        self.assertEqual(len(self.call("tasks")), 2)

    def test_standings(self):
        self.call("admin/tasks", 1, self.task, code=201)
        self.call("admin/contests", 1, self.contest, code=201)
        self.call("contests/1/ranking", code=403)
        self.call("contests/1/ranking", 1)
        self.call("contests/1/me", code=401)
        for uid in (1, 2, 3):
            self.call("contests/1/register", uid, {})
        with connection() as db, db.cursor() as cursor:
            cursor.execute(
                "UPDATE contests SET start_time='2020-01-01 12:00:00',end_time='2020-01-01 13:00:00'"
            )
            cursor.execute("UPDATE contest_users SET created_at='2020-01-01 12:01:00'")
            cursor.execute("""INSERT INTO submissions(user_id,task_id,created_at,source_code,status,result) VALUES
              (1,2,'2020-01-01 12:01:00','x','SUCCESS','ACCEPTED'),
              (2,2,'2020-01-01 12:00:59','x','SUCCESS','ACCEPTED'),
              (2,2,'2020-01-01 12:01:00','x','SUCCESS','WRONG_ANSWER'),
              (2,2,'2020-01-01 12:05:59','x','SUCCESS','ACCEPTED'),
              (2,2,'2020-01-01 12:08:00','x','SUCCESS','ACCEPTED'),
              (2,1,'2020-01-01 13:00:00','x','SUCCESS','ACCEPTED'),
              (3,2,'2020-01-01 12:14:00','x','SUCCESS','ACCEPTED'),
              (3,1,'2020-01-01 12:15:00','x','JUDGING',NULL)""")
            db.commit()
        board = self.call("contests/1/ranking?page_size=1", 2)
        self.assertFalse(board["is_final"])
        self.assertEqual(board["pending_count"], 1)
        self.assertEqual(board["participant_count"], 2)
        self.assertEqual(board["items"][0]["user_id"], 3)
        self.assertEqual(board["my_rank"], 2)
        second = self.call("contests/1/ranking?page_size=1&page=2")
        self.assertEqual(second["items"], [board["me"]])
        self.assertEqual(second["total"], 2)
        self.assertEqual(board["me"]["penalty"], 25)
        self.assertTrue(board["me"]["task_results"][0]["first_blood"])
        public = self.call("contests/1/ranking?keyword=MEMBER")
        self.assertEqual(public["items"][0]["rank"], 2)
        self.assertIsNone(public["me"])
        for key in ("record_id", "task_id", "task_name", "source_code", "progress"):
            self.assertNotIn(key, str(public))
        mine = self.call("contests/1/me", 2)
        self.assertEqual(mine["progress"]["2"]["submitted"], 3)
        self.assertEqual(mine["progress"]["2"]["accepted"], 2)
        self.assertEqual(mine["solved_count"], 1)
        own = self.call("contests/1/submissions", 2)
        self.assertEqual(own["total"], 3)
        self.assertEqual(own["items"][0]["label"], "A")
        self.call("contests/1/me", 1, code=403)
        with connection() as db, db.cursor() as cursor:
            cursor.execute(
                "UPDATE submissions SET status='SUCCESS',result='ACCEPTED',finished_at=UTC_TIMESTAMP() WHERE status='JUDGING'"
            )
            db.commit()
        with patch("app.scoreboard.monotonic", return_value=10**15):
            final = self.call("contests/1/ranking")
        self.assertTrue(final["is_final"])
        self.assertEqual(final["items"][0]["solved_count"], 2)

    def test_rules(self):
        self.contest.update(
            task_ids=[1],
            score_rule=dict(penalty_minutes=0, penalize_compile_error=True),
        )
        self.call("admin/contests", 1, self.contest, code=201)
        self.assertEqual(self.call("contests/1")["score_rule"]["penalty_minutes"], 0)
        self.contest.pop("score_rule")
        self.contest["start_time"] = "2020-01-01T00:00:00Z"
        self.call("admin/contests/1", 1, self.contest, "PUT")
        self.assertTrue(self.call("contests/1")["score_rule"]["penalize_compile_error"])
        for change in [
            dict(score_rule=dict(penalty_minutes=9)),
            dict(task_ids=[]),
            dict(start_time="2021-01-01T00:00:00Z"),
        ]:
            self.call(
                "admin/contests/1", 1, {**self.contest, **change}, "PUT", code=409
            )
