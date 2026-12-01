"""Generate a blank, fillable Excel template for bootstrapping a new database.

Part of Phase 6 ("shareable template") — the gap the roadmap flagged as
"there is still no documented path from a fresh clone to a populated
database." Companion to `scripts/import_excel_template.py`, which reads a
filled-in copy of this template.

The category dropdown is built from `scripts/seed_categories.py`'s static
`TAXONOMY` (via `iter_taxonomy(skip_optional=True)`) — **not** a live
database query. That's deliberate, not a convenience: this template ships
in the repo (`templates/budget-template.xlsx`, tracked in git, unlike
everything under `private/`), so its contents must never depend on whoever's
database happens to generate it. An earlier version of this script read
`get_categories()` off a live connection, which meant the owner's own
account-specific categories (her business, her insurance policy) leaked
into what was supposed to be a generic template.

`--skip-optional` alone isn't a generic-enough cut, though — it only drops
what's *identifiably* one person's (a named business, a named insurance
policy), not categories that are still broadly-shaped but happen to
enumerate one person's specific hobbies (seven individual sports,
Nails/Makeup/Spa as separate lines, splitting trip
costs with friends). `GENERIC_SUBCATEGORY_ALLOWLIST` below is a second,
hand-curated filter on top of `--skip-optional` for exactly that — see its
own comment.

No database connection at all is required to run this script. Regenerate
and commit the output whenever TAXONOMY changes:

    source .venv/bin/activate
    python scripts/generate_excel_template.py
    git add templates/budget-template.xlsx

For your own data: **copy** the tracked template to
`private/user/onboarding/budget-template.xlsx` (gitignored) before filling
it in — never fill in and commit the tracked copy directly. Read the
"Instrucciones" sheet, fill in Cuentas / Transacciones / Transferencias,
delete the example rows, then run `import_excel_template.py` against your
copy.
"""
import sys
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

# scripts/ is this file's own directory, already on sys.path for a script
# invoked as `python scripts/generate_excel_template.py`.
from seed_categories import iter_taxonomy

OUT_PATH = REPO_ROOT / "templates" / "budget-template.xlsx"

# A further curation on top of seed_categories.py's --skip-optional: that
# flag only drops what's *identifiably* one person's (a named business, a
# named insurance policy). It doesn't touch categories that are still
# generally-shaped but happen to reflect one person's specific hobbies and
# situations (seven individual sports, Nails/Makeup/Spa as separate lines,
# splitting trip costs with friends) —
# fine for the taxonomy that actually seeds a database (comprehensive is
# the right call there, per that file's own comment: "an unused category
# costs nothing, a missing one costs a re-categorise"), wrong for a
# template's dropdown, which should read as usable by anyone. This maps
# each top-level category to the specific, more universal subset of its
# subcategories to offer here — `None` means "keep every subcategory
# in TAXONOMY, this one has no niche ones to drop." Every name below must
# be an exact, existing name from TAXONOMY (not a rename) so it still
# validates against a database seeded with `--skip-optional`.
GENERIC_SUBCATEGORY_ALLOWLIST: dict[str, set[str] | None] = {
    "Income": None,
    "Food & Dining": None,
    "Transportation": None,
    "Housing & Home": None,
    "Health & Medical": None,
    "Personal Care & Beauty": {"Hair - styling & grooming", "Skincare & face"},
    "Sports & Fitness": {"Gym & training", "Outdoor & hiking"},
    "Shopping": None,
    "Entertainment & Leisure": {"Books & media", "Hobbies & games", "Movies & culture", "Nightlife & parties"},
    "Travel": {"Flights", "Lodging", "Meals", "Tours & activities"},
    "Pets": {"Pet health & vet", "Pet supplies & food"},
    "Subscriptions & Software": None,
    "Education & Development": None,
    "Insurance": None,
    "Gifts & Giving": None,
    "Fees, Taxes & Professional Services": None,
    "Loans": None,
    "Savings & Investments": {"Investment gains", "Retirement & pension"},
    "Reimbursements & Settlements": {"Other paybacks"},
    "Work Expenses (Reimbursable)": None,
    "Miscellaneous": None,
}

# Kept in sync by hand with frontend/src/lib/constants.ts and the CURRENCIES
# lists in app_pages/-era Streamlit code (now gone) — there's no single
# shared source for this list anywhere in the codebase, Python or TS.
CURRENCIES = ["COP", "USD", "EUR", "MXN", "PEN"]
ACCOUNT_TYPES = ["cash", "credit_card", "investment"]
PAYMENT_TYPES = ["cash", "credit_card", "transfer"]
TRANSACTION_TYPES = ["income", "expense"]

