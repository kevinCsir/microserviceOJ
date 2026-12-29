"""Run with httpx and OJ_TEST_MYSQL_SOCKET pointing at a temporary MySQL 8 instance."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pymysql
from fastapi.testclient import TestClient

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
        self.call("admin/contests/1", 1, self.contest, "PUT")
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
        self.call("admin/tasks/2", 1, {**self.task, "contest_id": None}, "PUT", code=422)
        self.assertEqual(self.call(path, 1)["task_ids"], [1, 2])
        self.call(path, 1, self.contest, "PUT")
        self.assertIsNone(self.call("admin/tasks/2", 1)["contest_id"])
        self.assertEqual(self.call(path, 1)["task_ids"], [1])
        self.call(path, 1, {**self.contest, "task_ids": []}, "PUT")
        self.assertEqual(len(self.call("tasks")), 2)
