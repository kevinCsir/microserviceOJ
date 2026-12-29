"""Apply the contest upgrade to both existing and newly initialized MySQL volumes."""

from pathlib import Path
from time import sleep

from pymysql.err import OperationalError

from .database import connection


def migrate():
    for attempt in range(60):
        try:
            db = connection()
            break
        except OperationalError as exc:
            if attempt == 59 or exc.args[0] not in (2003, 2013):
                raise
            sleep(2)
    with db, db.cursor() as cursor:
        # Connection close releases the advisory lock, including on DDL errors.
        cursor.execute("SELECT GET_LOCK('oj:002_contests', 60) AS acquired")
        if cursor.fetchone()["acquired"] != 1:
            raise RuntimeError("Contest migration lock timeout")
        migrations = Path(__file__).resolve().parents[2] / "migrations"
        cursor.execute("SHOW COLUMNS FROM tasks LIKE 'contest_id'")
        if not cursor.fetchone():
            path = migrations / "002_contests.sql"
            for statement in path.read_text().split(";"):
                if statement.strip():
                    cursor.execute(statement)

        cursor.execute("SHOW INDEX FROM submissions WHERE Key_name = 'idx_submissions_contest_user_task'")
        if cursor.fetchone():
            return
        add_column, backfill, add_index, _ = (
            migrations / "003_contest_submissions.sql"
        ).read_text().split(";")
        cursor.execute("SHOW COLUMNS FROM submissions LIKE 'contest_id'")
        if not cursor.fetchone():
            cursor.execute(add_column)
        cursor.execute(backfill)
        db.commit()
        cursor.execute(add_index)


if __name__ == "__main__":
    migrate()
