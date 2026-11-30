"""Export the whole budget database to a readable multi-sheet Excel file.

A human-readable snapshot of everything in the live Supabase database: the
ledger (accounts, transactions, transfers, categories, budgets, loans), the
investment policies with their payments and value readings, and the household
config and settlement history — plus a per-currency net-worth summary. Output
lands in `private/user/backups/budget-export-YYYY-MM-DD.xlsx` (gitignored).

    source .venv/bin/activate
    python scripts/export_excel.py

The bot's in-flight state (pending drafts, staged email candidates) is not
exported: it is temporary by design.
"""
import datetime as dt
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from db.db import get_connection, init_db, query_df
from db.queries import (
    get_account_balances,
    net_worth_excluded_accounts,
    get_budgets,
    get_loans,
    get_transactions,
    get_transfers,
)

BACKUP_DIR = REPO_ROOT / "private" / "user" / "backups"


def _net_worth_by_currency(conn, balances: pd.DataFrame) -> pd.DataFrame:
    """Sum balances per currency, excluding pure ledger-device accounts —
    mirrors the Resumen page. Never sums across currencies."""
    real = balances[~balances["name"].isin(net_worth_excluded_accounts(conn))]
    out = real.groupby("currency")["balance"].sum().reset_index()
    out.columns = ["currency", "net_worth"]
    return out.sort_values("currency")


def _legible_categories(conn) -> pd.DataFrame:
    """Categories as a readable two-level tree: a `Category` column (the
    top-level parent) and a `Subcategory` column (blank for top-level rows),
    instead of a raw numeric parent_id. `spending_type` (must/need/want) only
    applies to spending subcategories."""
    return query_df(
        conn,
        """
        SELECT
            COALESCE(p.name, c.name)                       AS "Category",
            CASE WHEN p.name IS NULL THEN '' ELSE c.name END AS "Subcategory",
            c.spending_type                                AS "Spending type",
            c.id                                           AS "id"
        FROM categories c
        LEFT JOIN categories p ON p.id = c.parent_id
        ORDER BY COALESCE(p.name, c.name), (c.parent_id IS NOT NULL), c.name
        """,
    )


def main() -> None:
    conn = get_connection()
    init_db(conn)

    balances = get_account_balances(conn, include_archived=True)
    sheets = {
        "Net worth": _net_worth_by_currency(conn, balances),
        "Accounts": balances,
        "Transactions": get_transactions(conn),
        "Categories": _legible_categories(conn),
        "Budgets": get_budgets(conn),
        "Loans": get_loans(conn, include_archived=True),
        "Transfers": get_transfers(conn),
        "Policies": query_df(conn, "SELECT * FROM investment_policies ORDER BY id"),
        "Policy payments": query_df(conn, "SELECT * FROM investment_policy_payments ORDER BY policy_id, payment_date, id"),
        "Policy values": query_df(conn, "SELECT * FROM investment_policy_values ORDER BY policy_id, kind, as_of_date"),
        "Household settings": query_df(conn, "SELECT * FROM household_settings ORDER BY key"),
        "Household ledgers": query_df(conn, "SELECT * FROM household_ledger_accounts ORDER BY currency"),
        "Settlements": query_df(conn, "SELECT * FROM household_settlements ORDER BY currency, resume_from, id"),
    }

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    out_path = BACKUP_DIR / f"budget-export-{today}.xlsx"

    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        for name, df in sheets.items():
            df.to_excel(writer, sheet_name=name, index=False)
            ws = writer.sheets[name]
            ws.freeze_panes = "A2"  # keep header visible while scrolling
            for col_cells in ws.columns:
                width = max((len(str(c.value)) for c in col_cells if c.value is not None), default=10)
                ws.column_dimensions[col_cells[0].column_letter].width = min(max(width + 2, 10), 60)

    conn.close()

    print(f"Exported to {out_path}")
    for name, df in sheets.items():
        print(f"  {name:18s} {len(df):>5} rows")


if __name__ == "__main__":
    main()
