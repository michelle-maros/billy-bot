"""Load shared-expense (couple/household) configuration into the database.

Reads `private/user/household.yaml` (copy of `household.example.yaml`) and
writes it to `household_settings`, `household_ledger_accounts` and
`household_settlements`. The database is what the bot, the API and
`couple_expenses_report.py` read at runtime, so a gitignored file alone would
never reach Railway. Idempotent: re-running updates names/accounts and skips
settlements it already has (same currency + resume_from).

Run schema first if the household tables don't exist yet:
    python scripts/migrate_sqlite_to_supabase.py --schema-only

Usage:
    source .venv/bin/activate
    python scripts/seed_household.py --dry-run
    python scripts/seed_household.py
    python scripts/seed_household.py --config path/to/household.yaml
"""
import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from db.db import get_connection
from db.queries import record_household_settlement

DEFAULT_CONFIG = ROOT / "private" / "user" / "household.yaml"


def main():
    ap = argparse.ArgumentParser(description="Seed household (couple expenses) config.")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--dry-run", action="store_true", help="Show what would change, write nothing.")
    args = ap.parse_args()

    path = Path(args.config)
    if not path.exists():
        sys.exit(f"{path} not found — copy private/user/household.example.yaml to household.yaml first.")
    cfg = yaml.safe_load(path.read_text()) or {}

    conn = get_connection()
    accounts = {r["name"]: r["currency"] for r in conn.execute("SELECT name, currency FROM accounts").fetchall()}

    problems = []
    ledger = {k.upper(): v for k, v in (cfg.get("ledger_accounts") or {}).items()}
    for cur, name in ledger.items():
        if name not in accounts:
            problems.append(f"ledger account '{name}' ({cur}) doesn't exist in `accounts` — create it first")
        elif accounts[name].upper() != cur:
            problems.append(f"ledger account '{name}' has currency {accounts[name]}, not {cur}")
    if problems:
        sys.exit("Fix before seeding:\n  - " + "\n  - ".join(problems))

    settings = {k: str(cfg[k]) for k in ("owner_name", "partner_name", "base_currency", "language") if cfg.get(k)}
    existing = {(r["currency"], r["resume_from"]) for r in conn.execute(
        "SELECT currency, resume_from FROM household_settlements").fetchall()}
    new_settlements = [s for s in (cfg.get("settlements") or [])
                       if (s["currency"].upper(), str(s["resume_from"])) not in existing]

    print(f"settings:         {settings}")
    print(f"ledger accounts:  {ledger}")
    print(f"settlements:      {len(new_settlements)} new, {len(cfg.get('settlements') or []) - len(new_settlements)} already there")
    if args.dry_run:
        print("\n(dry run — nothing written)")
        return

    for k, v in settings.items():
        conn.execute(
            "INSERT INTO household_settings (key, value) VALUES (%s, %s) "
            "ON CONFLICT (key) DO UPDATE SET value = excluded.value", (k, v))
    for cur, name in ledger.items():
        conn.execute(
            "INSERT INTO household_ledger_accounts (currency, account_name) VALUES (%s, %s) "
            "ON CONFLICT (currency) DO UPDATE SET account_name = excluded.account_name", (cur, name))
    for s in new_settlements:
        record_household_settlement(
            conn, s["currency"], str(s["resume_from"]), s.get("amount"), s.get("paid_by"),
            s.get("paid_to"), s.get("rate_note"), s.get("report_path"), s.get("note"))
    print("\nDone.")


if __name__ == "__main__":
    main()
