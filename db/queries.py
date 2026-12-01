"""Shared read/write helpers used by the API (api/main.py), the bot and the
skills/scripts."""
import logging
import os
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from db.db import query_df

log = logging.getLogger(__name__)

# The owner's home timezone (default UTC). Railway's clock is UTC, so "today" and
# "this month" computed from the server clock were an hour or two off — a
# budget month rolled over at 01:00 local time and a message sent just after
# midnight was dated the previous day. Set HOME_TIMEZONE to your own zone.
HOME_TIMEZONE = ZoneInfo(os.environ.get("HOME_TIMEZONE") or "UTC")


def home_now() -> datetime:
    return datetime.now(HOME_TIMEZONE)


def home_today_iso() -> str:
    return home_now().date().isoformat()


def home_month() -> str:
    return home_now().strftime("%Y-%m")


def home_now_stamp() -> str:
    """Current home wall-clock time in the ledger's stored-date format. Same
    convention the web form already uses (local time with a literal Z), so the
    date prefix is always the owner's calendar day."""
    return home_now().strftime("%Y-%m-%dT%H:%M:%S.000Z")


ZERO_DECIMAL_CURRENCIES = {"COP"}


def fmt_amount(amount, currency) -> str:
    if currency in ZERO_DECIMAL_CURRENCIES:
        return f"{amount:,.0f} {currency}"
    return f"{amount:,.2f} {currency}"


ACCOUNT_TYPE_LABELS = {
    "cash": "💵 Efectivo y ahorros",
    "credit_card": "💳 Tarjetas de crédito",
    "investment": "📈 Inversión",
}
ACCOUNT_TYPES = list(ACCOUNT_TYPE_LABELS.keys())


def get_accounts(conn, include_archived=False) -> pd.DataFrame:
    sql = ("SELECT id, name, currency, account_type, is_archived, gmf_group, is_event_account, "
           "notification_aliases, aliases, name_en FROM accounts")
    if not include_archived:
        sql += " WHERE is_archived = 0"
    sql += " ORDER BY name"
    return query_df(conn, sql)


def get_account_balances(conn, include_archived=False, exclude_net_worth=False) -> pd.DataFrame:
    sql = "SELECT account_id, name, currency, account_type, balance, is_archived FROM account_balances WHERE 1=1"
    params = []
    if not include_archived:
        sql += " AND is_archived = 0"
    excluded = net_worth_excluded_accounts(conn) if exclude_net_worth else set()
    if excluded:
        placeholders = ",".join("%s" for _ in excluded)
        sql += f" AND name NOT IN ({placeholders})"
        params.extend(sorted(excluded))
    sql += " ORDER BY currency, name"
    return query_df(conn, sql, tuple(params))


def get_categories(conn) -> pd.DataFrame:
    """Every category, flat. `display_name` prefixes subcategories with their
    parent (e.g. "Transportation > Tolls") for UI dropdowns; `name` stays the
    bare category name so existing exact-match lookups keep working."""
    return query_df(
        conn,
        """
        SELECT c.id, c.name, c.parent_id, c.spending_type,
               c.exclude_from_personal_spend, c.name_es, c.agent_hint,
               CASE WHEN p.name IS NULL THEN c.name ELSE p.name || ' > ' || c.name END AS display_name
        FROM categories c
        LEFT JOIN categories p ON p.id = c.parent_id
        ORDER BY COALESCE(p.name, c.name), c.parent_id IS NULL DESC, c.name
        """,
    )


def get_transactions(conn, account_id=None, category_id=None, date_from=None, date_to=None, limit=None,
                     labels=None, needs_review=None, offset=None) -> pd.DataFrame:
    """account_id accepts a single id or a list/tuple of ids (matches any).
    labels: a list of label values (matches any). needs_review: True/False.
    Filtering here instead of in the browser keeps pages from downloading the
    whole ledger just to show a few rows."""
    sql = """
        SELECT tr.id, tr.date, a.name AS account, a.currency,
               COALESCE(p.name, c.name) AS category_group, c.name AS category,
               tr.type, tr.payment_type, tr.amount, tr.note, tr.payee, tr.labels,
               tr.source, tr.needs_review
        FROM transactions tr
        JOIN accounts a ON a.id = tr.account_id
        JOIN categories c ON c.id = tr.category_id
        LEFT JOIN categories p ON p.id = c.parent_id
        WHERE 1=1
    """
    params = []
    if account_id is not None:
        if isinstance(account_id, (list, tuple, set)):
            account_ids = list(account_id)
            if account_ids:
                placeholders = ",".join("%s" for _ in account_ids)
                sql += f" AND tr.account_id IN ({placeholders})"
                params.extend(account_ids)
        else:
            sql += " AND tr.account_id = %s"
            params.append(account_id)
    if category_id:
        sql += " AND tr.category_id = %s"
        params.append(category_id)
    if date_from:
        sql += " AND tr.date >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND tr.date <= %s"
        params.append(date_to)
    if labels:
        sql += f" AND tr.labels IN ({','.join('%s' for _ in labels)})"
        params.extend(labels)
    if needs_review is not None:
        sql += " AND tr.needs_review = %s"
        params.append(1 if needs_review else 0)
    sql += " ORDER BY tr.date DESC, tr.id DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    if offset:
        sql += f" OFFSET {int(offset)}"
    return query_df(conn, sql, tuple(params))


def get_transfers(conn, limit=None, account_ids=None, date_from=None, date_to=None, offset=None) -> pd.DataFrame:
    """account_ids matches a transfer on EITHER side (from or to)."""
    sql = """
        SELECT tr.id, tr.date, fa.name AS from_account, ta.name AS to_account,
               tr.from_amount, fa.currency AS from_currency,
               tr.to_amount, ta.currency AS to_currency, tr.note, tr.source
        FROM transfers tr
        JOIN accounts fa ON fa.id = tr.from_account_id
        JOIN accounts ta ON ta.id = tr.to_account_id
        WHERE 1=1
    """
    params = []
    if account_ids:
        ph = ",".join("%s" for _ in account_ids)
        sql += f" AND (tr.from_account_id IN ({ph}) OR tr.to_account_id IN ({ph}))"
        params.extend(list(account_ids) * 2)
    if date_from:
        sql += " AND tr.date >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND tr.date <= %s"
        params.append(date_to)
    sql += " ORDER BY tr.date DESC, tr.id DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    if offset:
        sql += f" OFFSET {int(offset)}"
    return query_df(conn, sql, tuple(params))


LABEL_SHARED_COUPLE = "shared-couple"

# A couple expense that's already been settled directly between the owner and
# the partner (e.g. the partner sent their exact half right away) instead
# of running through the accumulating household balance. Recorded amount is
# already the payer's real share — NOT halved again by
# real_personal_spend()/spend_vs_budget_current_month(), and NOT counted by
# household_balance()/shared_household_spend_by_category() (it's not owed to
# anyone, there's nothing to track). It only exists so couple-related
# spending can still be identified for analysis later — see
# couple_spend_by_category(). Contrast with LABEL_SHARED_COUPLE: that one
# means "one of us fronted the full cost, split it 50/50 in the running
# balance" — this one means "already square, just tag it as ours."
LABEL_SHARED_COUPLE_SETTLED = "shared-couple-settled"

# --- Household (shared / couple expenses) configuration ---------------------
# Lives in the database — not in code and not in a gitignored file — because the
# bot (Railway), the frontend's API (Railway) and local scripts all need the same
# answers and only the DB is shared by all three. Seeded from
# private/user/household.yaml by scripts/seed_household.py (see
# private/user/household.example.yaml). Tables: household_ledger_accounts,
# household_settings, household_settlements — see db/schema_postgres.sql.
#
# A partner "ledger account" is a virtual account for the partner's out-of-pocket
# household spend: not a real bank account, only ever has expense rows, exists
# purely so the household balance can be computed (see .claude/memory/012).
# One per currency, since an account has a single currency.

def household_ledger_accounts(conn) -> dict:
    """{currency: account name} for the configured partner ledger accounts.
    Empty when household tracking isn't set up (a fresh clone)."""
    rows = conn.execute("SELECT currency, account_name FROM household_ledger_accounts").fetchall()
    return {r["currency"].upper(): r["account_name"] for r in rows}


