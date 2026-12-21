from urllib.parse import urlparse
import pymysql
from pymysql.cursors import DictCursor
from .config import DATABASE_URL


def connection():
    parsed = urlparse(DATABASE_URL.replace("mysql+pymysql://", "mysql://"))
    return pymysql.connect(
        host=parsed.hostname,
        port=parsed.port or 3306,
        user=parsed.username,
        password=parsed.password,
        database=parsed.path.lstrip("/"),
        cursorclass=DictCursor,
        autocommit=False,
    )
