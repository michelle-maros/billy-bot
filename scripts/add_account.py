"""Create one account from the command line.

    python scripts/add_account.py --name "Main savings" --currency EUR
    python scripts/add_account.py --name "Visa" --currency USD --type credit_card
    python scripts/add_account.py --name "Sam - Household Expenses COP" --currency COP

Useful before the web app is deployed, and for the partner's virtual account
used by shared expenses. Safe to repeat: an account that already exists with the
same name is left alone (it never changes its currency or type).
"""
import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from db.db import get_connection
from db.queries import add_account

ACCOUNT_TYPES = ("cash", "credit_card", "investment")
SUPPORTED_CURRENCIES = ("COP", "EUR", "USD", "MXN", "PEN")  # what the web forms offer


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True, help="Account name, exactly as you want to see it")
    ap.add_argument("--currency", required=True, help="3-letter code, for example EUR, COP, USD")
    ap.add_argument("--type", default="cash", choices=ACCOUNT_TYPES,
                    help="cash (default), credit_card (balance goes negative as you spend) or investment")
    ap.add_argument("--allow-other-currency", action="store_true",
                    help="accept a currency the web forms do not offer (the app may not display it well)")
    args = ap.parse_args()

    name = args.name.strip()
    currency = args.currency.strip().upper()
    if not name:
        raise SystemExit("The account name cannot be empty.")
    if len(currency) != 3 or not currency.isalpha():
        raise SystemExit(f"Currency must be a 3-letter code like EUR, got {args.currency!r}.")

    if currency not in SUPPORTED_CURRENCIES and not args.allow_other_currency:
        raise SystemExit(
            f"{currency} is not one of the currencies the app supports ({', '.join(SUPPORTED_CURRENCIES)}). "
            "Check for a typo, or add --allow-other-currency if you really need it."
        )

    conn = get_connection()
    existing = conn.execute(
        "SELECT id, currency, account_type FROM accounts WHERE name = %s", (name,)
    ).fetchone()
    if existing:
        print(f"Account '{name}' already exists (id {existing['id']}, {existing['currency']}, "
              f"{existing['account_type']}). Nothing changed.")
        if existing["currency"] != currency or existing["account_type"] != args.type:
            print("Note: it was NOT changed to the currency or type you passed now.")
        return
    account_id = add_account(conn, name, currency, args.type)
    print(f"Created account '{name}' (id {account_id}, {currency}, {args.type}).")


if __name__ == "__main__":
    main()
