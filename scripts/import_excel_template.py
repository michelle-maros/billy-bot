"""Import a filled-in copy of templates/budget-template.xlsx.

Bootstraps a fresh database's Cuentas/Transacciones/Transferencias from a
manually-filled Excel workbook. Setup sequence: apply the schema, seed
categories, **copy** the tracked `templates/budget-template.xlsx` to
`private/user/onboarding/budget-template.xlsx` (gitignored — this is where
your filled-in copy with real data belongs; never fill in and commit the
tracked template itself), fill it in, delete the example rows, then this
script.

Categories here are validated against the **live database**, not the
template's static list (unlike scripts/generate_excel_template.py, which
deliberately reads the static taxonomy — see its docstring) — this script
is writing real rows into a real database, so it has to check against
what actually exists there. The two lists match as long as you ran
`seed_categories.py --skip-optional` first, per the setup sequence above.

Two-phase by design: every row in every sheet is validated *before* anything
is written — a single bad row anywhere aborts the whole run with nothing
written, rather than leaving a half-imported ledger. Always run --dry-run
first; --commit is a separate, explicit step.

    source .venv/bin/activate
    python scripts/import_excel_template.py --dry-run
    python scripts/import_excel_template.py --commit

This is meant to run once against an empty-ish database (a one-off load) — there's no dedup key
for transactions, so re-running --commit against a database that already has
imported data would double every row. --commit refuses to run if the
database already has transactions, unless --force is also passed.
"""
import argparse
import datetime as dt
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from db.db import get_connection
from db.queries import add_account, add_transaction, add_transfer, get_categories

DEFAULT_PATH = REPO_ROOT / "private" / "user" / "onboarding" / "budget-template.xlsx"

CURRENCIES = ["COP", "USD", "EUR", "MXN", "PEN"]
ACCOUNT_TYPES = ["cash", "credit_card", "investment"]
PAYMENT_TYPES = ["cash", "credit_card", "transfer"]
TRANSACTION_TYPES = ["income", "expense"]

EXAMPLE_PREFIX = "EJEMPLO"


class ValidationError(Exception):
    pass


def _is_blank_row(row: pd.Series) -> bool:
    return row.isna().all() or all(str(v).strip() == "" for v in row if pd.notna(v))


def _is_example_row(row: pd.Series, account_cols: list[str]) -> bool:
    return any(str(row.get(c, "")).strip().upper().startswith(EXAMPLE_PREFIX) for c in account_cols)


def _parse_date(value, row_label: str) -> str:
    if pd.isna(value):
        raise ValidationError(f"{row_label}: 'date' is empty")
    if isinstance(value, (dt.datetime, dt.date)):
        return value.strftime("%Y-%m-%dT00:00:00.000Z")
    s = str(value).strip()
    try:
        parsed = dt.datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        raise ValidationError(f"{row_label}: date '{s}' is not in YYYY-MM-DD format")
    return parsed.strftime("%Y-%m-%dT00:00:00.000Z")


def _parse_amount(value, row_label: str, field: str) -> float:
    if pd.isna(value):
        raise ValidationError(f"{row_label}: '{field}' is empty")
    try:
        amount = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{row_label}: '{field}' = {value!r} is not a number")
    if amount <= 0:
        raise ValidationError(f"{row_label}: '{field}' = {amount} must be greater than 0")
    return amount


def load_sheets(path: Path) -> dict[str, pd.DataFrame]:
    try:
        sheets = pd.read_excel(path, sheet_name=["Cuentas", "Transacciones", "Transferencias"], dtype=object)
    except (FileNotFoundError, ValueError) as e:
        raise ValidationError(
            f"Could not read '{path}': {e}. Did you run generate_excel_template.py and "
            f"fill it in with the Cuentas/Transacciones/Transferencias sheets left intact?"
        )
    return sheets


