"""Apply db/schema_postgres.sql to Supabase, and optionally seed it from SQLite.

Two jobs in one script, deliberately separable:

1. **Apply the schema** — the ongoing job. This is how schema changes reach
   Supabase (add a table to the .sql, re-run this). Pure Postgres, touches no
   SQLite, and idempotent: every statement is CREATE ... IF NOT EXISTS or
   DROP+CREATE VIEW, so re-running also picks up tables added after the first
   migration instead of silently skipping them.
2. **Copy the rows from the old SQLite db** — the one-time job, already done on
   2026-07-15. Non-destructive to the source: opens budget.db read-only and
   never deletes it. Guarded so a partial prior run doesn't duplicate rows
   (see `_table_empty`).

Job 2 is skipped when there's no SQLite file to copy from, which is the normal
state now — budget.db is a frozen backup, not live data. It used to abort the
whole script, which meant losing the ability to apply schema changes the moment
that file moved or went away.

Usage:
    source .venv/bin/activate
    python scripts/migrate_sqlite_to_supabase.py                # schema, then copy if a source is found
    python scripts/migrate_sqlite_to_supabase.py --schema-only  # schema only, never looks for SQLite
    python scripts/migrate_sqlite_to_supabase.py --sqlite PATH  # copy from a specific file
"""
import argparse
import os
import sqlite3
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = REPO_ROOT / "db" / "schema_postgres.sql"

# Searched in order when --sqlite isn't given. The second entry is where the
# roadmap's Phase 1 relocates data/ to; listing both means that move won't take
# schema migrations down with it.
SQLITE_CANDIDATES = [
    REPO_ROOT / "data" / "budget.db",
    REPO_ROOT / "private" / "user" / "data" / "budget.db",
]

# (table, columns-in-insert-order). categories.parent_id is loaded as NULL in
# pass 1 and patched in pass 2 to satisfy the self-referencing FK.
TABLES = [
    ("accounts", ["id", "name", "currency", "account_type", "is_archived"]),
    ("categories", ["id", "name", "parent_id", "spending_type"]),
    ("transactions", [
        "id", "account_id", "category_id", "type", "payment_type", "amount", "date",
        "note", "payee", "labels", "source", "needs_review", "created_at",
    ]),
    ("transfers", [
        "id", "from_account_id", "to_account_id", "from_amount", "to_amount",
        "date", "note", "source", "created_at",
    ]),
    ("budgets", ["id", "category_id", "currency", "monthly_amount", "effective_month", "updated_at"]),
    ("loans", [
        "id", "name", "currency", "principal", "monthly_rate", "term_months",
        "monthly_insurance", "start_date", "note", "is_active", "created_at",
    ]),
    ("pending_bot_messages", ["id", "chat_id", "message_text", "telegram_message_id", "received_at"]),
]


def _table_empty(pg_conn, table: str) -> bool:
    return pg_conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() is None


def apply_schema(pg_conn):
    # Every statement in schema_postgres.sql is written to be idempotent
    # (CREATE TABLE/INDEX IF NOT EXISTS, DROP VIEW IF EXISTS + CREATE VIEW),
    # so it's always safe to re-run the whole file — this also means a table
    # added to the schema after the first migration (e.g. pending_email_candidates)
    # gets picked up on a later run instead of being silently skipped.
    print("Applying db/schema_postgres.sql ...")
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        statements = [s.strip() for s in f.read().split(";") if s.strip()]
    for statement in statements:
        pg_conn.execute(statement)
    print("Schema applied.")


def copy_table(sqlite_conn, pg_conn, table: str, columns: list[str]):
    if not _table_empty(pg_conn, table):
        print(f"  {table}: already has rows in Supabase, skipping copy.")
        return 0
    col_list = ", ".join(columns)
    rows = sqlite_conn.execute(f"SELECT {col_list} FROM {table} ORDER BY id").fetchall()
    if not rows:
        print(f"  {table}: source is empty, nothing to copy.")
        return 0

    if table == "categories":
        # Pass 1: insert with parent_id forced NULL to satisfy the self-FK
        # regardless of insertion order.
        insert_cols = [c for c in columns if c != "parent_id"]
        placeholders = ", ".join(["%s"] * len(insert_cols))
        with pg_conn.cursor() as cur:
            cur.executemany(
                f"INSERT INTO categories ({', '.join(insert_cols)}) VALUES ({placeholders})",
                [tuple(r[c] for c in insert_cols) for r in rows],
            )
        # Pass 2: patch in parent_id now that every category id exists.
        for r in rows:
            if r["parent_id"] is not None:
                pg_conn.execute(
                    "UPDATE categories SET parent_id = %s WHERE id = %s",
                    (r["parent_id"], r["id"]),
                )
    else:
        placeholders = ", ".join(["%s"] * len(columns))
        with pg_conn.cursor() as cur:
            cur.executemany(
                f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})",
                [tuple(r[c] for c in columns) for r in rows],
            )

    print(f"  {table}: copied {len(rows)} rows.")
    return len(rows)


def reset_sequences(pg_conn):
    for table, _ in TABLES:
        pg_conn.execute(
            f"""SELECT setval(
                pg_get_serial_sequence('{table}', 'id'),
                COALESCE((SELECT MAX(id) FROM {table}), 1)
            )"""
        )
    print("Identity sequences reset to MAX(id) per table.")


