import unittest
from datetime import datetime, timedelta

from app.pb import decode_contest_info
from app.scoreboard import score, label


class ScoreTest(unittest.TestCase):
    def test_old_contest(self):
        self.assertEqual(
            decode_contest_info(bytes.fromhex("080112001a020201"))[2][
                "penalty_minutes"
            ],
            20,
        )
        self.assertEqual(label(26), "AA")

    def test_penalty_ties_and_pending(self):
        start = datetime(2026, 1, 1)
        users = [dict(user_id=i) for i in range(1, 6)]
        attempts = []

        def submit(uid, second, result, status="SUCCESS", task=1):
            attempts.append(
                dict(
                    task_id=task,
                    user_id=uid,
                    record_id=len(attempts) + 1,
                    result=result,
                    status=status,
                    created_at=start + timedelta(seconds=second),
                )
            )

        submit(2, 1, "SYSTEM_ERROR", "ERROR")
        submit(2, 2, "COMPILE_ERROR")
        submit(3, 3, "TIME_LIMIT_EXCEEDED")
        submit(4, 4, "RUNTIME_ERROR")
        submit(1, 5, None, "QUEUED")
        submit(1, 60, "ACCEPTED")
        submit(2, 60, "ACCEPTED")
        submit(5, 61, "ACCEPTED")
        submit(5, 62, "WRONG_ANSWER")
        submit(5, 63, "WRONG_ANSWER", task=2)
        submit(3, 70, "ACCEPTED")
        submit(4, 71, "ACCEPTED")
        rule = dict(penalty_minutes=20, penalize_compile_error=False)
        board, rows, _ = score([1, 2], users, attempts, start, rule)
        self.assertEqual([r["rank"] for r in board["items"]], [1, 1, 3, 4, 5])
        self.assertTrue(rows[1]["task_results"][0]["pending"])
        self.assertTrue(rows[1]["task_results"][0]["first_blood"])
        self.assertEqual(rows[5]["penalty"], 1)
        self.assertEqual(rows[4]["penalty"], 21)
        rule.update(penalty_minutes=10, penalize_compile_error=True)
        _, rows, _ = score([1, 2], users, attempts, start, rule)
        self.assertEqual(rows[2]["penalty"], 11)
