"""
db.py – PostgreSQL connection helper using psycopg2.
Every function opens its own connection (simple for a student project).
Uses RealDictCursor so rows come back as dictionaries.
"""
import threading

import psycopg2
from psycopg2 import pool as pg_pool
from psycopg2.extras import RealDictCursor
import config

# Connections are reused from a small pool instead of being opened for every query.
# Opening a new connection is slow, especially on Windows, so this keeps responses fast.
_pool = None
_pool_lock = threading.Lock()


def _get_pool():
    global _pool
    with _pool_lock:
        if _pool is None:
            _pool = pg_pool.ThreadedConnectionPool(
                1, 10,
                dbname=config.DB_NAME,
                user=config.DB_USER,
                password=config.DB_PASSWORD,
                host=config.DB_HOST,
                port=config.DB_PORT,
            )
        return _pool


def _borrow():
    """Take a connection from the pool."""
    return _get_pool().getconn()


def _release(conn):
    """Return a connection to the pool, after rolling back anything left open."""
    try:
        conn.rollback()
    except Exception:
        pass
    _get_pool().putconn(conn)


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
    conn = _borrow()
    try:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute(sql, params or ())
        rows = cur.fetchall()
        return rows[0] if one and rows else (None if one else rows)
    finally:
        _release(conn)


def execute(sql, params=None):
    """Run an INSERT / UPDATE / DELETE and commit. Returns row count."""
    conn = _borrow()
    try:
        cur = conn.cursor()
        cur.execute(sql, params or ())
        rowcount = cur.rowcount
        conn.commit()
        return rowcount
    finally:
        _release(conn)


def execute_returning(sql, params=None):
    """Run INSERT … RETURNING and return the row as a dict."""
    conn = _borrow()
    try:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute(sql, params or ())
        row = cur.fetchone()
        conn.commit()
        return row
    finally:
        _release(conn)


def run_script(path):
    """Execute a .sql file (e.g. schema.sql)."""
    conn = _borrow()
    try:
        cur = conn.cursor()
        with open(path, "r", encoding="utf-8") as f:
            cur.execute(f.read())
        conn.commit()
    finally:
        _release(conn)
