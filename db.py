"""
db.py – PostgreSQL connection helper using psycopg2.
Every function opens its own connection (simple for a student project).
Uses RealDictCursor so rows come back as dictionaries.
"""
import psycopg2
from psycopg2.extras import RealDictCursor
import config


def get_conn():
    """Return a new database connection."""
    return psycopg2.connect(
        dbname=config.DB_NAME,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        host=config.DB_HOST,
        port=config.DB_PORT,
    )


def query(sql, params=None, one=False):
    """Run a SELECT and return rows as dicts (or one dict if one=True)."""
    conn = get_conn()
    try:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute(sql, params or ())
        rows = cur.fetchall()
        return rows[0] if one and rows else (None if one else rows)
    finally:
        conn.close()


def execute(sql, params=None):
    """Run an INSERT / UPDATE / DELETE and commit. Returns row count."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, params or ())
        rowcount = cur.rowcount
        conn.commit()
        return rowcount
    finally:
        conn.close()


def execute_returning(sql, params=None):
    """Run INSERT … RETURNING and return the row as a dict."""
    conn = get_conn()
    try:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute(sql, params or ())
        row = cur.fetchone()
        conn.commit()
        return row
    finally:
        conn.close()


def run_script(path):
    """Execute a .sql file (e.g. schema.sql)."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        with open(path, "r", encoding="utf-8") as f:
            cur.execute(f.read())
        conn.commit()
    finally:
        conn.close()
