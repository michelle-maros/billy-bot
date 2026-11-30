"""Seed the category taxonomy into a database that doesn't have one yet.

`transactions.category_id` is NOT NULL, so a freshly-created database accepts
no transactions at all until categories exist — and `db/schema_postgres.sql`
seeds none. This closes that gap: schema first
(`migrate_sqlite_to_supabase.py --schema-only`), then this.

Idempotent. `add_category` upserts on the unique `name`, so re-running never
duplicates a name. But it adds every standard name that's missing — on a
database where you renamed a standard category (your business instead of
"Business"), list those names under `seed_categories_skip:` in
private/user/rules.yaml first, or the seed adds them back next to yours. One caveat that matters: on conflict it deliberately leaves
`parent_id` and `spending_type` alone, so this **cannot repair** a category
that already exists with the wrong parent — it only ever adds missing ones.
Fixing a mis-parented category is a manual job.

The names below are load-bearing: `translations.py` translates categories for
display by exact English name, so seeding a different set silently drops the
whole Spanish UI for the ones that don't match. There's a test for that at the
bottom — `--check-translations`.

Usage:
    source .venv/bin/activate
    python scripts/seed_categories.py --dry-run
    python scripts/seed_categories.py
    python scripts/seed_categories.py --skip-optional     # leave out the side-business block
    python scripts/seed_categories.py --check-translations
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.db import get_connection
from db.queries import add_category

# top-level category -> {subcategory: spending_type}
#
# spending_type is `must` / `need` / `want` and is only meaningful on personal
# *expense* subcategories — income, business and settlement lines leave it
# None. Two levels only, deliberately: `get_categories()` builds its
# "Parent > Sub" display name from exactly one level of nesting.
TAXONOMY = {
    "Income": {
        "Gifts received": None,
        "Interest & dividends": None,
        "Refunds": None,
        "Salary & invoices": None,
    },
    "Food & Dining": {
        "Bars & drinks": "want",
        "Coffee shops": "want",
        "Groceries": "need",
        "Restaurants": "want",
        "Sweets & snacks": "want",
    },
    "Transportation": {
        "Fuel": "need",
        "Parking": "need",
        "Public transit": "need",
        "Rideshare & taxi": "need",
        "Tolls": "need",
        "Vehicle insurance": "need",
        "Vehicle maintenance & registration": "need",
    },
    "Housing & Home": {
        "Cleaning services": "need",
        "Home goods & maintenance": "need",
        "Phone & internet": "need",
        "Rent, mortgage & property tax": "must",
        "Utilities": "must",
    },
    "Health & Medical": {
        "Dental": "need",
        "Doctor & exams": "must",
        "Medications & pharmacy": "must",
        "Mental health": "must",
        "Prepaid healthcare plan": "must",
    },
    "Personal Care & Beauty": {
        "Hair - medical treatment": "must",
        "Hair - styling & grooming": "want",
        "Makeup": "want",
        "Nails": "want",
        "Skincare & face": "must",
        "Spa & beauty treatments": "want",
    },
    "Sports & Fitness": {
        "Cycling": "want",
        "Gym & training": "need",
        "Outdoor & hiking": "want",
        "Recovery & massage": "want",
        "Running": "want",
        "Swimming": "want",
        "Yoga": "want",
    },
    "Shopping": {
        "Accessories & jewelry": "want",
        "Clothing & footwear": "want",
        "Electronics": "want",
        "Stationery & general merchandise": "want",
    },
    "Entertainment & Leisure": {
        "Art & creative classes": "want",
        "Books & media": "want",
        "Hobbies & games": "want",
        "Weed": "want",
        "Movies & culture": "want",
        "Music & festivals": "want",
        "Nightlife & parties": "want",
    },
    "Travel": {
        "Candies": "want",
        "Entertainment": "want",
        "Flights": "want",
        "Lodging": "want",
        "Meals": "want",
        "Tours & activities": "want",
    },
    "Pets": {
        "Pet daycare & boarding": None,
        "Pet health & vet": "must",
        "Pet supplies & food": "need",
    },
    "Subscriptions & Software": {
        "Apps & streaming": "want",
    },
    "Education & Development": {
        "Courses & programs": "want",
    },
    "Insurance": {
        "Health & travel insurance": "must",
    },
    "Gifts & Giving": {
        "Family support": "need",
        "Gifts given": "want",
        "Donations": "want",
    },
    "Fees, Taxes & Professional Services": {
        "Bank & card fees": "need",
        "Professional services": "need",
        "Property tax": None,
        "Taxes": "must",
    },
    "Loans": {
        "Loan payments (I owe)": None,
        "Loans given & repaid": None,
    },
    "Savings & Investments": {
        "Investment gains": None,
        "Life insurance": None,
        "Retirement & pension": None,
    },
    "Reimbursements & Settlements": {
        "Meal & outing splits": None,
        "Other paybacks": None,
        "Trip & event splits": None,
    },
    "Work Expenses (Reimbursable)": {
        "Business travel": None,
        "Equipment & supplies": None,
    },
    "Business": {
        "Marketing & ads": None,
        "Product costs": None,
        "Sales income": None,
        "Software & tools": None,
        "Supplies & materials": None,
    },
    "Miscellaneous": {
        "Admin & documents": "need",
        "Other": None,
    },
}

# Skipped by --skip-optional: only useful if you run a side business (its own
# P&L, kept out of personal spend). Everything else is deliberately kept even if
# it looks niche — an unused category costs nothing, a missing one costs a
# re-categorise. Rename it to your business's name later if you like (and give
# the new name a Spanish name with scripts/seed_rules.py).
OPTIONAL_TOP = {"Business"}
OPTIONAL_SUB: set = set()

# Top-level categories that are not personal spend or income. The seed flags
# them (categories.exclude_from_personal_spend) when it creates them, which is
# what real_personal_spend() reads. Change it later with scripts/seed_rules.py.
EXCLUDED_FROM_PERSONAL_SPEND = {
    "Business",
    "Reimbursements & Settlements",
    "Loans",
    "Savings & Investments",
    "Work Expenses (Reimbursable)",
    "Income",
    "Miscellaneous",
}


def iter_taxonomy(skip_optional: bool):
    """Yields (top, subcategory-or-None, spending_type) in insertion order."""
    for top, subs in TAXONOMY.items():
        if skip_optional and top in OPTIONAL_TOP:
            continue
        yield top, None, None
        for sub, spending_type in subs.items():
            if skip_optional and (top, sub) in OPTIONAL_SUB:
                continue
            yield top, sub, spending_type


def check_translations() -> bool:
    """Every seeded name must have a Spanish translation, or the ES UI shows
    raw English for it. Cheap to check, easy to forget when adding a category."""
    from translations import CATEGORY_ES

    names = {top for top, _, _ in iter_taxonomy(False)}
    names |= {sub for _, sub, _ in iter_taxonomy(False) if sub}
    missing = sorted(n for n in names if n not in CATEGORY_ES)

    print(f"{len(names)} categories in the taxonomy.")
    if missing:
        print(f"\n{len(missing)} with no Spanish translation in translations.py:")
        for n in missing:
            print(f"  {n}")
        print("\nAdd them to CATEGORY_ES, or the Spanish UI will show these in English.")
        return False
    print("Every category has a Spanish translation.")
    return True


RULES_FILE = Path(__file__).resolve().parent.parent / "private" / "user" / "rules.yaml"


def owner_skip_list() -> set:
    """Standard names this owner renamed (their business instead of "Business",
    their insurer's name instead of "Life insurance"...). Listed under
    `seed_categories_skip:` in private/user/rules.yaml, so re-running this seed on
    an existing database doesn't add a duplicate next to the renamed one."""
    if not RULES_FILE.exists():
        return set()
    import yaml
    cfg = yaml.safe_load(RULES_FILE.read_text(encoding="utf-8")) or {}
    return {str(n) for n in (cfg.get("seed_categories_skip") or [])}


def seed(conn, skip_optional: bool, dry_run: bool) -> tuple[int, int]:
    existing = {r["name"] for r in conn.execute("SELECT name FROM categories").fetchall()}
    owner_skip = owner_skip_list()
    added = skipped = 0
    top_ids: dict[str, int] = {}

    for top, sub, spending_type in iter_taxonomy(skip_optional):
        name = sub or top
        if name in existing or name in owner_skip or (sub and top in owner_skip):
            skipped += 1
            continue

        if dry_run:
            print(f"  would add {'  ' + name if sub else name}")
            added += 1
            continue

        if sub is None:
            top_ids[top] = add_category(conn, top)
            if top in EXCLUDED_FROM_PERSONAL_SPEND:
                conn.execute("UPDATE categories SET exclude_from_personal_spend = true WHERE id = %s",
                             (top_ids[top],))
        else:
            parent_id = top_ids.get(top)
            if parent_id is None:
                # Parent already existed, so it wasn't inserted this run.
                parent_id = conn.execute(
                    "SELECT id FROM categories WHERE name = %s", (top,)
                ).fetchone()["id"]
                top_ids[top] = parent_id
            add_category(conn, sub, parent_id=parent_id, spending_type=spending_type)
        added += 1

    return added, skipped


def main():
    parser = argparse.ArgumentParser(description="Seed the category taxonomy.")
    parser.add_argument("--skip-optional", action="store_true",
                        help=f"Leave out the side-business block ({', '.join(sorted(OPTIONAL_TOP))}).")
    parser.add_argument("--dry-run", action="store_true",
                        help="List what would be added without writing anything.")
    parser.add_argument("--check-translations", action="store_true",
                        help="Verify every category has a Spanish translation, then exit.")
    args = parser.parse_args()

    if args.check_translations:
        sys.exit(0 if check_translations() else 1)

    conn = get_connection()
    added, skipped = seed(conn, args.skip_optional, args.dry_run)

    verb = "would add" if args.dry_run else "added"
    print(f"\n{verb} {added} categories, {skipped} already existed.")
    if args.dry_run and added:
        print("Re-run without --dry-run to apply.")


if __name__ == "__main__":
    main()
