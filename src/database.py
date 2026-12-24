import sqlite3
from contextlib import closing

from src.config import DB_PATH, SQL_PATH


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def init_db(reset=False):
    if DB_PATH.exists():
        if reset:
            DB_PATH.unlink()
        else:
            print("Database already exists")
            return

    with closing(sqlite3.connect(DB_PATH)) as conn:
        with conn:
            sql = SQL_PATH.read_text(encoding="utf-8")
            conn.executescript(sql)

    print("Database initialized successfully")


def get_database_stats():
    tables = [
        "customers",
        "courses",
        "orders",
        "refunds",
        "certificates"
    ]

    stats = {}

    with closing(get_connection()) as conn:
        for table in tables:
            result = conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()

            stats[table] = result[0]

    return stats