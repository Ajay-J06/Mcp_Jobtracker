import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path(__file__).with_name("jobs.db")


def run(sql, params=()):
    """Run one SQL statement and return (rows, last_row_id, changed_count)."""
    with closing(sqlite3.connect(DB_PATH)) as con:
        con.row_factory = sqlite3.Row
        with con:  # commits on success
            con.execute("""CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT NOT NULL,
                role TEXT NOT NULL,
                applied_on TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'applied')""")
            cur = con.execute(sql, params)
            rows = [dict(r) for r in cur.fetchall()]
            return rows, cur.lastrowid, cur.rowcount