HEADER_FILL = PatternFill("solid", fgColor="1F2937")
HEADER_FONT = Font(color="FFFFFF", bold=True)
EXAMPLE_FILL = PatternFill("solid", fgColor="FEF3C7")


def category_display_names() -> list[str]:
    """Same 'Parent' / 'Parent > Sub' shape as db/queries.py's
    get_categories(), built from the static taxonomy instead of a live
    query — see the module docstring for why that distinction matters here.
    Further filtered through GENERIC_SUBCATEGORY_ALLOWLIST — see its
    comment for why --skip-optional alone isn't a generic-enough cut."""
    names = []
    for top, sub, _spending_type in iter_taxonomy(skip_optional=True):
        if top not in GENERIC_SUBCATEGORY_ALLOWLIST:
            continue
        if sub is None:
            names.append(top)
            continue
        allowed_subs = GENERIC_SUBCATEGORY_ALLOWLIST[top]
        if allowed_subs is not None and sub not in allowed_subs:
            continue
        names.append(f"{top} > {sub}")
    return sorted(names)


def _style_header(ws, ncols: int):
    for col in range(1, ncols + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical="center")
    ws.freeze_panes = "A2"


def _autosize(ws, ncols: int, min_width=12, max_width=45):
    for col in range(1, ncols + 1):
        letter = ws.cell(row=1, column=col).column_letter
        width = max(
            (len(str(ws.cell(row=r, column=col).value or "")) for r in range(1, ws.max_row + 1)),
            default=min_width,
        )
        ws.column_dimensions[letter].width = min(max(width + 2, min_width), max_width)


def _mark_example_rows(ws, rows: range, ncols: int):
    for r in rows:
        for c in range(1, ncols + 1):
            ws.cell(row=r, column=c).fill = EXAMPLE_FILL


def build_instructions_sheet(wb: Workbook):
    ws = wb.active
    ws.title = "Instrucciones"
    lines = [
        ("How to use this template", True),
        ("", False),
        ("0. This is the repo's blank template. Before writing anything,", False),
        ("   copy it to private/user/onboarding/budget-template.xlsx — that", False),
        ("   folder is yours and is never pushed to git.", False),
        ("1. Fill in the Cuentas, Transacciones and Transferencias sheets with", False),
        ("   your real history. Leave the header row (row 1) intact.", False),
        ("2. DELETE the example rows (highlighted in yellow) before", False),
        ("   importing — if you leave them, they are imported as real data.", False),
        ("3. Dates: YYYY-MM-DD format (e.g. 2026-03-15).", False),
        ("4. Account ('account' column in Transacciones, 'from_account'/", False),
        ("   'to_account' in Transferencias): must match a 'name' in the", False),
        ("   Cuentas sheet exactly.", False),
        ("5. Category: pick from the dropdown — these are the system's generic", False),
        ("   categories (in English; the app translates them when displaying", False),
        ("   them, so typing them in English here is correct, not an", False),
        ("   error). If you don't see the one you need, ask Claude to create", False),
        ("   it for you: it has to exist in the database before you use it.", False),
        ("6. Amounts are always positive — the sign comes from the", False),
        ("   'type' column (income/expense), not from the number.", False),
        ("7. Don't invent new accounts or categories by typing them where there", False),
        ("   is no dropdown — the importer rejects anything that doesn't match.", False),
        ("", False),
        ("When you're done (on YOUR copy, not the repo template):", True),
        ("    source .venv/bin/activate", False),
        ("    python scripts/import_excel_template.py --dry-run", False),
        ("       (check the output — nothing is written yet)", False),
        ("    python scripts/import_excel_template.py --commit", False),
        ("       (this one actually writes to the database)", False),
    ]
    for i, (text, bold) in enumerate(lines, start=1):
        cell = ws.cell(row=i, column=1, value=text)
        if bold:
            cell.font = Font(bold=True, size=13)
    ws.column_dimensions["A"].width = 78
    return ws