def validate_accounts(df: pd.DataFrame) -> tuple[list[dict], list[str]]:
    rows, errors = [], []
    seen_names = set()
    for i, row in df.iterrows():
        label = f"Cuentas fila {i + 2}"
        if _is_blank_row(row):
            continue
        if _is_example_row(row, ["name"]):
            continue
        name = str(row.get("name", "")).strip()
        currency = str(row.get("currency", "")).strip()
        account_type = str(row.get("account_type", "")).strip()
        if not name:
            errors.append(f"{label}: 'name' is empty")
            continue
        if name in seen_names:
            errors.append(f"{label}: account '{name}' is repeated in the sheet")
            continue
        seen_names.add(name)
        row_errors = []
        if currency not in CURRENCIES:
            row_errors.append(f"{label}: currency '{currency}' is invalid (must be one of {CURRENCIES})")
        if account_type not in ACCOUNT_TYPES:
            row_errors.append(f"{label}: account_type '{account_type}' is invalid (must be one of {ACCOUNT_TYPES})")
        if row_errors:
            errors.extend(row_errors)
            continue
        rows.append({"name": name, "currency": currency, "account_type": account_type})
    return rows, errors


def validate_transactions(df: pd.DataFrame, known_accounts: set[str], category_ids: dict[str, int]) -> tuple[list[dict], list[str]]:
    rows, errors = [], []
    for i, row in df.iterrows():
        label = f"Transacciones fila {i + 2}"
        if _is_blank_row(row):
            continue
        if _is_example_row(row, ["account"]):
            continue
        row_errors = []
        try:
            date = _parse_date(row.get("date"), label)
        except ValidationError as e:
            row_errors.append(str(e))
            date = None
        account = str(row.get("account", "")).strip()
        if account not in known_accounts:
            row_errors.append(f"{label}: account '{account}' is not in the Cuentas sheet or the database")
        type_ = str(row.get("type", "")).strip()
        if type_ not in TRANSACTION_TYPES:
            row_errors.append(f"{label}: type '{type_}' is invalid (must be one of {TRANSACTION_TYPES})")
        payment_type = str(row.get("payment_type", "")).strip()
        if payment_type not in PAYMENT_TYPES:
            row_errors.append(f"{label}: payment_type '{payment_type}' is invalid (must be one of {PAYMENT_TYPES})")
        category = str(row.get("category", "")).strip()
        if category not in category_ids:
            row_errors.append(f"{label}: category '{category}' does not match any existing category")
        try:
            amount = _parse_amount(row.get("amount"), label, "amount")
        except ValidationError as e:
            row_errors.append(str(e))
            amount = None
        payee = row.get("payee")
        payee = str(payee).strip() if pd.notna(payee) and str(payee).strip() else None
        note = row.get("note")
        note = str(note).strip() if pd.notna(note) and str(note).strip() else None

        if row_errors:
            errors.extend(row_errors)
            continue
        rows.append({
            "account": account, "category_id": category_ids[category], "type": type_,
            "payment_type": payment_type, "amount": amount, "date": date,
            "payee": payee, "note": note,
        })
    return rows, errors