def partner_ledger_account_names(conn) -> set:
    return set(household_ledger_accounts(conn).values())


def partner_ledger_account_for_currency(conn, currency: str):
    """Which partner ledger account holds shared-couple expenses in this
    currency. Falls back to the default currency's account (COP if configured,
    else the first one) for a currency without its own, matching the old
    behavior. None when no ledger accounts are configured."""
    accounts = household_ledger_accounts(conn)
    if not accounts:
        return None
    cur = (currency or "").upper()
    if cur in accounts:
        return accounts[cur]
    return accounts.get("COP") or accounts[sorted(accounts)[0]]


def net_worth_excluded_accounts(conn) -> set:
    """Accounts whose balance is a pure ledger device, never a real asset —
    excluded from net-worth totals (Resumen)."""
    return partner_ledger_account_names(conn)


def household_setting(conn, key: str, default=None):
    row = conn.execute("SELECT value FROM household_settings WHERE key = %s", (key,)).fetchone()
    return row["value"] if row else default


def household_member_names(conn) -> tuple:
    """(owner, partner) display names — used in reports. Generic fallbacks so a
    fresh clone doesn't print someone else's name."""
    return household_setting(conn, "owner_name", "Yo"), household_setting(conn, "partner_name", "Pareja")


def household_tracking_start(conn, currency: str) -> str:
    """First day (YYYY-MM-DD) still owed in this currency: the latest
    `resume_from` among its recorded settlements, or '' (no clamp — track from
    the beginning) when it was never settled. Currencies settle independently
    and never mix. Replaces the old HOUSEHOLD_BALANCE_TRACKING_START_BY_CURRENCY
    constant, which had to be hand-edited in code after every settlement."""
    row = conn.execute(
        "SELECT MAX(resume_from) AS d FROM household_settlements WHERE currency = %s",
        ((currency or "").upper(),),
    ).fetchone()
    return (row["d"] if row and row["d"] else "")