def verify(sqlite_conn, pg_conn) -> bool:
    ok = True
    print("\n--- Verification ---")

    for table, _ in TABLES:
        sqlite_count = sqlite_conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]
        pg_count = pg_conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]
        status = "OK" if sqlite_count == pg_count else "MISMATCH"
        if sqlite_count != pg_count:
            ok = False
        print(f"  row count {table}: sqlite={sqlite_count} supabase={pg_count} [{status}]")

    sqlite_balances = {
        (r["name"], r["currency"]): r["balance"]
        for r in sqlite_conn.execute(
            "SELECT name, currency, balance FROM account_balances"
        ).fetchall()
    }
    pg_balances = {
        (r["name"], r["currency"]): r["balance"]
        for r in pg_conn.execute("SELECT name, currency, balance FROM account_balances").fetchall()
    }
    for key in sqlite_balances.keys() | pg_balances.keys():
        s_bal = sqlite_balances.get(key)
        p_bal = pg_balances.get(key)
        diff = None if s_bal is None or p_bal is None else abs(s_bal - p_bal)
        status = "OK" if diff is not None and diff <= 1e-6 else "MISMATCH"
        if status == "MISMATCH":
            ok = False
        name, currency = key
        print(f"  balance {name} ({currency}): sqlite={s_bal} supabase={p_bal} [{status}]")

    sqlite_sums = {
        (r["currency"], r["type"]): r["total"]
        for r in sqlite_conn.execute(
            """SELECT a.currency, t.type, SUM(t.amount) AS total
               FROM transactions t JOIN accounts a ON a.id = t.account_id
               GROUP BY a.currency, t.type"""
        ).fetchall()
    }
    pg_sums = {
        (r["currency"], r["type"]): r["total"]
        for r in pg_conn.execute(
            """SELECT a.currency, t.type, SUM(t.amount) AS total
               FROM transactions t JOIN accounts a ON a.id = t.account_id
               GROUP BY a.currency, t.type"""
        ).fetchall()
    }
    for key in sqlite_sums.keys() | pg_sums.keys():
        s_sum = sqlite_sums.get(key)
        p_sum = pg_sums.get(key)
        diff = None if s_sum is None or p_sum is None else abs(s_sum - p_sum)
        status = "OK" if diff is not None and diff <= 1e-6 else "MISMATCH"
        if status == "MISMATCH":
            ok = False
        currency, type_ = key
        print(f"  sum {type_} ({currency}): sqlite={s_sum} supabase={p_sum} [{status}]")

    return ok


def parse_args():
    parser = argparse.ArgumentParser(
        description="Apply the Postgres schema to Supabase, optionally seeding it from the old SQLite db.",
    )
    parser.add_argument(
        "--schema-only",
        action="store_true",
        help="Apply the schema and stop. Never looks for a SQLite source.",
    )
    parser.add_argument(
        "--sqlite",
        metavar="PATH",
        type=Path,
        help="SQLite db to copy rows from. Must exist if given. Without it, "
             "the default locations are searched and the copy is skipped if none is found.",
    )
    return parser.parse_args()


def resolve_sqlite_path(explicit: Path | None) -> Path | None:
    """The source to copy from, or None if the copy should be skipped.

    An explicit --sqlite that doesn't exist is an error (the caller asked for a
    copy), while simply not having a source is not — that's the normal state.
    """
    if explicit is not None:
        if not explicit.exists():
            print(f"Source SQLite db not found at {explicit}", file=sys.stderr)
            sys.exit(1)
        return explicit
    return next((p for p in SQLITE_CANDIDATES if p.exists()), None)


def copy_from_sqlite(sqlite_path: Path, pg_conn) -> bool:
    sqlite_conn = sqlite3.connect(sqlite_path)
    sqlite_conn.row_factory = sqlite3.Row
    try:
        print(f"\nCopying tables from {sqlite_path} ...")
        for table, columns in TABLES:
            copy_table(sqlite_conn, pg_conn, table, columns)

        reset_sequences(pg_conn)

        return verify(sqlite_conn, pg_conn)
    finally:
        sqlite_conn.close()


def main():
    args = parse_args()

    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        print("DATABASE_URL is not set (check your .env)", file=sys.stderr)
        sys.exit(1)

    sqlite_path = None if args.schema_only else resolve_sqlite_path(args.sqlite)

    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as pg_conn:
        apply_schema(pg_conn)

        if args.schema_only:
            print("\n--schema-only: the SQLite copy was not attempted.")
            sys.exit(0)

        if sqlite_path is None:
            searched = "\n".join(f"    {p}" for p in SQLITE_CANDIDATES)
            print(
                "\nNo SQLite source found, so no rows were copied. Searched:\n"
                f"{searched}\n"
                "This is the expected outcome when you're only applying schema changes\n"
                "(the usual case) or setting up a fresh database. Pass --sqlite PATH to\n"
                "copy from a specific file."
            )
            sys.exit(0)

        ok = copy_from_sqlite(sqlite_path, pg_conn)

    print("\n" + ("Migration verified OK." if ok else "Migration verification FAILED — see MISMATCH rows above."))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