def validate_transfers(df: pd.DataFrame, known_accounts: set[str]) -> tuple[list[dict], list[str]]:
    rows, errors = [], []
    for i, row in df.iterrows():
        label = f"Transferencias fila {i + 2}"
        if _is_blank_row(row):
            continue
        if _is_example_row(row, ["from_account", "to_account"]):
            continue
        row_errors = []
        try:
            date = _parse_date(row.get("date"), label)
        except ValidationError as e:
            row_errors.append(str(e))
            date = None
        from_account = str(row.get("from_account", "")).strip()
        to_account = str(row.get("to_account", "")).strip()
        if from_account not in known_accounts:
            row_errors.append(f"{label}: source account '{from_account}' is not in the Cuentas sheet or the database")
        if to_account not in known_accounts:
            row_errors.append(f"{label}: destination account '{to_account}' is not in the Cuentas sheet or the database")
        if from_account == to_account and from_account:
            row_errors.append(f"{label}: source and destination accounts are the same ('{from_account}')")
        try:
            from_amount = _parse_amount(row.get("from_amount"), label, "from_amount")
        except ValidationError as e:
            row_errors.append(str(e))
            from_amount = None
        try:
            to_amount = _parse_amount(row.get("to_amount"), label, "to_amount")
        except ValidationError as e:
            row_errors.append(str(e))
            to_amount = None
        note = row.get("note")
        note = str(note).strip() if pd.notna(note) and str(note).strip() else None

        if row_errors:
            errors.extend(row_errors)
            continue
        rows.append({
            "from_account": from_account, "to_account": to_account,
            "from_amount": from_amount, "to_amount": to_amount, "date": date, "note": note,
        })
    return rows, errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default=str(DEFAULT_PATH), help="path to the filled-in .xlsx")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="validate without writing anything")
    mode.add_argument("--commit", action="store_true", help="validate and write to the database")
    parser.add_argument("--force", action="store_true", help="allow --commit even if transactions already exist")
    args = parser.parse_args()

    path = Path(args.file)
    conn = get_connection()
    try:
        try:
            sheets = load_sheets(path)
        except ValidationError as e:
            print(f"ERROR: {e}")
            sys.exit(1)

        categories = get_categories(conn)
        category_ids = dict(zip(categories["display_name"], categories["id"]))

        existing_accounts = {
            r["name"] for r in conn.execute("SELECT name FROM accounts").fetchall()
        }

        account_rows, account_errors = validate_accounts(sheets["Cuentas"])
        known_accounts = existing_accounts | {r["name"] for r in account_rows}

        tx_rows, tx_errors = validate_transactions(sheets["Transacciones"], known_accounts, category_ids)
        transfer_rows, transfer_errors = validate_transfers(sheets["Transferencias"], known_accounts)

        all_errors = account_errors + tx_errors + transfer_errors
        if all_errors:
            print(f"{len(all_errors)} error(s) — nothing was written:\n")
            for e in all_errors:
                print(f"  - {e}")
            sys.exit(1)

        print("Validation OK:")
        new_accounts = [r for r in account_rows if r["name"] not in existing_accounts]
        print(f"  Accounts:       {len(new_accounts)} new ({len(account_rows) - len(new_accounts)} already existed)")
        print(f"  Transactions:   {len(tx_rows)}")
        print(f"  Transfers:      {len(transfer_rows)}")

        if args.dry_run:
            print("\n--dry-run: nothing was written. Run with --commit to actually import.")
            return

        existing_tx_count = conn.execute("SELECT COUNT(*) c FROM transactions").fetchone()["c"]
        if existing_tx_count > 0 and not args.force:
            print(
                f"\nERROR: the database already has {existing_tx_count} transactions. "
                f"Importing again would duplicate everything — pass --force if you really want to continue."
            )
            sys.exit(1)

        account_ids = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM accounts").fetchall()}
        for row in account_rows:
            new_id = add_account(conn, row["name"], row["currency"], row["account_type"])
            account_ids[row["name"]] = new_id

        for row in tx_rows:
            add_transaction(
                conn, account_ids[row["account"]], row["category_id"], row["type"], row["payment_type"],
                row["amount"], row["date"], note=row["note"], payee=row["payee"], source="import",
            )

        for row in transfer_rows:
            add_transfer(
                conn, account_ids[row["from_account"]], account_ids[row["to_account"]],
                row["from_amount"], row["to_amount"], row["date"], note=row["note"], source="import",
            )

        print(
            f"\nImported: {len(new_accounts)} new accounts ({len(account_rows)} in the sheet), {len(tx_rows)} transactions, "
            f"{len(transfer_rows)} transfers."
        )
    finally:
        conn.close()


if __name__ == "__main__":
    main()