def build_accounts_sheet(wb: Workbook):
    ws = wb.create_sheet("Cuentas")
    headers = ["name", "currency", "account_type"]
    ws.append(headers)
    examples = [
        ["EJEMPLO - Ahorros Banco", "COP", "cash"],
        ["EJEMPLO - Tarjeta Visa", "COP", "credit_card"],
    ]
    for row in examples:
        ws.append(row)
    _style_header(ws, len(headers))
    _mark_example_rows(ws, range(2, 2 + len(examples)), len(headers))

    dv_currency = DataValidation(type="list", formula1=f'"{",".join(CURRENCIES)}"', allow_blank=False)
    dv_currency.error = "Pick a currency from the list."
    dv_type = DataValidation(type="list", formula1=f'"{",".join(ACCOUNT_TYPES)}"', allow_blank=False)
    dv_type.error = "Pick an account type from the list."
    ws.add_data_validation(dv_currency)
    ws.add_data_validation(dv_type)
    dv_currency.add("B2:B1000")
    dv_type.add("C2:C1000")

    _autosize(ws, len(headers))
    return ws


def build_transactions_sheet(wb: Workbook, category_names: list[str]):
    ws = wb.create_sheet("Transacciones")
    headers = ["date", "account", "type", "payment_type", "category", "amount", "payee", "note"]
    ws.append(headers)
    # Pick relatable example categories rather than whatever sorts first
    # alphabetically.
    expense_example = next((c for c in category_names if "Groceries" in c), category_names[0] if category_names else "")
    income_example = next((c for c in category_names if "Salary" in c), category_names[0] if category_names else "")
    examples = [
        ["2026-01-15", "EJEMPLO - Ahorros Banco", "expense", "cash", expense_example, 50000, "Éxito", "Mercado del mes"],
        ["2026-01-01", "EJEMPLO - Ahorros Banco", "income", "cash", income_example, 3000000, "", "Salario"],
    ]
    for row in examples:
        ws.append(row)
    _style_header(ws, len(headers))
    _mark_example_rows(ws, range(2, 2 + len(examples)), len(headers))

    dv_type = DataValidation(type="list", formula1=f'"{",".join(TRANSACTION_TYPES)}"', allow_blank=False)
    dv_payment = DataValidation(type="list", formula1=f'"{",".join(PAYMENT_TYPES)}"', allow_blank=False)
    ws.add_data_validation(dv_type)
    ws.add_data_validation(dv_payment)
    dv_type.add("C2:C5000")
    dv_payment.add("D2:D5000")

    # Category list references the hidden helper sheet — a literal
    # comma-joined formula1 string has a ~255-char cap, nowhere near enough
    # for 100+ categories.
    dv_category = DataValidation(
        type="list", formula1=f"=_listas!$A$1:$A${len(category_names)}", allow_blank=False,
    )
    dv_category.error = "Pick a category from the list (see the _listas sheet)."
    ws.add_data_validation(dv_category)
    dv_category.add("E2:E5000")

    _autosize(ws, len(headers))
    return ws


def build_transfers_sheet(wb: Workbook):
    ws = wb.create_sheet("Transferencias")
    headers = ["date", "from_account", "to_account", "from_amount", "to_amount", "note"]
    ws.append(headers)
    examples = [
        ["2026-01-10", "EJEMPLO - Ahorros Banco", "EJEMPLO - Tarjeta Visa", 200000, 200000, "Pago de tarjeta"],
    ]
    for row in examples:
        ws.append(row)
    _style_header(ws, len(headers))
    _mark_example_rows(ws, range(2, 2 + len(examples)), len(headers))
    _autosize(ws, len(headers))
    return ws


def build_hidden_lists_sheet(wb: Workbook, category_names: list[str]):
    """Data-validation source ranges live here rather than as literal
    formula1 strings, and the sheet is hidden so it doesn't distract from
    the three sheets a person actually fills in."""
    ws = wb.create_sheet("_listas")
    for i, name in enumerate(category_names, start=1):
        ws.cell(row=i, column=1, value=name)
    ws.sheet_state = "hidden"
    return ws


def main():
    category_names = category_display_names()

    wb = Workbook()
    # Fixed timestamps: otherwise every regeneration changes the file's bytes
    # and shows up as a modified binary even when nothing real changed.
    wb.properties.created = wb.properties.modified = datetime(2026, 1, 1)
    build_instructions_sheet(wb)
    build_accounts_sheet(wb)
    build_transactions_sheet(wb, category_names)
    build_transfers_sheet(wb)
    build_hidden_lists_sheet(wb, category_names)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_PATH)
    print(f"Template generated at {OUT_PATH}")
    print(f"  {len(category_names)} generic categories (from TAXONOMY, --skip-optional)")
    print("  If this changed, commit the regenerated file.")


if __name__ == "__main__":
    main()