def record_household_settlement(conn, currency, resume_from, amount=None, paid_by=None, paid_to=None,
                                rate_note=None, report_path=None, note=None) -> int:
    """Append a settlement. Expenses dated before `resume_from` (YYYY-MM-DD,
    normally the day after the payment) stop counting toward the running
    balance in this currency. Append-only: history stays queryable."""
    cur = conn.execute(
        """INSERT INTO household_settlements
               (currency, resume_from, amount, paid_by, paid_to, rate_note, report_path, note)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        ((currency or "").upper(), resume_from, amount, paid_by, paid_to, rate_note, report_path, note),
    )
    return cur.fetchone()["id"]


# GMF (4x1000 tax) monthly-exempt threshold: 350 UVT. Colombian law (reform
# effective Dec 2024) makes this per-person and cumulative per calendar month
# across all of a person's accounts — no more a single "marked" exempt account. UVT is set
# by DIAN every year: add the new year's value here each January (350 x UVT).
# A missing year falls back to the latest known value and logs a warning, so the
# bot keeps working but the gap shows up in Railway's logs.
GMF_EXEMPT_MONTHLY_COP_BY_YEAR = {
    2026: 18_331_000,  # UVT 2026 = 52,374
}
GMF_EXEMPT_MONTHLY_COP = GMF_EXEMPT_MONTHLY_COP_BY_YEAR[max(GMF_EXEMPT_MONTHLY_COP_BY_YEAR)]


def gmf_exempt_monthly_cop(date: str) -> int:
    year = int(date[:4])
    if year in GMF_EXEMPT_MONTHLY_COP_BY_YEAR:
        return GMF_EXEMPT_MONTHLY_COP_BY_YEAR[year]
    latest = max(GMF_EXEMPT_MONTHLY_COP_BY_YEAR)
    log.warning("No GMF exempt cap for %s — using %s's. Add it to GMF_EXEMPT_MONTHLY_COP_BY_YEAR.", year, latest)
    return GMF_EXEMPT_MONTHLY_COP_BY_YEAR[latest]

# Per-account and per-category rules (4x1000 bank group, event accounts,
# notification aliases, personal-spend exclusions, bot hints) live in columns on
# `accounts` and `categories`, not in code, so the repo carries no owner's account
# names. Each owner sets them with scripts/seed_rules.py from the gitignored
# private/user/rules.yaml. See db/schema_postgres.sql for what each column means.


def accounts_referenced_by_name(conn) -> set:
    """Accounts that other config finds by their exact name: the partner's
    household ledger accounts (household_ledger_accounts stores names). The
    per-account rules are columns on the row itself, so renaming those is safe."""
    return partner_ledger_account_names(conn)


def _aliases(value) -> list:
    """notification_aliases comes back as a list (text[]), None, or NaN from pandas."""
    return [a for a in value if a] if isinstance(value, (list, tuple)) else []


def build_domain_context(accounts_df, categories_df=None) -> str:
    """accounts_df: name/currency/account_type (from get_accounts).
    categories_df: optional, from get_categories — only used to gate rules that
    name a specific category, so the prompt never points the agent at one that
    doesn't exist yet. Returns the
    "Special domain rules" block (with its own leading blank lines),
    or "" if no account or category has a rule set. The rules come from the
    accounts/categories columns (gmf_group, is_event_account,
    notification_aliases, aliases, agent_hint), so nothing owner-specific is in code.

    The rules are written in English but they are part of the Spanish-speaking
    bot's system prompt: quoted user phrases and the bot's replies stay in
    Spanish on purpose."""
    domain_rules = []
    cols = set(accounts_df.columns)

    def _rows(flag_col):
        if flag_col not in cols:
            return []
        return [r for _, r in accounts_df.iterrows() if r[flag_col] is not None and r[flag_col] == r[flag_col] and r[flag_col]]

    gmf_accounts = sorted(r["name"] for r in _rows("gmf_group") if r["currency"] == "COP")
    if gmf_accounts:
        gmf_accounts_desc = ", ".join(gmf_accounts)
        domain_rules.append(
            f'- "4x1000" (Colombia\'s financial-transactions tax, GMF): the system '
            f"computes and records that charge AUTOMATICALLY right after saving any "
            f"transfer (kind=transfer, i.e. BETWEEN TWO OF THE USER'S OWN ACCOUNTS from the list) leaving "
            f"one of these accounts ({gmf_accounts_desc}) toward a non-exempt destination, if that month has already exceeded the "
            f"monthly exempt cap. Therefore: if a message reports a kind=transfer transfer AND in the "
            f"SAME sentence/message mentions its 4x1000, do NOT create a separate kind=transaction for that 4x1000 "
            f"— the system already adds it on its own, and creating it here would duplicate it. By contrast, a payment/sending of "
            f"money to a third party (a person or merchant that is not an account in the list) is kind="
            f"transaction (expense), NEVER kind=transfer — and THAT case is not yet covered automatically "
            f"by the system, so if the message mentions its 4x1000 you must record it separately as kind="
            f'transaction, type=expense, category="Bank & card fees". Same manual treatment for the '
            f"retroactive case (reviewing a bank statement/notification from days ago). For any "
            f"other account, the 4x1000 is never auto-inferred nor auto-computed — follow "
            f"the normal clarify rules if the message doesn't mention the account."
        )

    event_accounts = sorted(r["name"] for r in _rows("is_event_account"))
    if event_accounts:
        event_accounts_desc = ", ".join(event_accounts)
        one = len(event_accounts) == 1
        domain_rules.append(
            f"- {event_accounts_desc} {'is an' if one else 'are'} event "
            f"account{'' if one else 's'}: {'it pools' if one else 'they pool'} attendees' fees and "
            f"{'pays' if one else 'pay'} the shared costs of an event the user organizes. Recognize "
            f"{'it' if one else 'them'} by informal mentions (a short form of the name, \"el evento\") and use the "
            f"exact name from the account list. A contribution from the user to the event is a "
            f"TRANSFER from their personal account to the event account, not a direct expense — "
            f"unless the message explicitly describes an expense paid FROM the event account "
            f"(venue, transport, group meal), which is a normal kind=transaction on that account."
        )

    if "notification_aliases" in cols:
        for _, r in accounts_df.iterrows():
            aliases = _aliases(r["notification_aliases"])
            if not aliases:
                continue
            aliases_desc = " / ".join(f'"{a}"' for a in aliases)
            domain_rules.append(
                f'- {aliases_desc} is the name the bank notification uses for the account '
                f'"{r["name"]}" — it is ALWAYS that account, never use kind=clarify for not recognizing it, '
                f"even if the message doesn't name it by its exact name from the list."
            )

    if "aliases" in cols:
        for _, r in accounts_df.iterrows():
            aliases = _aliases(r["aliases"])
            if aliases:
                said = " / ".join(f'"{a}"' for a in aliases)
                domain_rules.append(
                    f'- When the user says {said}, they mean the account "{r["name"]}" — use it '
                    f"without asking, unless the message clearly names a different account."
                )

    if categories_df is not None and "agent_hint" in categories_df.columns:
        for _, c in categories_df.iterrows():
            hint = c["agent_hint"]
            if isinstance(hint, str) and hint.strip():
                domain_rules.append(f'- Category "{c["name"]}": {hint.strip()}')

    return ("\n\nSpecial domain rules:\n" + "\n".join(domain_rules)) if domain_rules else ""
TRANSACTION_TYPES = ("expense", "income")
PAYMENT_TYPES = ("cash", "credit_card", "transfer")


def _check_choice(field, value, allowed):
    """A readable error instead of the database's CHECK violation dump."""
    if value not in allowed:
        raise ValueError(f"{field} must be one of: {', '.join(allowed)} (got {value!r})")


def add_transaction(conn, account_id, category_id, type_, payment_type, amount, date, note=None, payee=None, labels=None, source="manual"):
    """Returns the new row's id. Existing call sites all ignore the return
    value, so adding it here is additive, not a contract change for them."""
    _check_choice("type", type_, TRANSACTION_TYPES)
    _check_choice("payment_type", payment_type, PAYMENT_TYPES)
    cur = conn.execute(
        """INSERT INTO transactions
           (account_id, category_id, type, payment_type, amount, date, note, payee, labels, source, needs_review)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0)
           RETURNING id""",
        (account_id, category_id, type_, payment_type, amount, date, note, payee, labels, source),
    )
    conn.commit()
    return cur.fetchone()["id"]


def get_transaction(conn, transaction_id):
    """A single transaction row, or None — the read half of edit/delete, which
    didn't exist in any layer before this."""
    row = conn.execute("SELECT * FROM transactions WHERE id = %s", (transaction_id,)).fetchone()
    return dict(row) if row else None


_TRANSACTION_UPDATABLE_FIELDS = {
    "account_id", "category_id", "type", "payment_type", "amount",
    "date", "note", "payee", "labels", "needs_review",
}


def update_transaction(conn, transaction_id, **fields):
    """Partial update — only the fields passed are touched. Unknown field names
    raise rather than silently doing nothing. `source` isn't updatable — it
    records provenance (manual/import/email/telegram), not current state."""
    unknown = set(fields) - _TRANSACTION_UPDATABLE_FIELDS
    if unknown:
        raise ValueError(f"Campos desconocidos en update_transaction: {sorted(unknown)}")
    if not fields:
        return
    if "type" in fields:
        _check_choice("type", fields["type"], TRANSACTION_TYPES)
    if "payment_type" in fields:
        _check_choice("payment_type", fields["payment_type"], PAYMENT_TYPES)
    assignments = ", ".join(f"{name} = %s" for name in fields)
    conn.execute(
        f"UPDATE transactions SET {assignments} WHERE id = %s",
        (*fields.values(), transaction_id),
    )
    conn.commit()


def delete_transaction(conn, transaction_id):
    conn.execute("DELETE FROM transactions WHERE id = %s", (transaction_id,))
    conn.commit()


def add_transfer(conn, from_account_id, to_account_id, from_amount, to_amount, date, note=None, source="manual"):
    cur = conn.execute(
        """INSERT INTO transfers (from_account_id, to_account_id, from_amount, to_amount, date, note, source)
           VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (from_account_id, to_account_id, from_amount, to_amount, date, note, source),
    )
    transfer_id = cur.fetchone()["id"]
    conn.commit()
    return transfer_id


def get_transfer(conn, transfer_id):
    """A single transfer row (raw account ids, not resolved names — that's
    what get_transfers is for), or None."""
    row = conn.execute("SELECT * FROM transfers WHERE id = %s", (transfer_id,)).fetchone()
    return dict(row) if row else None


_TRANSFER_UPDATABLE_FIELDS = {
    "from_account_id", "to_account_id", "from_amount", "to_amount", "date", "note",
}


def update_transfer(conn, transfer_id, **fields):
    """Partial update — only the fields passed are touched. Unknown field names
    raise rather than silently doing nothing. `source` isn't updatable, same
    reasoning as update_transaction. Note: any GMF tax transaction the
    original transfer triggered (maybe_add_gmf_tax) is a separate ledger row,
    not a DB-linked child — editing a transfer here does not adjust it."""
    unknown = set(fields) - _TRANSFER_UPDATABLE_FIELDS
    if unknown:
        raise ValueError(f"Campos desconocidos en update_transfer: {sorted(unknown)}")
    if not fields:
        return
    assignments = ", ".join(f"{name} = %s" for name in fields)
    conn.execute(
        f"UPDATE transfers SET {assignments} WHERE id = %s",
        (*fields.values(), transfer_id),
    )
    conn.commit()


def delete_transfer(conn, transfer_id):
    """Same caveat as update_transfer: doesn't touch any GMF tax transaction
    the original transfer triggered."""
    conn.execute("DELETE FROM transfers WHERE id = %s", (transfer_id,))
    conn.commit()


def gmf_month_to_date_taxable_total(conn, up_to_date: str) -> float:
    """Sum of COP moved out of GMF-tracked accounts (accounts.gmf_group set)
    during the calendar month of up_to_date (an ISO date/datetime string) — how
    much of the monthly GMF exemption is already used up. Counts transfers out to
    a destination outside the source's group, AND every expense transaction on a
    GMF-tracked account: everything that leaves the account counts toward the
    cap, not just transfers. Transfers between accounts of the same group
    (same bank, same owner) are exempt and don't count."""
    month = up_to_date[:7]
    transfers_total = conn.execute(
        """SELECT COALESCE(SUM(tr.from_amount), 0) AS total
           FROM transfers tr
           JOIN accounts fa ON fa.id = tr.from_account_id
           JOIN accounts ta ON ta.id = tr.to_account_id
           WHERE fa.gmf_group IS NOT NULL
             AND ta.gmf_group IS DISTINCT FROM fa.gmf_group
             AND fa.currency = 'COP'
             AND tr.date LIKE %s""",
        (f"{month}%",),
    ).fetchone()["total"]

    transactions_total = conn.execute(
        """SELECT COALESCE(SUM(t.amount), 0) AS total
           FROM transactions t
           JOIN accounts a ON a.id = t.account_id
           WHERE a.gmf_group IS NOT NULL
             AND a.currency = 'COP'
             AND t.type = 'expense'
             AND t.date LIKE %s""",
        (f"{month}%",),
    ).fetchone()["total"]

    return float(transfers_total) + float(transactions_total)


def add_category(conn, name, parent_id=None, spending_type=None):
    return conn.execute(
        """INSERT INTO categories (name, parent_id, spending_type) VALUES (%s, %s, %s)
           ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name
           RETURNING id""",
        (name, parent_id, spending_type),
    ).fetchone()["id"]


def maybe_add_gmf_tax(conn, account_row, destination_name, amount: float, date: str, source_desc: str) -> bool:
    """Auto-adds a 4x1000 (GMF) expense on account_row if this outflow from a
    GMF-tracked account (accounts.gmf_group set) to destination_name pushes the
    month-to-date taxable total over the exempt cap. Called AFTER the triggering
    transfer is committed, so the cumulative total already includes it. Returns
    True if a tax line was added."""
    row = conn.execute(
        "SELECT gmf_group, currency FROM accounts WHERE id = %s", (int(account_row["id"]),)
    ).fetchone()
    if not row or not row["gmf_group"] or row["currency"] != "COP":
        return False
    dest = conn.execute("SELECT gmf_group FROM accounts WHERE name = %s", (destination_name,)).fetchone()
    if dest and dest["gmf_group"] == row["gmf_group"]:
        return False

    cap = gmf_exempt_monthly_cop(date)
    month_to_date = gmf_month_to_date_taxable_total(conn, date)
    if month_to_date <= cap:
        return False

    # Only the part above the monthly cap is taxed: the transfer that crosses
    # the cap pays 4x1000 on the excess, every later one on its full amount.
    # (It used to tax the whole crossing transfer.)
    taxable = min(amount, month_to_date - cap)
    tax_amount = round(taxable * 0.004)
    if tax_amount <= 0:
        return False
    category_id = add_category(conn, "Bank & card fees")
    add_transaction(
        conn, int(account_row["id"]), category_id, "expense", "cash",
        float(tax_amount), date,
        note=f"4x1000 automático — {source_desc} (superó el tope mensual exento de {cap:,.0f} COP)",
        payee=None, labels=None, source="telegram",
    )
    return True


def add_account(conn, name, currency, account_type="cash"):
    return conn.execute(
        """INSERT INTO accounts (name, currency, account_type) VALUES (%s, %s, %s)
           ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name
           RETURNING id""",
        (name, currency, account_type),
    ).fetchone()["id"]


def get_account(conn, account_id):
    """A single account row, or None."""
    row = conn.execute(
        "SELECT id, name, currency, account_type, is_archived, gmf_group, is_event_account, "
        "notification_aliases, aliases, name_en FROM accounts WHERE id = %s",
        (account_id,),
    ).fetchone()
    return dict(row) if row else None


_ACCOUNT_UPDATABLE_FIELDS = {"name", "currency", "account_type", "is_archived"}


def update_account(conn, account_id, **fields):
    """Partial update — only the fields passed are touched. Unknown field
    names raise rather than silently doing nothing."""
    unknown = set(fields) - _ACCOUNT_UPDATABLE_FIELDS
    if unknown:
        raise ValueError(f"Campos desconocidos en update_account: {sorted(unknown)}")
    if not fields:
        return
    assignments = ", ".join(f"{name} = %s" for name in fields)
    conn.execute(
        f"UPDATE accounts SET {assignments} WHERE id = %s",
        (*fields.values(), account_id),
    )
    conn.commit()


def get_budgets(conn) -> pd.DataFrame:
    """Every budget row, including its `effective_month`. A category+currency
    can have several rows (one per month it changed) — the newest effective
    row is the one in force for any later month (see `get_effective_budgets`)."""
    return query_df(
        conn,
        """SELECT b.id, c.name AS category, b.category_id, b.currency,
                  b.monthly_amount, b.effective_month
           FROM budgets b JOIN categories c ON c.id = b.category_id
           ORDER BY c.name, b.currency, b.effective_month DESC""",
    )


def get_effective_budgets(conn, month) -> pd.DataFrame:
    """The budget in force for `month` (a 'YYYY-MM' string) per category+currency:
    the most recent row whose effective_month is on or before that month. This
    is what makes an unchanged budget carry forward automatically."""
    return query_df(
        conn,
        """SELECT b.id, b.category_id, c.name AS category, b.currency,
                  b.monthly_amount, b.effective_month
           FROM budgets b JOIN categories c ON c.id = b.category_id
           WHERE b.effective_month = (
               SELECT MAX(b2.effective_month) FROM budgets b2
               WHERE b2.category_id = b.category_id AND b2.currency = b.currency
                 AND b2.effective_month <= %s)
           ORDER BY c.name, b.currency""",
        (month,),
    )


def upsert_budget(conn, category_id, currency, monthly_amount, effective_month=None):
    """Set a budget effective from `effective_month` ('YYYY-MM', default the
    current month). Re-setting the same category+currency+month updates it.
    Returns the row's id (existing call sites ignore the return value)."""
    if effective_month is None:
        effective_month = home_month()
    cur = conn.execute(
        """INSERT INTO budgets (category_id, currency, monthly_amount, effective_month)
           VALUES (%s, %s, %s, %s)
           ON CONFLICT(category_id, currency, effective_month) DO UPDATE SET
             monthly_amount = excluded.monthly_amount,
             updated_at = to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')
           RETURNING id""",
        (category_id, currency, monthly_amount, effective_month),
    )
    budget_id = cur.fetchone()["id"]
    conn.commit()
    return budget_id


def get_budget(conn, budget_id):
    """A single budget row, or None."""
    row = conn.execute(
        """SELECT b.id, c.name AS category, b.category_id, b.currency,
                  b.monthly_amount, b.effective_month
           FROM budgets b JOIN categories c ON c.id = b.category_id
           WHERE b.id = %s""",
        (budget_id,),
    ).fetchone()
    return dict(row) if row else None


def delete_budget(conn, budget_id):
    conn.execute("DELETE FROM budgets WHERE id = %s", (budget_id,))
    conn.commit()


def spend_vs_budget_current_month(conn) -> pd.DataFrame:
    """Current-month spend vs. the budget in force this month (newest budget
    with effective_month on or before this month), per category, currency-aware.

    Shared-couple expenses count at **50%** — the owner's fair share — regardless
    of who paid (the owner's real account or the partner's ledger account), so the
    budget reflects what the spending actually costs her, not the full shared
    amount. The who-owes-whom settlement lives on the Gastos Hogar page.

    A budget set on a top-level category covers its subcategories too:
    transactions are almost always filed under a subcategory, so matching only
    the budget's own category_id left a parent budget showing 0 spent."""
    month_prefix = home_month()
    return query_df(
        conn,
        """SELECT c.name AS category, b.currency, b.monthly_amount, b.effective_month,
                  COALESCE((SELECT SUM(CASE WHEN t.labels = %s THEN t.amount * 0.5
                                            ELSE t.amount END)
                            FROM transactions t
                            JOIN accounts a ON a.id = t.account_id
                            JOIN categories tc ON tc.id = t.category_id
                            WHERE (t.category_id = b.category_id OR tc.parent_id = b.category_id)
                              AND a.currency = b.currency
                              AND t.type = 'expense'
                              AND left(t.date, 7) = %s), 0) AS spent
           FROM budgets b JOIN categories c ON c.id = b.category_id
           WHERE b.effective_month = (
               SELECT MAX(b2.effective_month) FROM budgets b2
               WHERE b2.category_id = b.category_id AND b2.currency = b.currency
                 AND b2.effective_month <= %s)
           ORDER BY c.name""",
        (LABEL_SHARED_COUPLE, month_prefix, month_prefix),
    )


def spend_by_category(conn, currency=None, date_from=None, date_to=None) -> pd.DataFrame:
    sql = """
        SELECT c.name AS category, a.currency, SUM(t.amount) AS total
        FROM transactions t
        JOIN categories c ON c.id = t.category_id
        JOIN accounts a ON a.id = t.account_id
        WHERE t.type = 'expense'
    """
    params = []
    if currency:
        sql += " AND a.currency = %s"
        params.append(currency)
    if date_from:
        sql += " AND t.date >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND t.date <= %s"
        params.append(date_to)
    sql += " GROUP BY c.name, a.currency ORDER BY total DESC"
    return query_df(conn, sql, tuple(params))


def real_personal_spend(conn, currency, date_from=None, date_to=None) -> float:
    """The owner's actual personal cost for a period, one currency at a time:
    excludes event accounts (accounts.is_event_account) and top-level categories
    flagged exclude_from_personal_spend, and — matching
    spend_vs_budget_current_month — counts `shared-couple` expenses at 50%
    regardless of which account paid (the owner's or the partner's ledger). This
    is the number goal-tracker / expense-analyst should use for "real personal
    spend", instead of ad-hoc SQL per skill run."""
    sql = """
        SELECT SUM(CASE WHEN t.labels = %s THEN t.amount * 0.5 ELSE t.amount END) AS total
        FROM transactions t
        JOIN accounts a ON a.id = t.account_id
        JOIN categories c ON c.id = t.category_id
        LEFT JOIN categories p ON p.id = c.parent_id
        WHERE t.type = 'expense'
          AND a.currency = %s
          AND NOT a.is_event_account
          AND NOT COALESCE(p.exclude_from_personal_spend, c.exclude_from_personal_spend)
    """
    params = [LABEL_SHARED_COUPLE, currency]
    if date_from:
        sql += " AND t.date >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND t.date <= %s"
        params.append(date_to)
    row = conn.execute(sql, params).fetchone()
    return float(row["total"] or 0)


def _end_of_day(date_to):
    """`date` columns are `text`, so a filter is a string comparison, not a
    real date one — a bare 'YYYY-MM-DD' sorts *before* any same-day
    timestamped row ('2026-07-31' < '2026-07-31T14:00...'), silently
    excluding same-day transactions from a `<=` filter. This bit a live page
    once (see the gastos_hogar.py date_to fix) because the caller forgot to
    account for it; normalizing here means every caller of these two
    household functions is safe by default instead of having to remember."""
    if date_to and "T" not in date_to:
        return f"{date_to}T23:59:59"
    return date_to


def household_balance(conn, currency, date_from=None, date_to=None) -> dict:
    """Who paid what for shared household expenses (labels='shared-couple'),
    and who owes whom. The owner's paid total = any non-ledger account's
    shared-couple expenses; the partner's = their ledger account's. One currency
    at a time — never sum across currencies.

    Clamped to this currency's latest settlement (household_tracking_start)
    regardless of the requested date_from — expenses tagged shared-couple
    from before that currency's balance-tracking start (or last settlement)
    were settled some other way; the running balance must never resurrect
    them, even if a caller asks for an earlier month explicitly."""
    tracking_start = household_tracking_start(conn, currency)
    date_from = tracking_start if date_from is None else max(date_from, tracking_start)
    date_to = _end_of_day(date_to)
    sql = """
        SELECT a.name AS account, SUM(t.amount) AS paid
        FROM transactions t
        JOIN accounts a ON a.id = t.account_id
        WHERE t.type = 'expense' AND t.labels = %s AND a.currency = %s
    """
    params = [LABEL_SHARED_COUPLE, currency]
    if date_from:
        sql += " AND t.date >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND t.date <= %s"
        params.append(date_to)
    sql += " GROUP BY a.name"
    by_account = query_df(conn, sql, tuple(params))

    partner_names = partner_ledger_account_names(conn)
    is_partner_row = by_account["account"].isin(partner_names)
    partner_paid = float(by_account.loc[is_partner_row, "paid"].sum())
    owner_paid = float(by_account.loc[~is_partner_row, "paid"].sum())
    total = owner_paid + partner_paid
    fair_share = total / 2
    net = owner_paid - fair_share  # >0: the partner owes the owner; <0: the other way round
    return {
        "currency": currency, "total": total,
        "owner_paid": owner_paid, "partner_paid": partner_paid,
        "fair_share": fair_share, "net": net,
        "owed_amount": abs(net),
        # Who owes: "partner" owes the owner when the owner fronted more, and vice versa.
        # Display names come from household_member_names().
        "owed_by_role": "partner" if net > 1e-9 else ("owner" if net < -1e-9 else None),
    }

def shared_household_spend_by_category(conn, currency, date_from=None, date_to=None) -> pd.DataFrame:
    """Category breakdown of shared spend. Same tracking-start clamp and
    same date_to end-of-day normalization as household_balance — see its
    docstring."""
    tracking_start = household_tracking_start(conn, currency)
    date_from = tracking_start if date_from is None else max(date_from, tracking_start)
    date_to = _end_of_day(date_to)
    sql = """
        SELECT c.name AS category, SUM(t.amount) AS total
        FROM transactions t
        JOIN categories c ON c.id = t.category_id
        JOIN accounts a ON a.id = t.account_id
        WHERE t.type = 'expense' AND t.labels = %s AND a.currency = %s
    """
    params = [LABEL_SHARED_COUPLE, currency]
    if date_from:
        sql += " AND t.date >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND t.date <= %s"
        params.append(date_to)
    sql += " GROUP BY c.name ORDER BY total DESC"
    return query_df(conn, sql, tuple(params))


# ---------------------------------------------------------------------------
# Household budget — shared limits per category, alerted to both partners.
# ---------------------------------------------------------------------------

HOUSEHOLD_BUDGET_NEAR = 0.8  # "getting close" starts here; >= 1.0 is "over"


def upsert_household_budget(conn, category_id, currency, monthly_amount):
    cur = conn.execute(
        """INSERT INTO household_budgets (category_id, currency, monthly_amount)
           VALUES (%s, %s, %s)
           ON CONFLICT (category_id, currency) DO UPDATE SET
             monthly_amount = excluded.monthly_amount,
             updated_at = to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')
           RETURNING id""",
        (category_id, currency, monthly_amount),
    )
    row_id = cur.fetchone()["id"]
    conn.commit()
    return row_id


def delete_household_budget(conn, category_id, currency):
    conn.execute(
        "DELETE FROM household_budgets WHERE category_id = %s AND currency = %s",
        (category_id, currency),
    )
    conn.commit()


def household_spend_vs_budget(conn, month=None) -> pd.DataFrame:
    """Each household budget with what the couple has spent on it this month.
    Spend is the FULL amount of every expense labelled shared-couple (open or
    settled-directly, from any account), in the budget's own currency, and a
    budget on a top-level category also counts its subcategories. Never sums
    across currencies. Unlike the personal budget there is no 50% halving."""
    month = month or home_month()
    return query_df(
        conn,
        """
        SELECT b.category_id, c.name AS category, b.currency, b.monthly_amount,
               COALESCE((
                   SELECT SUM(t.amount)
                   FROM transactions t
                   JOIN categories tc ON tc.id = t.category_id
                   JOIN accounts a ON a.id = t.account_id
                   WHERE t.type = 'expense'
                     AND t.labels IN (%s, %s)
                     AND a.currency = b.currency
                     AND substr(t.date, 1, 7) = %s
                     AND (t.category_id = b.category_id OR tc.parent_id = b.category_id)
               ), 0) AS spent
        FROM household_budgets b
        JOIN categories c ON c.id = b.category_id
        ORDER BY b.currency, c.name
        """,
        (LABEL_SHARED_COUPLE, LABEL_SHARED_COUPLE_SETTLED, month),
    )


def household_budget_crossings(conn, saved, month=None) -> list:
    """`saved` = [(currency, category_id, amount)] of shared expenses just
    committed. Returns one dict per household budget (the category's own and
    its parent's) that the batch pushed over 80% or over 100% — only the
    crossing is reported, so later expenses in a category already over budget
    don't re-alert. Level is "over" or "near"."""
    if not saved:
        return []
    status = household_spend_vs_budget(conn, month)
    if status.empty:
        return []
    added = {}  # (category_id, currency) -> amount the batch added to that budget
    for currency, category_id, amount in saved:
        ids = [category_id]
        parent = conn.execute("SELECT parent_id FROM categories WHERE id = %s", (category_id,)).fetchone()
        if parent and parent["parent_id"]:
            ids.append(parent["parent_id"])
        for cid in ids:
            added[(cid, currency)] = added.get((cid, currency), 0.0) + float(amount)
    crossings = []
    for (cid, currency), amount in added.items():
        match = status[(status["category_id"] == cid) & (status["currency"] == currency)]
        if match.empty:
            continue
        row = match.iloc[0]
        limit = float(row["monthly_amount"])
        if limit <= 0:
            continue
        after = float(row["spent"])
        before = after - amount
        level = None
        if after / limit >= 1.0 and before / limit < 1.0:
            level = "over"
        elif after / limit >= HOUSEHOLD_BUDGET_NEAR and before / limit < HOUSEHOLD_BUDGET_NEAR:
            level = "near"
        if level:
            crossings.append({
                "category": row["category"], "currency": currency,
                "spent": after, "monthly_amount": limit, "pct": after / limit, "level": level,
            })
    return crossings



def couple_spend_by_category(conn, currency, date_from=None, date_to=None) -> pd.DataFrame:
    """Everything spent "as a couple" in this currency, by category — both
    LABEL_SHARED_COUPLE (open, feeds the running household balance) and
    LABEL_SHARED_COUPLE_SETTLED (already squared directly between them).
    Unlike household_balance()/shared_household_spend_by_category(), this is
    pure spend analysis, not a who-owes-whom calculation: amounts are raw
    (not halved — a settled row is already one person's real share, and an
    open row's other half lives implicitly in the balance, not here), and
    there's no settlement-date clamp, since settled rows
    were never part of that debt-tracking system in the first place.
    date_to is end-of-day normalized like the other two, for the same
    same-day-string-comparison reason (see _end_of_day)."""
    date_to = _end_of_day(date_to)
    sql = """
        SELECT c.name AS category, SUM(t.amount) AS total
        FROM transactions t
        JOIN categories c ON c.id = t.category_id
        JOIN accounts a ON a.id = t.account_id
        WHERE t.type = 'expense' AND t.labels IN (%s, %s) AND a.currency = %s
    """
    params = [LABEL_SHARED_COUPLE, LABEL_SHARED_COUPLE_SETTLED, currency]
    if date_from:
        sql += " AND t.date >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND t.date <= %s"
        params.append(date_to)
    sql += " GROUP BY c.name ORDER BY total DESC"
    return query_df(conn, sql, tuple(params))


def monthly_totals(conn, currency=None) -> pd.DataFrame:
    sql = """
        SELECT left(t.date, 7) AS month, a.currency,
               SUM(CASE WHEN t.type = 'income' THEN t.amount ELSE 0 END) AS income,
               SUM(CASE WHEN t.type = 'expense' THEN t.amount ELSE 0 END) AS expense
        FROM transactions t
        JOIN accounts a ON a.id = t.account_id
    """
    params = []
    if currency:
        sql += " WHERE a.currency = %s"
        params.append(currency)
    sql += " GROUP BY month, a.currency ORDER BY month"
    return query_df(conn, sql, tuple(params))


def add_email_candidate(conn, chat_id, account_id, date, amount, payee, proposed_category, status, question=None) -> int:
    """Stage a bank-notification-email candidate flagged by
    reconcile-email-transactions-auto, awaiting a 'correo N: ...' reply."""
    return conn.execute(
        """INSERT INTO pending_email_candidates
           (chat_id, account_id, date, amount, payee, proposed_category, status, question)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
           RETURNING id""",
        (str(chat_id), account_id, date, amount, payee, proposed_category, status, question),
    ).fetchone()["id"]


def get_open_email_candidates(conn, chat_id) -> pd.DataFrame:
    return query_df(
        conn,
        """SELECT id, account_id, date, amount, payee, proposed_category, status, question, created_at
           FROM pending_email_candidates WHERE chat_id = %s ORDER BY id""",
        (str(chat_id),),
    )


def get_email_candidate(conn, candidate_id):
    """A single candidate as a dict (or None) — used by the bot to resolve one
    'correo N: ...' reply immediately, not via query_df/DataFrame."""
    row = conn.execute(
        """SELECT id, chat_id, account_id, date, amount, payee, proposed_category, status, question
           FROM pending_email_candidates WHERE id = %s""",
        (candidate_id,),
    ).fetchone()
    return dict(row) if row else None


def delete_email_candidate(conn, candidate_id):
    conn.execute("DELETE FROM pending_email_candidates WHERE id = %s", (candidate_id,))
    conn.commit()


@contextmanager
def pending_confirmation_lock(conn, chat_id):
    """Serializes all read-modify-write access to one chat's pending
    confirmation batch for the duration of the block, via a Postgres
    advisory lock scoped to a transaction (auto-released on exit even on
    error). The bot agent fires stage_transaction/stage_transfer/
    correct_pending as several parallel tool calls within a single turn;
    each one used to read the batch, append/edit in Python, and overwrite
    the whole row, so concurrent calls clobbered each other and silently
    dropped movements (see .claude/memory/021-pending-confirmation-race-condition.md).
    Wrap the read + set_pending_confirmation/delete_pending_confirmation
    calls for one movement in this context so they run atomically."""
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (str(chat_id),))
        yield


def get_pending_confirmation(conn, chat_id):
    """The movements list for a chat's open /procesar review batch, or None
    if there isn't one. Durable so a Railway redeploy mid-review doesn't
    silently drop it (see .claude/memory/018-durable-pending-confirmation.md)."""
    row = conn.execute(
        "SELECT movements FROM pending_confirmation_batches WHERE chat_id = %s",
        (str(chat_id),),
    ).fetchone()
    return row["movements"] if row else None


def set_pending_confirmation(conn, chat_id, movements):
    """No explicit conn.commit(): the connection is autocommit, so a bare
    execute() outside a transaction commits itself already, and calling
    .commit() explicitly would error when this runs inside
    pending_confirmation_lock's `with conn.transaction():` block."""
    from psycopg.types.json import Jsonb

    conn.execute(
        """INSERT INTO pending_confirmation_batches (chat_id, movements) VALUES (%s, %s)
           ON CONFLICT (chat_id) DO UPDATE SET movements = EXCLUDED.movements""",
        (str(chat_id), Jsonb(movements)),
    )


def delete_pending_confirmation(conn, chat_id):
    conn.execute("DELETE FROM pending_confirmation_batches WHERE chat_id = %s", (str(chat_id),))


def find_similar_transactions(conn, account_id, amount, date, window_days=3) -> pd.DataFrame:
    """Existing transactions on the same account, same amount, within
    +/- window_days of the given date — used to flag likely duplicates
    before saving a new one from the Telegram bot."""
    return query_df(
        conn,
        """SELECT t.id, t.date, t.amount, t.payee, t.note, c.name AS category
           FROM transactions t
           JOIN categories c ON c.id = t.category_id
           WHERE t.account_id = %s
             AND t.amount = %s
             AND ABS(EXTRACT(EPOCH FROM (t.date::timestamptz - %s::timestamptz)) / 86400.0) <= %s
           ORDER BY t.date DESC""",
        (account_id, amount, date, window_days),
    )


def add_loan(conn, name, currency, principal, monthly_rate, term_months, monthly_insurance, start_date, note=None):
    """Returns the new row's id (existing call sites ignore the return value)."""
    cur = conn.execute(
        """INSERT INTO loans
           (name, currency, principal, monthly_rate, term_months, monthly_insurance, start_date, note)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
           RETURNING id""",
        (name, currency, principal, monthly_rate, term_months, monthly_insurance, start_date, note),
    )
    loan_id = cur.fetchone()["id"]
    conn.commit()
    return loan_id


def get_loans(conn, include_archived=False) -> pd.DataFrame:
    sql = "SELECT * FROM loans"
    if not include_archived:
        sql += " WHERE is_active = 1"
    sql += " ORDER BY start_date DESC"
    return query_df(conn, sql)


def get_loan(conn, loan_id):
    """A single loan row, or None."""
    row = conn.execute("SELECT * FROM loans WHERE id = %s", (loan_id,)).fetchone()
    return dict(row) if row else None


_LOAN_UPDATABLE_FIELDS = {
    "name", "currency", "principal", "monthly_rate", "term_months",
    "monthly_insurance", "start_date", "note", "is_active",
}


def update_loan(conn, loan_id, **fields):
    """Partial update — only the fields passed are touched. Unknown field
    names raise rather than silently doing nothing. `is_active` is included
    so a single PATCH can archive/reactivate alongside other edits."""
    unknown = set(fields) - _LOAN_UPDATABLE_FIELDS
    if unknown:
        raise ValueError(f"Campos desconocidos en update_loan: {sorted(unknown)}")
    if not fields:
        return
    assignments = ", ".join(f"{name} = %s" for name in fields)
    conn.execute(
        f"UPDATE loans SET {assignments} WHERE id = %s",
        (*fields.values(), loan_id),
    )
    conn.commit()


def delete_loan(conn, loan_id):
    conn.execute("DELETE FROM loans WHERE id = %s", (loan_id,))
    conn.commit()


def loan_amortization_status(principal, monthly_rate, term_months, monthly_insurance, start_date) -> dict:
    """Standard fixed-rate amortization schedule computed on the fly as of
    today — doesn't require logging each individual payment as a transaction."""
    start = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
    now = home_now()
    months_elapsed = (now.year - start.year) * 12 + (now.month - start.month)
    if now.day < start.day:
        months_elapsed -= 1
    months_elapsed = max(0, min(months_elapsed, term_months))

    r, n = monthly_rate, term_months
    if r > 0:
        payment = principal * r / (1 - (1 + r) ** -n)
        remaining_balance = principal * (1 + r) ** months_elapsed - payment * (((1 + r) ** months_elapsed - 1) / r)
    else:
        payment = principal / n
        remaining_balance = principal - payment * months_elapsed
    remaining_balance = max(0.0, remaining_balance)

    principal_paid = principal - remaining_balance
    interest_paid = payment * months_elapsed - principal_paid

    return {
        "monthly_payment": payment,
        "total_monthly_cost": payment + monthly_insurance,
        "months_elapsed": months_elapsed,
        "months_remaining": term_months - months_elapsed,
        "remaining_balance": remaining_balance,
        "principal_paid": principal_paid,
        "interest_paid": interest_paid,
        "progress_pct": (principal_paid / principal) if principal else 0.0,
    }


# --- Investment policies (life-insurance-as-investment, e.g. an insurer's indexed policy) ---
#
# A policy is NOT an accounts row — see the schema comment on
# `investment_policies` for why. Its premiums stay ordinary expense
# transactions (so budgets see them); its *value* lives in
# investment_policy_values and is the only thing that feeds net worth.

# A statement reading older than this is shown with a "refresh me" warning:
# every derived number (return, gain, net worth) is only as fresh as it is.
POLICY_VALUE_STALE_DAYS = 120


def add_investment_policy(conn, name, currency, start_date, provider=None, policy_number=None,
                          maturity_date=None, monthly_premium=0.0, expected_payout=None,
                          category_id=None, note=None):
    """Returns the policy id, creating it or leaving an existing one with the
    same policy_number untouched (so the setup script is re-runnable)."""
    return conn.execute(
        """INSERT INTO investment_policies
           (name, provider, policy_number, currency, start_date, maturity_date,
            monthly_premium, expected_payout, category_id, note)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT (policy_number) DO UPDATE SET policy_number = EXCLUDED.policy_number
           RETURNING id""",
        (name, provider, policy_number, currency, start_date, maturity_date,
         monthly_premium, expected_payout, category_id, note),
    ).fetchone()["id"]


def get_investment_policies(conn, include_archived=False) -> pd.DataFrame:
    sql = "SELECT * FROM investment_policies"
    if not include_archived:
        sql += " WHERE is_active = 1"
    sql += " ORDER BY start_date"
    return query_df(conn, sql)


def get_investment_policy(conn, policy_id):
    """A single policy row, or None."""
    row = conn.execute("SELECT * FROM investment_policies WHERE id = %s", (policy_id,)).fetchone()
    return dict(row) if row else None


_POLICY_UPDATABLE_FIELDS = {
    "name", "provider", "policy_number", "currency", "start_date", "maturity_date",
    "monthly_premium", "expected_payout", "category_id", "note", "is_active",
}


def update_investment_policy(conn, policy_id, **fields):
    """Partial update — only the fields passed are touched. Unknown field names
    raise rather than silently doing nothing."""
    unknown = set(fields) - _POLICY_UPDATABLE_FIELDS
    if unknown:
        raise ValueError(f"Campos desconocidos en update_investment_policy: {sorted(unknown)}")
    if not fields:
        return
    assignments = ", ".join(f"{name} = %s" for name in fields)
    conn.execute(
        f"UPDATE investment_policies SET {assignments} WHERE id = %s",
        (*fields.values(), policy_id),
    )
    conn.commit()


def add_policy_payment(conn, policy_id, payment_date, amount, source="manual", note=None):
    """Idempotent on (policy_id, payment_date, amount). Returns the new row's
    id, or None if it was a duplicate — falsy either way a caller only checks
    truthiness (e.g. `elif add_policy_payment(...):`), but an id lets a caller
    that needs it (the API) fetch the created row without a second lookup."""
    row = conn.execute(
        """INSERT INTO investment_policy_payments (policy_id, payment_date, amount, source, note)
           VALUES (%s, %s, %s, %s, %s)
           ON CONFLICT (policy_id, payment_date, amount) DO NOTHING
           RETURNING id""",
        (policy_id, payment_date, amount, source, note),
    ).fetchone()
    conn.commit()
    return row["id"] if row else None


def get_policy_payments(conn, policy_id) -> pd.DataFrame:
    return query_df(
        conn,
        """SELECT id, policy_id, payment_date, amount, source, note
           FROM investment_policy_payments WHERE policy_id = %s
           ORDER BY payment_date, id""",
        (policy_id,),
    )


def get_policy_payment(conn, payment_id):
    """A single payment row, or None."""
    row = conn.execute(
        "SELECT * FROM investment_policy_payments WHERE id = %s", (payment_id,)
    ).fetchone()
    return dict(row) if row else None


def delete_policy_payment(conn, payment_id):
    conn.execute("DELETE FROM investment_policy_payments WHERE id = %s", (payment_id,))
    conn.commit()


def add_policy_value(conn, policy_id, as_of_date, kind, value, projected_contributions=None, note=None):
    """Upsert so a mistyped reading can be corrected by re-entering the same
    date instead of having to delete the row first. Returns the row's id
    (existing call sites ignore the return value)."""
    cur = conn.execute(
        """INSERT INTO investment_policy_values
           (policy_id, as_of_date, kind, value, projected_contributions, note)
           VALUES (%s, %s, %s, %s, %s, %s)
           ON CONFLICT (policy_id, kind, as_of_date) DO UPDATE SET
             value = excluded.value,
             projected_contributions = excluded.projected_contributions,
             note = excluded.note
           RETURNING id""",
        (policy_id, as_of_date, kind, value, projected_contributions, note),
    )
    value_id = cur.fetchone()["id"]
    conn.commit()
    return value_id


def get_policy_values(conn, policy_id, kind=None) -> pd.DataFrame:
    sql = """SELECT id, policy_id, as_of_date, kind, value, projected_contributions, note
             FROM investment_policy_values WHERE policy_id = %s"""
    params = [policy_id]
    if kind is not None:
        sql += " AND kind = %s"
        params.append(kind)
    sql += " ORDER BY as_of_date, id"
    return query_df(conn, sql, tuple(params))


def get_policy_value(conn, value_id):
    """A single value reading, or None."""
    row = conn.execute(
        "SELECT * FROM investment_policy_values WHERE id = %s", (value_id,)
    ).fetchone()
    return dict(row) if row else None


def delete_policy_value(conn, value_id):
    conn.execute("DELETE FROM investment_policy_values WHERE id = %s", (value_id,))
    conn.commit()


def policy_current_values(conn) -> pd.DataFrame:
    """Latest kind='actual' reading per active policy — the only policy number
    that feeds net worth. `as_of_date` travels with it so the UI can show how
    old the figure is instead of presenting a stale value as current."""
    return query_df(
        conn,
        """SELECT p.id AS policy_id, p.name, p.currency, v.value, v.as_of_date
           FROM investment_policies p
           JOIN investment_policy_values v ON v.policy_id = p.id AND v.kind = 'actual'
           WHERE p.is_active = 1
             AND v.as_of_date = (SELECT MAX(v2.as_of_date) FROM investment_policy_values v2
                                 WHERE v2.policy_id = p.id AND v2.kind = 'actual')
           ORDER BY p.name""",
    )


def sync_policy_payments_from_ledger(conn, policy_id) -> int:
    """Copy premium expenses logged in the policy's category into its payment
    history, and return how many rows were new.

    Only imports transactions dated strictly *after* the latest contribution on
    record. The UNIQUE constraint alone is not enough: the insurer's date is the
    day it received the premium, which runs a day or two off the day she logged
    the card charge (certificate 2025-09-29 vs. ledger 2025-09-30), so an
    exact-tuple match would re-import every already-seeded payment as a
    duplicate. Anything already covered by the certificate is by definition not
    newer than the last seeded payment."""
    policy = conn.execute(
        "SELECT category_id FROM investment_policies WHERE id = %s", (policy_id,)
    ).fetchone()
    if not policy or policy["category_id"] is None:
        return 0
    inserted = conn.execute(
        """INSERT INTO investment_policy_payments (policy_id, payment_date, amount, source, note)
           SELECT %s, left(t.date, 10), t.amount, 'ledger', t.note
           FROM transactions t
           WHERE t.category_id = %s AND t.type = 'expense'
             AND left(t.date, 10) > COALESCE(
                   (SELECT MAX(p.payment_date) FROM investment_policy_payments p
                    WHERE p.policy_id = %s), '')
           ON CONFLICT (policy_id, payment_date, amount) DO NOTHING
           RETURNING id""",
        (policy_id, policy["category_id"], policy_id),
    ).fetchall()
    conn.commit()
    return len(inserted)


def xirr(cashflows, guess_low=-0.95, guess_high=5.0) -> float:
    """Annualised internal rate of return for irregularly-spaced flows.

    `cashflows` is [(date, amount), ...] with contributions negative and the
    current/terminal value positive. Solved by bisection rather than
    Newton-Raphson: no derivative, no divergence, and no numpy/scipy dependency
    (neither is in requirements.txt). Returns None when the flows don't bracket
    a root — e.g. all-negative flows, which have no meaningful IRR."""
    flows = sorted(cashflows, key=lambda cf: cf[0])
    if len(flows) < 2:
        return None
    origin = flows[0][0]

    def npv(rate):
        return sum(
            amount / (1.0 + rate) ** ((date - origin).days / 365.0)
            for date, amount in flows
        )

    low, high = guess_low, guess_high
    npv_low, npv_high = npv(low), npv(high)
    if npv_low * npv_high > 0:
        return None
    for _ in range(200):
        mid = (low + high) / 2.0
        if npv_low * npv(mid) <= 0:
            high = mid
        else:
            low, npv_low = mid, npv(mid)
    return (low + high) / 2.0


def _parse_iso_date(value):
    """Tolerates both the bare 'YYYY-MM-DD' this module writes and the full
    'YYYY-MM-DDTHH:MM:SS.mmmZ' timestamps `transactions.date` uses."""
    if value is None:
        return None
    return datetime.fromisoformat(str(value)[:10].strip()).date()


def _months_between(start, end) -> int:
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return months


def policy_status(payments_df, values_df, monthly_premium, start_date, maturity_date, as_of=None) -> dict:
    """Everything the Inversiones page shows for one policy, computed on the fly
    from its payment history and value readings — same spirit as
    `loan_amortization_status`: pure, no `conn`, scalars and DataFrames in.

    Every field that depends on a missing input comes back as None rather than
    0, so the page can render honestly before the insurer's illustration and the
    current cash value have been entered."""
    today = as_of or home_now().date()
    start = _parse_iso_date(start_date)
    maturity = _parse_iso_date(maturity_date)

    payments = [
        (_parse_iso_date(row["payment_date"]), float(row["amount"]))
        for _, row in payments_df.iterrows()
    ] if payments_df is not None and not payments_df.empty else []
    total_contributed = sum(amount for _, amount in payments)

    actuals = values_df[values_df["kind"] == "actual"] if values_df is not None and not values_df.empty else None
    projected = values_df[values_df["kind"] == "projected"] if values_df is not None and not values_df.empty else None

    current_value = value_as_of = value_age_days = None
    if actuals is not None and not actuals.empty:
        latest = actuals.sort_values("as_of_date").iloc[-1]
        current_value = float(latest["value"])
        value_as_of = _parse_iso_date(latest["as_of_date"])
        value_age_days = (today - value_as_of).days

    gain_abs = gain_pct = annual_return = None
    if current_value is not None:
        gain_abs = current_value - total_contributed
        gain_pct = (gain_abs / total_contributed) if total_contributed else None
        if payments:
            annual_return = xirr([(d, -a) for d, a in payments] + [(value_as_of, current_value)])

    months_elapsed = _months_between(start, today) if start else None
    months_to_maturity = max(0, _months_between(today, maturity)) if maturity else None
    progress_pct = None
    if start and maturity:
        total_months = _months_between(start, maturity)
        progress_pct = min(months_elapsed / total_months, 1.0) if total_months > 0 else None

    # Plan vs. reality: interpolate the illustration's curve at today's date.
    projected_value_now = vs_plan_pct = None
    plan_contributions_now = None
    if projected is not None and not projected.empty:
        rows = [
            (_parse_iso_date(row["as_of_date"]), float(row["value"]), row["projected_contributions"])
            for _, row in projected.iterrows()
        ]
        rows.sort()
        projected_value_now = _interpolate_at([(d, v) for d, v, _ in rows], today)
        if projected_value_now and current_value is not None:
            vs_plan_pct = current_value / projected_value_now
        contribution_points = [(d, float(c)) for d, _, c in rows if c is not None]
        plan_contributions_now = _interpolate_at(contribution_points, today)

    # Contribution adherence: has she actually put in what was expected by now?
    # The illustration's own assumed contributions are the right benchmark when
    # they're loaded — that is literally the plan she's checking against. The
    # fallback (current premium x elapsed months) reads low on purpose here:
    # her premium has stepped up over the years, so it charges today's rate for
    # the earliest ones. `expected_contributions_source` lets the UI say so
    # rather than letting her read it as "estás atrasada".
    expected_contributions = contribution_adherence_pct = None
    expected_contributions_source = None
    if plan_contributions_now:
        expected_contributions = plan_contributions_now
        expected_contributions_source = "plan"
    elif monthly_premium and months_elapsed is not None:
        expected_contributions = monthly_premium * (months_elapsed + 1)
        expected_contributions_source = "current_premium"
    if expected_contributions:
        contribution_adherence_pct = total_contributed / expected_contributions

    return {
        "total_contributed": total_contributed,
        "payments_count": len(payments),
        "current_value": current_value,
        "value_as_of": value_as_of,
        "value_age_days": value_age_days,
        "value_is_stale": (value_age_days is not None and value_age_days > POLICY_VALUE_STALE_DAYS),
        "gain_abs": gain_abs,
        "gain_pct": gain_pct,
        "annual_return": annual_return,
        "months_elapsed": months_elapsed,
        "months_to_maturity": months_to_maturity,
        "progress_pct": progress_pct,
        "expected_contributions": expected_contributions,
        "expected_contributions_source": expected_contributions_source,
        "contribution_adherence_pct": contribution_adherence_pct,
        "projected_value_now": projected_value_now,
        "vs_plan_pct": vs_plan_pct,
    }


def _interpolate_at(points, target):
    """Linear interpolation over [(date, value), ...] sorted by date. Returns
    the nearest endpoint outside the range rather than extrapolating — an
    illustration's curve says nothing about dates it doesn't cover."""
    if not points:
        return None
    if target <= points[0][0]:
        return points[0][1]
    if target >= points[-1][0]:
        return points[-1][1]
    for (d0, v0), (d1, v1) in zip(points, points[1:]):
        if d0 <= target <= d1:
            span = (d1 - d0).days
            if span == 0:
                return v1
            return v0 + (v1 - v0) * ((target - d0).days / span)
    return None


# --- Telegram bot short-term memory (bot_chat_history) ---

CHAT_HISTORY_MAX_MESSAGES = 8
CHAT_HISTORY_MAX_AGE_MINUTES = 30
CHAT_HISTORY_KEEP_DAYS = 2


def _utc_stamp(delta: timedelta = timedelta(0)) -> str:
    return (datetime.now(timezone.utc) + delta).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def recent_chat_history(conn, chat_id: str, max_messages: int = CHAT_HISTORY_MAX_MESSAGES,
                        max_age_minutes: int = CHAT_HISTORY_MAX_AGE_MINUTES) -> list:
    """The chat's last text exchanges, oldest first, newer than max_age_minutes.
    [{"role": "user"|"assistant", "content": str}, ...]"""
    rows = conn.execute(
        """SELECT role, content FROM bot_chat_history
           WHERE chat_id = %s AND created_at >= %s
           ORDER BY created_at DESC, id DESC LIMIT %s""",
        (chat_id, _utc_stamp(-timedelta(minutes=max_age_minutes)), max_messages),
    ).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def add_chat_history(conn, chat_id: str, role: str, content: str) -> None:
    """Appends one turn and prunes this chat's rows older than CHAT_HISTORY_KEEP_DAYS."""
    if not content or not content.strip():
        return
    conn.execute(
        "INSERT INTO bot_chat_history (chat_id, role, content) VALUES (%s, %s, %s)",
        (chat_id, role, content.strip()[:4000]),
    )
    conn.execute(
        "DELETE FROM bot_chat_history WHERE chat_id = %s AND created_at < %s",
        (chat_id, _utc_stamp(-timedelta(days=CHAT_HISTORY_KEEP_DAYS))),
    )


def clear_chat_history(conn, chat_id: str) -> None:
    """Called after a confirm/cancel: the exchange that built the draft is done,
    and keeping it would let an old question bleed into the next movement."""
    conn.execute("DELETE FROM bot_chat_history WHERE chat_id = %s", (chat_id,))
