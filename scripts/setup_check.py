"""Setup doctor: shows which setup stages are done and what to do next.

    python scripts/setup_check.py

It only reads. It never prints secret values (only whether a variable is set)
and never writes to the database. The setup-guide skill runs it after every
step to decide what to do next. Exit code is 1 while a required stage is
missing, 0 when the basics work.
"""
import importlib
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

OK, TODO, OPT = "OK  ", "TODO", "skip"
results = []  # (status, stage, detail, next_step)


def add(status, stage, detail="", next_step=""):
    results.append((status, stage, detail, next_step))


def check_python_packages():
    missing = []
    for mod in ("psycopg", "dotenv", "fastapi", "httpx", "yaml", "openpyxl"):
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        add(TODO, "Python packages", "missing: " + ", ".join(missing),
            "python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt")
        return False
    add(OK, "Python packages")
    return True


def load_env():
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(REPO / ".env")


def check_env():
    if (REPO / ".env").exists():
        add(OK, "Environment file", ".env exists")
    elif os.environ.get("DATABASE_URL"):
        add(OK, "Environment file", "no .env, variables come from the environment")
    else:
        add(TODO, "Environment file", ".env not found", "cp .env.example .env")
    if os.environ.get("DATABASE_URL"):
        add(OK, "DATABASE_URL", "set")
    else:
        add(TODO, "DATABASE_URL", "not set",
            "Put your Supabase pooler connection string in .env as DATABASE_URL")
    if os.environ.get("HOME_TIMEZONE"):
        add(OK, "HOME_TIMEZONE", os.environ["HOME_TIMEZONE"])
    else:
        add(TODO, "HOME_TIMEZONE", "not set, the app will use UTC",
            "Ask the user for their IANA time zone and set HOME_TIMEZONE in .env")
    for var, why in (("SUPABASE_URL", "login check for the deployed API"),
                     ("ALLOWED_USER_EMAILS", "who may log in")):
        add(OK if os.environ.get(var) else OPT, var, "set" if os.environ.get(var) else f"not set ({why}, needed before deploying)")
    bot_vars = ("TELEGRAM_BOT_TOKEN", "ANTHROPIC_API_KEY", "TELEGRAM_WEBHOOK_SECRET")
    if all(os.environ.get(v) for v in bot_vars):
        add(OK, "Telegram bot variables", "set")
    else:
        add(OPT, "Telegram bot variables", "not set (only if the user wants the bot)",
            "See docs/telegram-bot.md")


def check_database():
    if not os.environ.get("DATABASE_URL"):
        return
    try:
        from db.db import get_connection
        conn = get_connection()
        conn.execute("SELECT 1")
    except Exception as exc:  # report, do not crash
        msg = str(exc).strip().splitlines()[0][:120]
        add(TODO, "Database connection", msg,
            "Check DATABASE_URL: use the Supabase pooler host (aws-*.pooler.supabase.com), not db.<ref>.supabase.co")
        return
    add(OK, "Database connection")

    def count(sql):
        try:
            return conn.execute(sql).fetchone()["n"]
        except Exception:
            return None

    tables = {r["tablename"] for r in conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public'").fetchall()}
    needed = {"accounts", "categories", "transactions", "transfers", "budgets", "household_settings"}
    if needed - tables:
        add(TODO, "Schema", "missing tables: " + ", ".join(sorted(needed - tables)),
            "python scripts/migrate_sqlite_to_supabase.py --schema-only")
        return
    add(OK, "Schema")

    cats = count("SELECT count(*) AS n FROM categories")
    if not cats:
        add(TODO, "Categories", "none yet", "python scripts/seed_categories.py --skip-optional")
    else:
        add(OK, "Categories", f"{cats} categories")

    accts = count("SELECT count(*) AS n FROM accounts")
    if not accts:
        add(TODO, "Accounts", "none yet",
            'python scripts/add_account.py --name "..." --currency EUR (add --type credit_card for cards)')
    else:
        add(OK, "Accounts", f"{accts} accounts")

    txs = count("SELECT count(*) AS n FROM transactions")
    add(OK if txs else OPT, "Transactions", f"{txs} transactions" if txs else "none yet (fine for a fresh start)")

    rules = count("""SELECT (SELECT count(*) FROM accounts WHERE gmf_group IS NOT NULL OR aliases IS NOT NULL
                            OR notification_aliases IS NOT NULL OR is_event_account OR name_en IS NOT NULL)
                          + (SELECT count(*) FROM categories WHERE agent_hint IS NOT NULL OR name_es IS NOT NULL) AS n""")
    add(OK if rules else OPT, "Rules", "applied" if rules else "none (optional, needs accounts first)",
        "" if rules else "cp private/user/rules.example.yaml private/user/rules.yaml, edit, then python scripts/seed_rules.py")

    hh = count("SELECT count(*) AS n FROM household_settings")
    add(OK if hh else OPT, "Household sharing", "configured" if hh else "not configured (only if sharing expenses)",
        "" if hh else "See README step 6")
    conn.close()


def main():
    ok_pkgs = check_python_packages()
    load_env()
    check_env()
    if ok_pkgs:
        check_database()

    width = max(len(r[1]) for r in results)
    for status, stage, detail, _ in results:
        print(f"[{status}] {stage.ljust(width)}  {detail}")
    todo = [r for r in results if r[0] == TODO]
    print()
    if todo:
        first = todo[0]
        print(f"Next step: {first[1]}" + (f" -> {first[3]}" if first[3] else ""))
        return 1
    print("Basics work. Optional stages marked 'skip' can be done whenever the user wants.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
