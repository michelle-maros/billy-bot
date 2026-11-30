"""Load per-account and per-category rules into the database.

Reads `private/user/rules.yaml` (copy of `private/user/rules.example.yaml`) and
writes the rule columns on `accounts` and `categories`: the 4x1000 bank group,
event accounts, bank-notification aliases, English/Spanish display names,
personal-spend exclusions and hints for the Telegram bot. These used to be
hard-coded lists of one person's account names in db/queries.py. The database,
not the file, is what the API and the bot read, because a gitignored file never
reaches Railway.

Only the keys you list are written, so re-running is safe. To switch a rule
off, set it explicitly (false / null / []).

The same file can also hold `seed_categories_skip:` — standard category names
that scripts/seed_categories.py must not add because you renamed them (e.g.
your business instead of "Business"). See rules.example.yaml.

Run the schema first if the columns don't exist yet:
    python scripts/migrate_sqlite_to_supabase.py --schema-only

Usage:
    python scripts/seed_rules.py --dry-run
    python scripts/seed_rules.py
    python scripts/seed_rules.py --config path/to/rules.yaml
"""
import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from db.db import get_connection

DEFAULT_CONFIG = ROOT / "private" / "user" / "rules.yaml"

def _text(v):
    return (" ".join(str(v).split()) or None) if v is not None else None


def _text_list(v):
    """A list of names. A single string counts as a one-item list (iterating
    it would split it into letters)."""
    if v is None:
        return None
    if isinstance(v, str):
        v = [v]
    if not isinstance(v, (list, tuple)):
        raise ValueError(f"expected a list of names, got {v!r}")
    return [str(a).strip() for a in v if str(a).strip()] or None


def _flag(v):
    """true/false only. A quoted "false" must not become True."""
    if isinstance(v, bool):
        return v
    if isinstance(v, str) and v.strip().lower() in ("true", "false"):
        return v.strip().lower() == "true"
    raise ValueError(f"expected true or false, got {v!r}")


# yaml key -> (column, normalizer)
ACCOUNT_KEYS = {
    "gmf_group": ("gmf_group", _text),
    "event_account": ("is_event_account", _flag),
    "notification_aliases": ("notification_aliases", _text_list),
    "aliases": ("aliases", _text_list),
    "name_en": ("name_en", _text),
}
CATEGORY_KEYS = {
    "exclude_from_personal_spend": ("exclude_from_personal_spend", _flag),
    "name_es": ("name_es", _text),
    "agent_hint": ("agent_hint", _text),
}


def plan_updates(conn, table, entries, keys):
    """Returns (updates, problems): updates = [(name, {column: value})] that differ
    from what's stored."""
    columns = sorted({col for col, _ in keys.values()})
    extra = ", parent_id" if table == "categories" else ""
    rows = {r["name"]: r for r in conn.execute(f"SELECT name, {', '.join(columns)}{extra} FROM {table}").fetchall()}
    updates, problems = [], []
    for name, rules in (entries or {}).items():
        if name not in rows:
            problems.append(f"{table}: '{name}' doesn't exist")
            continue
        unknown = set(rules or {}) - set(keys)
        if unknown:
            problems.append(f"{table}: '{name}' has unknown keys {sorted(unknown)} (allowed: {sorted(keys)})")
            continue
        changes = {}
        for key, value in (rules or {}).items():
            col, norm = keys[key]
            try:
                new = norm(value)
            except ValueError as exc:
                problems.append(f"{table}: '{name}' {key}: {exc}")
                continue
            if rows[name][col] != new:
                changes[col] = new
        if table == "categories" and changes.get("exclude_from_personal_spend") and rows[name].get("parent_id"):
            problems.append(f"categories: '{name}' is a subcategory — exclude_from_personal_spend only "
                            "counts on top-level categories, set it on the parent instead")
        if changes:
            updates.append((name, changes))
    return updates, problems


def main():
    ap = argparse.ArgumentParser(description="Seed per-account / per-category rules.")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--dry-run", action="store_true", help="Show what would change, write nothing.")
    args = ap.parse_args()

    path = Path(args.config)
    if not path.exists():
        sys.exit(f"{path} not found — copy private/user/rules.example.yaml to rules.yaml first.")
    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    conn = get_connection()
    acc_updates, acc_problems = plan_updates(conn, "accounts", cfg.get("accounts"), ACCOUNT_KEYS)
    cat_updates, cat_problems = plan_updates(conn, "categories", cfg.get("categories"), CATEGORY_KEYS)
    problems = acc_problems + cat_problems
    if problems:
        sys.exit("Fix before seeding:\n  - " + "\n  - ".join(problems))

    for table, updates in (("accounts", acc_updates), ("categories", cat_updates)):
        print(f"{table}: {len(updates)} to update")
        for name, changes in updates:
            print(f"  {name}: {changes}")
    if args.dry_run:
        print("\n(dry run — nothing written)")
        return

    # One transaction: a failure halfway leaves nothing half-applied.
    with conn.transaction():
        for table, updates in (("accounts", acc_updates), ("categories", cat_updates)):
            for name, changes in updates:
                sets = ", ".join(f"{col} = %s" for col in changes)
                conn.execute(f"UPDATE {table} SET {sets} WHERE name = %s", (*changes.values(), name))
    print("\nDone.")


if __name__ == "__main__":
    main()
