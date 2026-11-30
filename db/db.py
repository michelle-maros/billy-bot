"""Postgres (Supabase) connection helper for the budget manager."""
import os
import threading

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()

DSN = os.environ.get("DATABASE_URL")


def get_connection() -> psycopg.Connection:
    if not DSN:
        raise RuntimeError("DATABASE_URL is not set (check your .env)")
    # connect_timeout: without it a stalled pooler connection hangs the
    # caller forever — on Railway that meant BillyBot went silent on a
    # message (2026-10-02) instead of failing into its error reply.
    return psycopg.connect(DSN, autocommit=True, row_factory=dict_row, connect_timeout=10)


_pool = None
_pool_lock = threading.Lock()


def _get_pool():
    """Process-wide pool for the API. Opening a fresh connection to the
    Supabase pooler takes over a second (TLS + auth), and the API used to pay
    that on every request — several times per bot message. Created lazily so
    scripts that never use it don't open anything."""
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                if not DSN:
                    raise RuntimeError("DATABASE_URL is not set (check your .env)")
                from psycopg_pool import ConnectionPool

                _pool = ConnectionPool(
                    DSN,
                    min_size=1,
                    max_size=int(os.environ.get("DB_POOL_MAX_SIZE") or 5),
                    # Same settings as get_connection(). prepare_threshold=None
                    # keeps it safe if DATABASE_URL ever moves to the
                    # transaction-mode pooler (port 6543), which can't handle
                    # server-side prepared statements on long-lived connections.
                    kwargs={"autocommit": True, "row_factory": dict_row, "connect_timeout": 10,
                            "prepare_threshold": None},
                    # The Supabase pooler drops idle clients; checking on checkout
                    # turns a dead connection into a fresh one instead of an error.
                    check=ConnectionPool.check_connection,
                    max_idle=300,
                    timeout=15,
                    name="api",
                    open=True,
                )
    return _pool


def acquire_connection() -> psycopg.Connection:
    """A pooled connection — always hand it back with release_connection()."""
    return _get_pool().getconn()


def release_connection(conn: psycopg.Connection) -> None:
    _get_pool().putconn(conn)


def init_db(conn: psycopg.Connection) -> None:
    """No-op: schema lives in db/schema_postgres.sql, applied once out-of-band
    via scripts/migrate_sqlite_to_supabase.py. Kept so existing call sites
    (Streamlit pages, bot handlers) don't need editing."""
    return


def query_df(conn: psycopg.Connection, sql: str, params: tuple = ()):
    """Run a SELECT and return a pandas DataFrame."""
    import pandas as pd

    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [d.name for d in cur.description]
        return pd.DataFrame(cur.fetchall(), columns=cols)
