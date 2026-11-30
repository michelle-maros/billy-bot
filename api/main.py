"""Guarded HTTP API for the n8n BillyBot agent. Every write goes through
db/queries.py so the currency/transfer/budget/label invariants encoded there
keep being enforced — n8n never gets a live Postgres credential, only this
shared-secret-gated surface. See docs/telegram-bot.md and
.claude/plans/ for the migration context.

The movement/summary/confirm logic here was ported from the retired Railway
worker (bot/telegram_bot.py, deleted 2026-07-26 — see git history) so the
Telegram UX (numbered summary, confirm/cancel, partner household forcing,
duplicate flags) stayed identical through the cutover; the difference is the
agent stages one movement per turn instead of parsing a whole /procesar
batch at once. This file is now the only implementation."""
import datetime as dt
import difflib
import hashlib
import html
import json
import logging
import os
from typing import Optional

import pandas as pd
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from translations import CATEGORY_ES

from db.db import acquire_connection, release_connection
from db.queries import (
    LABEL_SHARED_COUPLE,
    LABEL_SHARED_COUPLE_SETTLED,
    accounts_referenced_by_name,
    home_month,
    home_now_stamp,
    home_today_iso,
    partner_ledger_account_for_currency,
    partner_ledger_account_names,
    add_account,
    add_category,
    add_investment_policy,
    add_loan,
    add_policy_payment,
    add_policy_value,
    add_transaction,
    add_transfer,
    build_domain_context,
    delete_budget,
    delete_email_candidate,
    delete_loan,
    delete_pending_confirmation,
    delete_policy_payment,
    delete_policy_value,
    delete_transaction,
    delete_transfer,
    find_similar_transactions,
    fmt_amount,
    get_account,
    get_account_balances,
    get_accounts,
    get_budget,
    get_budgets,
    get_categories,
    get_effective_budgets,
    get_email_candidate,
    get_investment_policies,
    get_investment_policy,
    get_loan,
    get_loans,
    get_open_email_candidates,
    get_pending_confirmation,
    get_policy_payment,
    get_policy_payments,
    get_policy_value,
    get_policy_values,
    get_transaction,
    get_transactions,
    get_transfer,
    get_transfers,
    household_balance,
    household_budget_crossings,
    household_spend_vs_budget,
    upsert_household_budget,
    delete_household_budget,
    household_ledger_accounts,
    household_member_names,
    household_setting,
    household_tracking_start,
    loan_amortization_status,
    maybe_add_gmf_tax,
    monthly_totals,
    pending_confirmation_lock,
    policy_status,
    set_pending_confirmation,
    shared_household_spend_by_category,
    spend_by_category,
    spend_vs_budget_current_month,
    sync_policy_payments_from_ledger,
    update_account,
    update_investment_policy,
    update_loan,
    update_transaction,
    update_transfer,
    upsert_budget,
)
from api.security import require_api_key, require_api_key_or_user, require_user

load_dotenv()

# The partner's Telegram chat.
TELEGRAM_ALLOWED_CHAT_ID_PARTNER = os.environ.get("TELEGRAM_ALLOWED_CHAT_ID_PARTNER") or None

app = FastAPI(title="BillyBot Guarded API")
log = logging.getLogger("billybot")


def _is_partner(chat_id) -> bool:
    return TELEGRAM_ALLOWED_CHAT_ID_PARTNER is not None and str(chat_id) == str(TELEGRAM_ALLOWED_CHAT_ID_PARTNER)


def _partner_account_for(conn, currency_hint):
    """The partner's virtual ledger account for this currency, or a 400 when
    household tracking isn't configured (no household_ledger_accounts rows)."""
    name = partner_ledger_account_for_currency(conn, currency_hint)
    if name is None:
        raise HTTPException(
            status_code=400,
            detail="El seguimiento de gastos en pareja no está configurado (falta scripts/seed_household.py).",
        )
    return name


def _reject_partner_account_for_owner(conn, chat_id, *names) -> None:
    """The partner's virtual household accounts are a ledger device for the
    partner's chat only — the agent in the owner's chat used to pick them
    whenever the owner said "gasto en pareja" (it had no other way to express
    "shared"), which misfiled the owner's own spend as the partner's. The
    owner's couple expenses go on their real account with shared_couple=true."""
    if _is_partner(chat_id):
        return
    partner_names = partner_ledger_account_names(conn)
    if any(n in partner_names for n in names if n):
        partner = household_setting(conn, "partner_name") or "la pareja"
        raise HTTPException(
            status_code=400,
            detail=(
                f"Esa es la cuenta virtual de {partner} — solo se usa desde su chat. Registra el gasto en "
                "la cuenta real con la que se pagó (pregunta si no la dijeron) y, si es gasto en "
                "pareja, marca shared_couple=true."
            ),
        )


def _records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> JSON-safe records.

    Pandas' string dtype represents nulls in text columns as NaN rather than
    None, and Starlette's JSONResponse uses allow_nan=False (strict JSON has
    no NaN literal) — so an untouched .to_dict("records") 500s on any row
    with a null note/payee/label. Swap NaN for None before handing off.
    """
    return df.astype(object).where(pd.notnull(df), None).to_dict("records")


def _account_row(accounts_df, name):
    match = accounts_df[accounts_df["name"] == name]
    if match.empty:
        return None
    return match.iloc[0]


def _payment_type_for(account_row) -> str:
    return "credit_card" if account_row["account_type"] == "credit_card" else "cash"


def _movement_date(movement) -> str:
    if movement.get("date"):
        return f"{movement['date']}T12:00:00.000Z"
    # Her local time, not the server's UTC clock — see db.queries.home_now_stamp.
    return home_now_stamp()


# ---------------------------------------------------------------------------
# Categories: existing ones first. The owner analyzes spending by category, so
# every accidental new name ("Dining out" next to "Restaurants") fragments her
# history. The bot may only create a category when it explicitly proposes one.
# ---------------------------------------------------------------------------

def _closest_categories(name: str, names, n: int = 5) -> list[str]:
    """Nearest existing names, also matching the Spanish display names (the
    agent sometimes writes "Mercado" for "Groceries")."""
    names = list(names)
    pool = {nm.lower(): nm for nm in names}
    for en, es in CATEGORY_ES.items():
        if en in names:
            pool.setdefault(es.lower(), en)
    out: list[str] = []
    for hit in difflib.get_close_matches(name.lower(), list(pool), n=n * 2, cutoff=0.5):
        if pool[hit] not in out:
            out.append(pool[hit])
    return out[:n]


def _resolve_category(conn, name, new_category=False, new_category_parent=None):
    """Returns (category_name, parent_name, is_new). An existing category is
    matched case-insensitively and returned with its exact stored name. An
    unknown one is refused with the closest matches, unless the caller
    explicitly proposes it with new_category=True."""
    name = _clean_category(name)
    if not name:
        raise HTTPException(status_code=400, detail="Falta la categoría.")
    known = {r["name"].lower(): r["name"] for r in conn.execute("SELECT name FROM categories").fetchall()}
    if name.lower() in known:
        return known[name.lower()], None, False
    if not new_category:
        suggestions = _closest_categories(name, known.values())
        hint = f" Las más parecidas: {', '.join(suggestions)}." if suggestions else ""
        raise HTTPException(
            status_code=400,
            detail=(
                f"La categoría '{name}' no existe.{hint} Usa una existente. Solo si ninguna sirve y la "
                "nueva va a ser útil para analizar gastos a futuro, vuelve a llamar con new_category=true "
                "(y new_category_parent si encaja bajo una categoría principal existente) y dile al "
                "usuario que estás proponiendo una categoría nueva."
            ),
        )
    parent = None
    if new_category_parent:
        row = conn.execute(
            "SELECT name, parent_id FROM categories WHERE lower(name) = lower(%s)", (new_category_parent,)
        ).fetchone()
        if row is None or row["parent_id"] is not None:
            raise HTTPException(
                status_code=400, detail=f"'{new_category_parent}' no es una categoría principal existente."
            )
        parent = row["name"]
    return name, parent, True


def _category_id_for_save(conn, m) -> Optional[int]:
    """Category id for a staged movement at confirm time. Creates it only when
    the movement was explicitly staged as a new category; otherwise None if the
    name no longer exists (the caller keeps the item in the draft)."""
    if m.get("new_category"):
        parent_id = None
        if m.get("new_category_parent"):
            row = conn.execute("SELECT id FROM categories WHERE name = %s", (m["new_category_parent"],)).fetchone()
            parent_id = row["id"] if row else None
        return add_category(conn, m["category"], parent_id=parent_id)
    row = conn.execute("SELECT id FROM categories WHERE name = %s", (m["category"],)).fetchone()
    return row["id"] if row else None


def _batch_version(movements) -> str:
    """Fingerprint of a draft. Each summary's buttons carry it, so tapping
    ✅/❌ on an older summary can't act on a draft that has changed since."""
    blob = json.dumps(movements or [], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


STALE_BUTTON_MESSAGE = (
    "Ese resumen ya no es el más reciente, así que no hice nada. Te mando el borrador actual 👇"
)


def _describe_movement(m, accounts_df) -> str:
    """Wording carried over from the retired Railway bot so the summary is
    unchanged for the user."""
    if m["kind"] == "clarify":
        return f"⚠️ No entendí: {m.get('clarification_question') or 'falta información'}"
    dup_prefix = "🔎 Posible duplicado — " if m.get("possible_duplicate") else ""
    if m["kind"] == "transfer":
        from_row = _account_row(accounts_df, m["from_account"])
        currency = from_row["currency"] if from_row is not None else ""
        return f"{dup_prefix}🔁 Transferencia {m['from_amount']:,.0f} {currency} {m['from_account']} → {m['to_account']}"
    account_row = _account_row(accounts_df, m["account"])
    currency = account_row["currency"] if account_row is not None else "?"
    tipo = "Gasto" if m["type"] == "expense" else "Ingreso"
    extra = []
    if m.get("payee"):
        extra.append(m["payee"])
    if m.get("note"):
        extra.append(m["note"])
    extra_str = f" — {', '.join(extra)}" if extra else ""
    if m.get("new_category"):
        parent = f" dentro de {m['new_category_parent']}" if m.get("new_category_parent") else ""
        extra_str += f" 🆕 categoría nueva{parent}"
    if m.get("settled_directly"):
        settled_str = " [en pareja, ya saldado directo — no entra al balance]" if m.get("shared_couple") else " [ya saldado directo — no entra al balance]"
    elif m.get("shared_couple"):
        settled_str = " [gasto en pareja]"
    else:
        settled_str = ""
    return (
        f"{dup_prefix}{'💸' if m['type'] == 'expense' else '💰'} {tipo} {fmt_amount(m['amount'], currency)} "
        f"en {m['category']} ({m['account']}){extra_str}{settled_str}"
    )


def _summary_text(movements, accounts_df) -> str:
    if not movements:
        return "No hay nada pendiente por confirmar."
    lines = [f"{i + 1}. {_describe_movement(m, accounts_df)}" for i, m in enumerate(movements)]
    alerts = [m["budget_alert"] for m in movements if m.get("budget_alert")]
    alert_block = ("\n\n" + "\n".join(alerts)) if alerts else ""
    return (
        "Esto entendí:\n\n" + "\n".join(lines) + alert_block +
        "\n\nPuedes responder con instrucciones por número (ej. \"1. ignora, 2. la categoría es X\"), "
        "darle a los botones, o escribir \"confirma\" / \"cancela\"."
    )


def _revalidate_movement(m, accounts_df):
    """If an account name doesn't exist, downgrade to clarify — same guard as
    the bot's _revalidate_movement."""
    if m["kind"] == "transaction":
        if _account_row(accounts_df, m["account"]) is None:
            m["kind"] = "clarify"
            m["clarification_question"] = f"No reconozco la cuenta '{m['account']}' — ¿cuál es exactamente?"
    elif m["kind"] == "transfer":
        missing = [n for n in (m["from_account"], m["to_account"]) if _account_row(accounts_df, n) is None]
        if missing:
            m["kind"] = "clarify"
            m["clarification_question"] = f"No reconozco la cuenta '{missing[0]}' — ¿cuál es exactamente?"
    return m


def _next_id(movements) -> int:
    return (max((m.get("id", 0) for m in movements), default=0)) + 1


def _as_clarify(m, question):
    m = dict(m)
    m["kind"] = "clarify"
    m["clarification_question"] = question
    return m


def _requeue(conn, chat_id, items) -> None:
    """Put items back at the top of the chat's draft (keeping anything staged
    meanwhile), renumbering ids so they stay unique."""
    if not items:
        return
    with pending_confirmation_lock(conn, chat_id):
        merged = [dict(m) for m in items] + list(get_pending_confirmation(conn, chat_id) or [])
        for i, m in enumerate(merged, start=1):
            m["id"] = i
        set_pending_confirmation(conn, chat_id, merged)


def _requeue_safely(conn, chat_id, items) -> None:
    """_requeue that survives a dead connection: if the confirm path failed
    because the connection dropped, `conn` is unusable too, so retry on a fresh
    pooled one. If that also fails, log the items so they can be recovered
    by hand instead of vanishing."""
    if not items:
        return
    try:
        _requeue(conn, chat_id, items)
        return
    except Exception:  # noqa: BLE001
        log.exception("requeue failed on the original connection, retrying on a fresh one")
    fresh = None
    try:
        fresh = acquire_connection()
        _requeue(fresh, chat_id, items)
    except Exception:  # noqa: BLE001
        log.exception("LOST DRAFT ITEMS for chat %s (re-stage by hand): %s",
                      chat_id, json.dumps(items, ensure_ascii=False, default=str))
    finally:
        if fresh is not None:
            release_connection(fresh)


# A staged (not-yet-confirmed) expense is checked against the current
# month's budget for its category+currency so the user sees the warning
# while she's still deciding whether to confirm, not after the fact.
BUDGET_NEAR_THRESHOLD = 0.8  # "getting close" warning starts here; >=1.0 is "over"


def _budget_alert_for(conn, currency: str, category: str, amount: float) -> Optional[str]:
    """Checks the category's own budget AND its parent's — a budget on a
    top-level category (e.g. "Health & Medical") covers its subcategories, and
    used to never warn because staged expenses are filed under a subcategory.
    `amount` is what the expense adds to her budget (half, for a shared one)."""
    budget_df = spend_vs_budget_current_month(conn)
    parent = conn.execute(
        "SELECT p.name FROM categories c JOIN categories p ON p.id = c.parent_id WHERE c.name = %s",
        (category,),
    ).fetchone()
    alerts = []
    for name in [category] + ([parent["name"]] if parent else []):
        match = budget_df[(budget_df["category"] == name) & (budget_df["currency"] == currency)]
        if match.empty:
            continue
        row = match.iloc[0]
        monthly_amount = float(row["monthly_amount"])
        if monthly_amount <= 0:
            continue
        projected = float(row["spent"]) + amount
        pct = projected / monthly_amount
        if pct >= 1.0:
            alerts.append(
                f"⚠️ Con este gasto te pasas del presupuesto de {name}: "
                f"{fmt_amount(projected, currency)} de {fmt_amount(monthly_amount, currency)} ({pct * 100:.0f}%)."
            )
        elif pct >= BUDGET_NEAR_THRESHOLD:
            alerts.append(
                f"👀 Te estás acercando al presupuesto de {name}: "
                f"{fmt_amount(projected, currency)} de {fmt_amount(monthly_amount, currency)} ({pct * 100:.0f}%)."
            )
    return "\n".join(alerts) or None


def _budget_amount(amount: float, shared_open: bool) -> float:
    """spend_vs_budget_current_month counts an open shared-couple expense at
    50%, so the alert has to project the same half."""
    return amount * 0.5 if shared_open else amount


def _summary_payload(movements, accounts_df) -> dict:
    return {
        "pending": movements,
        "summary": _summary_text(movements, accounts_df),
        "count": len(movements),
        "version": _batch_version(movements) if movements else None,
    }


# ---------------------------------------------------------------------------
# Read-only endpoints — the "smarter, can answer questions" surface.
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"ok": True}


@app.get("/context", dependencies=[Depends(require_api_key)])
def context(chat_id: str):
    conn = acquire_connection()
    try:
        accounts_df = get_accounts(conn)
        categories_df = get_categories(conn)
        partner_names = partner_ledger_account_names(conn)
        accounts = [
            {"name": r["name"], "currency": r["currency"], "account_type": r["account_type"]}
            for _, r in accounts_df.iterrows()
            if _is_partner(chat_id) or r["name"] not in partner_names
        ]
        # Both included so the agent knows what's already in flight for this
        # chat without having to guess to call list_pending/list_email_candidates
        # first — matches what the retired bot's route_message used to see.
        movements = get_pending_confirmation(conn, chat_id) or []
        candidates_df = get_open_email_candidates(conn, chat_id)
        # Raw settings (None when unset), so the prompt falls back to "the owner" /
        # "the partner" on a fresh clone instead of the report defaults.
        owner_name = household_setting(conn, "owner_name")
        partner_name = household_setting(conn, "partner_name")
        return {
            "today": home_today_iso(),
            "accounts": accounts,
            "categories": categories_df["name"].tolist(),
            "domain_rules_text": build_domain_context(accounts_df, categories_df),
            "is_partner": _is_partner(chat_id),
            "owner_name": owner_name,
            "partner_name": partner_name,
            "pending_count": len(movements),
            "pending_summary": _summary_text(movements, accounts_df) if movements else None,
            "open_email_candidates": _records(candidates_df),
        }
    finally:
        release_connection(conn)


_ACCOUNT_TYPES = {"cash", "credit_card", "investment"}


class AccountCreateIn(BaseModel):
    name: str
    currency: str
    account_type: str = "cash"


class AccountUpdateIn(BaseModel):
    name: Optional[str] = None
    currency: Optional[str] = None
    account_type: Optional[str] = None
    is_archived: Optional[bool] = None


@app.get("/accounts", dependencies=[Depends(require_api_key_or_user)])
def accounts(include_archived: bool = False):
    conn = acquire_connection()
    try:
        df = get_accounts(conn, include_archived=include_archived)
        return _records(df)
    finally:
        release_connection(conn)


@app.get("/accounts/{account_id}", dependencies=[Depends(require_api_key_or_user)])
def get_account_endpoint(account_id: int):
    conn = acquire_connection()
    try:
        row = get_account(conn, account_id)
        if row is None:
            raise HTTPException(status_code=404, detail=f"No existe la cuenta {account_id}")
        return row
    finally:
        release_connection(conn)


@app.post("/accounts", status_code=201, dependencies=[Depends(require_user)])
def create_account(body: AccountCreateIn):
    if body.account_type not in _ACCOUNT_TYPES:
        raise HTTPException(status_code=400, detail=f"account_type debe ser uno de {sorted(_ACCOUNT_TYPES)}")
    conn = acquire_connection()
    try:
        # add_account is create-OR-FETCH-by-name, not create-or-update: it
        # upserts on the UNIQUE name constraint with `DO UPDATE SET name =
        # EXCLUDED.name` — a no-op write whose only purpose is making
        # `RETURNING id` fire on the conflict branch too. Re-posting an
        # existing name returns 201 with that account's existing id, but
        # silently ignores whatever `currency`/`account_type` this call
        # passed — it does NOT overwrite them. This matches how the
        # Streamlit "add account" form has always behaved. A client that
        # wants to change an existing account's currency/type must call
        # PATCH /accounts/{id}, not re-POST the same name.
        new_id = add_account(conn, body.name, body.currency, account_type=body.account_type)
        return get_account(conn, new_id)
    finally:
        release_connection(conn)


@app.patch("/accounts/{account_id}", dependencies=[Depends(require_user)])
def update_account_endpoint(account_id: int, body: AccountUpdateIn):
    fields = body.model_dump(exclude_unset=True)
    if "account_type" in fields and fields["account_type"] not in _ACCOUNT_TYPES:
        raise HTTPException(status_code=400, detail=f"account_type debe ser uno de {sorted(_ACCOUNT_TYPES)}")
    _coerce_bool_field(fields, "is_archived")
    conn = acquire_connection()
    try:
        current = get_account(conn, account_id)
        if current is None:
            raise HTTPException(status_code=404, detail=f"No existe la cuenta {account_id}")
        if fields.get("name") is not None and fields["name"] != current["name"] \
                and current["name"] in accounts_referenced_by_name(conn):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"'{current['name']}' no se puede renombrar desde aquí: es una cuenta virtual del "
                    "hogar y household_ledger_accounts la busca por su nombre exacto. Cambia el nombre "
                    "allí (private/user/household.yaml + scripts/seed_household.py) al mismo tiempo."
                ),
            )
        if fields:
            update_account(conn, account_id, **fields)
        return get_account(conn, account_id)
    finally:
        release_connection(conn)


@app.get("/categories", dependencies=[Depends(require_api_key_or_user)])
def categories():
    conn = acquire_connection()
    try:
        df = get_categories(conn)
        return _records(df)
    finally:
        release_connection(conn)


_SPENDING_TYPES = {"must", "need", "want"}


class CategoryCreateIn(BaseModel):
    name: str
    parent_id: Optional[int] = None
    spending_type: Optional[str] = None


@app.post("/categories", status_code=201, dependencies=[Depends(require_user)])
def create_category(body: CategoryCreateIn):
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="name no puede estar vacío")
    if body.spending_type is not None and body.spending_type not in _SPENDING_TYPES:
        raise HTTPException(status_code=400, detail=f"spending_type debe ser uno de {sorted(_SPENDING_TYPES)}")
    conn = acquire_connection()
    try:
        categories_df = get_categories(conn)
        if body.parent_id is not None:
            _require_category(categories_df, body.parent_id)
            # Categories are strictly two levels (see CLAUDE.md's "Data model
            # notes") — get_categories()'s display_name only joins one level
            # up, so a parent that's itself a subcategory would silently
            # produce a wrong "Parent > Child" label with no error anywhere.
            # This is the only write path that ever sets parent_id.
            parent_row = categories_df[categories_df["id"] == body.parent_id].iloc[0]
            if pd.notna(parent_row["parent_id"]):
                raise HTTPException(
                    status_code=400,
                    detail=f"La categoría {body.parent_id} ya es una subcategoría — solo se permiten dos niveles.",
                )
        # add_category is create-OR-FETCH-by-name (ON CONFLICT DO UPDATE SET
        # name = EXCLUDED.name, a no-op just to make RETURNING id fire) — same
        # shape as add_account/POST /accounts: re-posting an existing name
        # returns 201 with the existing row's id and does NOT overwrite its
        # parent_id/spending_type.
        new_id = add_category(conn, name, parent_id=body.parent_id, spending_type=body.spending_type)
        result_df = get_categories(conn)
        return _records(result_df[result_df["id"] == new_id])[0]
    finally:
        release_connection(conn)


@app.get("/account_balances", dependencies=[Depends(require_api_key_or_user)])
def account_balances(exclude_net_worth: bool = False, include_archived: bool = False):
    conn = acquire_connection()
    try:
        df = get_account_balances(conn, include_archived=include_archived, exclude_net_worth=exclude_net_worth)
        return _records(df)
    finally:
        release_connection(conn)


@app.get("/budget_status", dependencies=[Depends(require_api_key_or_user)])
def budget_status():
    conn = acquire_connection()
    try:
        df = spend_vs_budget_current_month(conn)
        return _records(df)
    finally:
        release_connection(conn)


@app.get("/spend_by_category", dependencies=[Depends(require_api_key_or_user)])
def spend_by_category_endpoint(
    currency: Optional[str] = None, date_from: Optional[str] = None, date_to: Optional[str] = None
):
    conn = acquire_connection()
    try:
        df = spend_by_category(conn, currency=currency, date_from=date_from, date_to=date_to)
        return _records(df)
    finally:
        release_connection(conn)


@app.get("/monthly_totals", dependencies=[Depends(require_api_key_or_user)])
def monthly_totals_endpoint(currency: Optional[str] = None):
    conn = acquire_connection()
    try:
        df = monthly_totals(conn, currency=currency)
        return _records(df)
    finally:
        release_connection(conn)


# ---------------------------------------------------------------------------
# Transaction CRUD — the direct write path for the browser/mobile client.
# Unlike the staging endpoints below (bot-only, commit via /pending/confirm),
# these write straight to the ledger, gated by require_user (Supabase JWT)
# rather than the bot's X-API-Key. This is the first slice of what the
# roadmap's Phase 3 calls the biggest structural gap: before this, nothing —
# not the API, not db/queries.py — could list, edit, or delete a transaction.
# ---------------------------------------------------------------------------

class TransactionCreateIn(BaseModel):
    account_id: int
    category_id: int
    type: str  # 'expense' | 'income'
    payment_type: str  # 'cash' | 'credit_card' | 'transfer'
    # A magnitude, not a signed delta — direction comes entirely from `type`.
    # account_balances and every spend/category aggregate assume this is
    # never negative; a negative "expense" would silently increase the
    # balance and deflate a category's spend total instead of erroring.
    amount: float = Field(gt=0)
    date: str  # ISO date or datetime
    note: Optional[str] = None
    payee: Optional[str] = None
    labels: Optional[str] = None


class TransactionUpdateIn(BaseModel):
    account_id: Optional[int] = None
    category_id: Optional[int] = None
    type: Optional[str] = None
    payment_type: Optional[str] = None
    amount: Optional[float] = Field(default=None, gt=0)
    date: Optional[str] = None
    note: Optional[str] = None
    payee: Optional[str] = None
    labels: Optional[str] = None


def _require_account(accounts_df, account_id: int):
    if accounts_df[accounts_df["id"] == account_id].empty:
        raise HTTPException(status_code=400, detail=f"No existe la cuenta {account_id}")


def _require_category(categories_df, category_id: int):
    if categories_df[categories_df["id"] == category_id].empty:
        raise HTTPException(status_code=400, detail=f"No existe la categoría {category_id}")


def _coerce_bool_field(fields: dict, key: str) -> None:
    """Mutates `fields` in place: bool -> 0/1 for an integer boolean-flag
    column (is_active on loans/investment_policies, is_archived on
    accounts). Rejects an explicit null rather than silently coercing it to
    False — `model_dump(exclude_unset=True)` keeps a key whose value is
    `None` when the client sent e.g. `"is_active": null` (as opposed to
    omitting the field entirely), and `1 if None else 0` would otherwise
    flip the row into the false state instead of rejecting the request."""
    if key in fields:
        if fields[key] is None:
            raise HTTPException(status_code=400, detail=f"{key} no puede ser null")
        fields[key] = 1 if fields[key] else 0


def _reject_null(fields: dict, *keys: str) -> None:
    """Rejects an explicit null on NOT-NULL columns. Same root cause as
    _coerce_bool_field: model_dump(exclude_unset=True) keeps a key set to
    None when the client sent it explicitly. Without this, None reaches
    `UPDATE ... SET col = NULL` and Postgres raises an uncaught NOT-NULL
    violation — a raw 500 on a write path — instead of a clean 400."""
    nulled = [k for k in keys if k in fields and fields[k] is None]
    if nulled:
        raise HTTPException(status_code=400, detail=f"{', '.join(nulled)} no puede ser null")


@app.get("/transactions", dependencies=[Depends(require_api_key_or_user)])
def list_transactions(
    account_id: Optional[list[int]] = Query(None), category_id: Optional[int] = None,
    date_from: Optional[str] = None, date_to: Optional[str] = None,
    limit: Optional[int] = Query(None, ge=1), offset: Optional[int] = Query(None, ge=0),
    labels: Optional[list[str]] = Query(None), needs_review: Optional[bool] = None,
):
    """account_id and labels may repeat (?account_id=1&account_id=2) and match any."""
    conn = acquire_connection()
    try:
        df = get_transactions(
            conn, account_id=account_id or None, category_id=category_id,
            date_from=date_from, date_to=date_to, limit=limit, offset=offset,
            labels=labels or None, needs_review=needs_review,
        )
        return _records(df)
    finally:
        release_connection(conn)


@app.get("/transactions/{transaction_id}", dependencies=[Depends(require_api_key_or_user)])
def get_transaction_endpoint(transaction_id: int):
    conn = acquire_connection()
    try:
        row = get_transaction(conn, transaction_id)
        if row is None:
            raise HTTPException(status_code=404, detail=f"No existe la transacción {transaction_id}")
        return row
    finally:
        release_connection(conn)


@app.post("/transactions", status_code=201, dependencies=[Depends(require_user)])
def create_transaction(body: TransactionCreateIn):
    if body.type not in ("expense", "income"):
        raise HTTPException(status_code=400, detail="type debe ser 'expense' o 'income'")
    if body.payment_type not in ("cash", "credit_card", "transfer"):
        raise HTTPException(status_code=400, detail="payment_type debe ser 'cash', 'credit_card' o 'transfer'")
    conn = acquire_connection()
    try:
        _require_account(get_accounts(conn), body.account_id)
        _require_category(get_categories(conn), body.category_id)
        new_id = add_transaction(
            conn, body.account_id, body.category_id, body.type, body.payment_type,
            body.amount, body.date, note=body.note, payee=body.payee, labels=body.labels, source="manual",
        )
        return get_transaction(conn, new_id)
    finally:
        release_connection(conn)


@app.patch("/transactions/{transaction_id}", dependencies=[Depends(require_user)])
def update_transaction_endpoint(transaction_id: int, body: TransactionUpdateIn):
    fields = body.model_dump(exclude_unset=True)
    if "type" in fields and fields["type"] not in ("expense", "income"):
        raise HTTPException(status_code=400, detail="type debe ser 'expense' o 'income'")
    if "payment_type" in fields and fields["payment_type"] not in ("cash", "credit_card", "transfer"):
        raise HTTPException(status_code=400, detail="payment_type debe ser 'cash', 'credit_card' o 'transfer'")
    _reject_null(fields, "amount", "date")
    conn = acquire_connection()
    try:
        if get_transaction(conn, transaction_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe la transacción {transaction_id}")
        if "account_id" in fields:
            _require_account(get_accounts(conn), fields["account_id"])
        if "category_id" in fields:
            _require_category(get_categories(conn), fields["category_id"])
        if fields:
            update_transaction(conn, transaction_id, **fields)
        return get_transaction(conn, transaction_id)
    finally:
        release_connection(conn)


@app.delete("/transactions/{transaction_id}", status_code=204, dependencies=[Depends(require_user)])
def delete_transaction_endpoint(transaction_id: int):
    conn = acquire_connection()
    try:
        if get_transaction(conn, transaction_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe la transacción {transaction_id}")
        delete_transaction(conn, transaction_id)
    finally:
        release_connection(conn)


# ---------------------------------------------------------------------------
# Transfer CRUD — same shape and same reasoning as the transaction CRUD above.
# ---------------------------------------------------------------------------

class TransferCreateIn(BaseModel):
    from_account_id: int
    to_account_id: int
    # Magnitudes, not signed deltas — same reasoning as TransactionCreateIn.amount.
    from_amount: float = Field(gt=0)
    to_amount: float = Field(gt=0)
    date: str
    note: Optional[str] = None


class TransferUpdateIn(BaseModel):
    from_account_id: Optional[int] = None
    to_account_id: Optional[int] = None
    from_amount: Optional[float] = Field(default=None, gt=0)
    to_amount: Optional[float] = Field(default=None, gt=0)
    date: Optional[str] = None
    note: Optional[str] = None


@app.get("/transfers", dependencies=[Depends(require_api_key_or_user)])
def list_transfers(
    limit: Optional[int] = Query(None, ge=1), offset: Optional[int] = Query(None, ge=0),
    account_id: Optional[list[int]] = Query(None),
    date_from: Optional[str] = None, date_to: Optional[str] = None,
):
    """account_id may repeat and matches either side of the transfer."""
    conn = acquire_connection()
    try:
        df = get_transfers(
            conn, limit=limit, offset=offset, account_ids=account_id or None,
            date_from=date_from, date_to=date_to,
        )
        return _records(df)
    finally:
        release_connection(conn)


@app.get("/transfers/{transfer_id}", dependencies=[Depends(require_api_key_or_user)])
def get_transfer_endpoint(transfer_id: int):
    conn = acquire_connection()
    try:
        row = get_transfer(conn, transfer_id)
        if row is None:
            raise HTTPException(status_code=404, detail=f"No existe la transferencia {transfer_id}")
        return row
    finally:
        release_connection(conn)


@app.post("/transfers", status_code=201, dependencies=[Depends(require_user)])
def create_transfer(body: TransferCreateIn):
    conn = acquire_connection()
    try:
        accounts_df = get_accounts(conn)
        _require_account(accounts_df, body.from_account_id)
        _require_account(accounts_df, body.to_account_id)
        new_id = add_transfer(
            conn, body.from_account_id, body.to_account_id,
            body.from_amount, body.to_amount, body.date, note=body.note, source="manual",
        )
        return get_transfer(conn, new_id)
    finally:
        release_connection(conn)


@app.patch("/transfers/{transfer_id}", dependencies=[Depends(require_user)])
def update_transfer_endpoint(transfer_id: int, body: TransferUpdateIn):
    fields = body.model_dump(exclude_unset=True)
    _reject_null(fields, "from_amount", "to_amount", "date")
    conn = acquire_connection()
    try:
        if get_transfer(conn, transfer_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe la transferencia {transfer_id}")
        accounts_df = get_accounts(conn)
        if "from_account_id" in fields:
            _require_account(accounts_df, fields["from_account_id"])
        if "to_account_id" in fields:
            _require_account(accounts_df, fields["to_account_id"])
        if fields:
            update_transfer(conn, transfer_id, **fields)
        return get_transfer(conn, transfer_id)
    finally:
        release_connection(conn)


@app.delete("/transfers/{transfer_id}", status_code=204, dependencies=[Depends(require_user)])
def delete_transfer_endpoint(transfer_id: int):
    conn = acquire_connection()
    try:
        if get_transfer(conn, transfer_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe la transferencia {transfer_id}")
        delete_transfer(conn, transfer_id)
    finally:
        release_connection(conn)


# ---------------------------------------------------------------------------
# Budgets — no PATCH here on purpose. Budgets are time-scoped and append-only
# by design (see CLAUDE.md's "Data model notes"): a change is a new row keyed
# on (category_id, currency, effective_month), not a mutation of an old one.
# POST is an upsert on that key, matching upsert_budget/app_pages/presupuestos.py.
# ---------------------------------------------------------------------------

class BudgetUpsertIn(BaseModel):
    category_id: int
    currency: str
    monthly_amount: float
    effective_month: Optional[str] = None  # 'YYYY-MM', defaults to the current month


@app.get("/budgets", dependencies=[Depends(require_api_key_or_user)])
def list_budgets():
    conn = acquire_connection()
    try:
        df = get_budgets(conn)
        return _records(df)
    finally:
        release_connection(conn)


@app.get("/budgets/effective", dependencies=[Depends(require_api_key_or_user)])
def effective_budgets(month: Optional[str] = None):
    conn = acquire_connection()
    try:
        df = get_effective_budgets(conn, month or home_month())
        return _records(df)
    finally:
        release_connection(conn)


@app.post("/budgets", status_code=201, dependencies=[Depends(require_user)])
def create_or_update_budget(body: BudgetUpsertIn):
    conn = acquire_connection()
    try:
        _require_category(get_categories(conn), body.category_id)
        new_id = upsert_budget(
            conn, body.category_id, body.currency, body.monthly_amount,
            effective_month=body.effective_month,
        )
        return get_budget(conn, new_id)
    finally:
        release_connection(conn)


@app.delete("/budgets/{budget_id}", status_code=204, dependencies=[Depends(require_user)])
def delete_budget_endpoint(budget_id: int):
    conn = acquire_connection()
    try:
        if get_budget(conn, budget_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe el presupuesto {budget_id}")
        delete_budget(conn, budget_id)
    finally:
        release_connection(conn)


# ---------------------------------------------------------------------------
# Loans (Deudas) — the amortization schedule (loan_amortization_status) is
# computed on the fly, not stored, so every read attaches it under "status"
# rather than requiring a second request.
# ---------------------------------------------------------------------------

# Shared by every model whose date field feeds a `_parse_iso_date`-style
# computation downstream (loan_amortization_status, policy_status): an
# unparseable date saves fine at write time but raises on every later read
# that recomputes status for the parent row (loan/policy) — not just the bad
# field, the whole row, since those functions parse it unconditionally.
def _validate_iso_date_str(v: Optional[str]) -> Optional[str]:
    if v is None:
        return v
    try:
        dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        raise ValueError("debe ser una fecha ISO-8601 válida")
    return v


class LoanCreateIn(BaseModel):
    name: str
    currency: str
    principal: float
    monthly_rate: float = Field(ge=0)
    # loan_amortization_status divides by term_months (both branches) — a
    # zero or negative value would ZeroDivisionError every subsequent GET
    # /loans, not just this row, since the list endpoint computes status for
    # every loan. The Streamlit form enforces min_value=1; this is the same
    # guard for the write path that bypasses it.
    term_months: int = Field(gt=0)
    monthly_insurance: float = Field(default=0.0, ge=0)
    start_date: str
    note: Optional[str] = None

    @field_validator("start_date")
    @classmethod
    def _validate_start_date(cls, v: str) -> str:
        return _validate_iso_date_str(v)


class LoanUpdateIn(BaseModel):
    name: Optional[str] = None
    currency: Optional[str] = None
    principal: Optional[float] = None
    monthly_rate: Optional[float] = Field(default=None, ge=0)
    term_months: Optional[int] = Field(default=None, gt=0)
    monthly_insurance: Optional[float] = Field(default=None, ge=0)
    start_date: Optional[str] = None
    note: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator("start_date")
    @classmethod
    def _validate_start_date(cls, v: Optional[str]) -> Optional[str]:
        return _validate_iso_date_str(v)


def _loan_with_status(row: dict) -> dict:
    row = dict(row)
    row["status"] = loan_amortization_status(
        row["principal"], row["monthly_rate"], row["term_months"],
        row["monthly_insurance"], row["start_date"],
    )
    return row


@app.get("/loans", dependencies=[Depends(require_api_key_or_user)])
def list_loans(include_archived: bool = False):
    conn = acquire_connection()
    try:
        df = get_loans(conn, include_archived=include_archived)
        return [_loan_with_status(r) for r in _records(df)]
    finally:
        release_connection(conn)


@app.get("/loans/{loan_id}", dependencies=[Depends(require_api_key_or_user)])
def get_loan_endpoint(loan_id: int):
    conn = acquire_connection()
    try:
        row = get_loan(conn, loan_id)
        if row is None:
            raise HTTPException(status_code=404, detail=f"No existe el préstamo {loan_id}")
        return _loan_with_status(row)
    finally:
        release_connection(conn)


@app.post("/loans", status_code=201, dependencies=[Depends(require_user)])
def create_loan(body: LoanCreateIn):
    conn = acquire_connection()
    try:
        new_id = add_loan(
            conn, body.name, body.currency, body.principal, body.monthly_rate,
            body.term_months, body.monthly_insurance, body.start_date, note=body.note,
        )
        return _loan_with_status(get_loan(conn, new_id))
    finally:
        release_connection(conn)


@app.patch("/loans/{loan_id}", dependencies=[Depends(require_user)])
def update_loan_endpoint(loan_id: int, body: LoanUpdateIn):
    fields = body.model_dump(exclude_unset=True)
    _coerce_bool_field(fields, "is_active")
    conn = acquire_connection()
    try:
        if get_loan(conn, loan_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe el préstamo {loan_id}")
        if fields:
            update_loan(conn, loan_id, **fields)
        return _loan_with_status(get_loan(conn, loan_id))
    finally:
        release_connection(conn)


@app.delete("/loans/{loan_id}", status_code=204, dependencies=[Depends(require_user)])
def delete_loan_endpoint(loan_id: int):
    conn = acquire_connection()
    try:
        if get_loan(conn, loan_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe el préstamo {loan_id}")
        delete_loan(conn, loan_id)
    finally:
        release_connection(conn)


# ---------------------------------------------------------------------------
# Investment policies (Inversiones) — three tables: the policy itself, its
# payment history, and dated value readings (actual/projected). No hard
# delete for the policy (only is_active, same as loans' soft-archive half) —
# payments/values carry a FK to it. `policy_status` (like
# loan_amortization_status) is a pure function computed on the fly; unlike
# loans it needs two extra queries (payments + values), so it's only attached
# on the single-item GET, not the list, to avoid an N+1 on every list call.
# ---------------------------------------------------------------------------

class PolicyCreateIn(BaseModel):
    name: str
    currency: str
    start_date: str
    provider: Optional[str] = None
    policy_number: Optional[str] = None
    maturity_date: Optional[str] = None
    monthly_premium: float = 0.0
    expected_payout: Optional[float] = None
    category_id: Optional[int] = None
    note: Optional[str] = None

    # policy_status() parses both dates on every GET of this policy (and
    # every payment/value POST on it re-triggers that same read) — same
    # failure mode _validate_iso_date_str already guards against for loans.
    @field_validator("start_date", "maturity_date")
    @classmethod
    def _validate_dates(cls, v: Optional[str]) -> Optional[str]:
        return _validate_iso_date_str(v)


class PolicyUpdateIn(BaseModel):
    name: Optional[str] = None
    provider: Optional[str] = None
    policy_number: Optional[str] = None
    currency: Optional[str] = None
    start_date: Optional[str] = None
    maturity_date: Optional[str] = None
    monthly_premium: Optional[float] = None
    expected_payout: Optional[float] = None
    category_id: Optional[int] = None
    note: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator("start_date", "maturity_date")
    @classmethod
    def _validate_dates(cls, v: Optional[str]) -> Optional[str]:
        return _validate_iso_date_str(v)


class PolicyPaymentIn(BaseModel):
    payment_date: str
    amount: float
    note: Optional[str] = None

    # policy_status() parses every payment's date on every GET of the parent
    # policy — a bad payment_date takes down that policy's status read for
    # every field/value on it, not just this payment.
    @field_validator("payment_date")
    @classmethod
    def _validate_payment_date(cls, v: str) -> str:
        return _validate_iso_date_str(v)


class PolicyValueIn(BaseModel):
    as_of_date: str
    kind: str  # 'actual' | 'projected' | 'projected_min' | 'projected_max'
    value: float
    projected_contributions: Optional[float] = None
    note: Optional[str] = None

    @field_validator("as_of_date")
    @classmethod
    def _validate_as_of_date(cls, v: str) -> str:
        return _validate_iso_date_str(v)


_POLICY_VALUE_KINDS = {"actual", "projected", "projected_min", "projected_max"}


def _policy_with_status(conn, row: dict) -> dict:
    row = dict(row)
    payments_df = get_policy_payments(conn, row["id"])
    values_df = get_policy_values(conn, row["id"])
    row["status"] = policy_status(
        payments_df, values_df, row["monthly_premium"], row["start_date"], row["maturity_date"],
    )
    return row


@app.get("/investment_policies", dependencies=[Depends(require_api_key_or_user)])
def list_investment_policies(include_archived: bool = False):
    conn = acquire_connection()
    try:
        df = get_investment_policies(conn, include_archived=include_archived)
        return _records(df)
    finally:
        release_connection(conn)


@app.get("/investment_policies/{policy_id}", dependencies=[Depends(require_api_key_or_user)])
def get_investment_policy_endpoint(policy_id: int):
    conn = acquire_connection()
    try:
        row = get_investment_policy(conn, policy_id)
        if row is None:
            raise HTTPException(status_code=404, detail=f"No existe la póliza {policy_id}")
        return _policy_with_status(conn, row)
    finally:
        release_connection(conn)


@app.post("/investment_policies", status_code=201, dependencies=[Depends(require_user)])
def create_investment_policy(body: PolicyCreateIn):
    conn = acquire_connection()
    try:
        if body.category_id is not None:
            _require_category(get_categories(conn), body.category_id)
        new_id = add_investment_policy(
            conn, body.name, body.currency, body.start_date, provider=body.provider,
            policy_number=body.policy_number, maturity_date=body.maturity_date,
            monthly_premium=body.monthly_premium, expected_payout=body.expected_payout,
            category_id=body.category_id, note=body.note,
        )
        return _policy_with_status(conn, get_investment_policy(conn, new_id))
    finally:
        release_connection(conn)


@app.patch("/investment_policies/{policy_id}", dependencies=[Depends(require_user)])
def update_investment_policy_endpoint(policy_id: int, body: PolicyUpdateIn):
    fields = body.model_dump(exclude_unset=True)
    _coerce_bool_field(fields, "is_active")
    conn = acquire_connection()
    try:
        if get_investment_policy(conn, policy_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe la póliza {policy_id}")
        if "category_id" in fields and fields["category_id"] is not None:
            _require_category(get_categories(conn), fields["category_id"])
        if fields:
            update_investment_policy(conn, policy_id, **fields)
        return _policy_with_status(conn, get_investment_policy(conn, policy_id))
    finally:
        release_connection(conn)


@app.get("/investment_policies/{policy_id}/payments", dependencies=[Depends(require_api_key_or_user)])
def list_policy_payments(policy_id: int):
    conn = acquire_connection()
    try:
        if get_investment_policy(conn, policy_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe la póliza {policy_id}")
        return _records(get_policy_payments(conn, policy_id))
    finally:
        release_connection(conn)


@app.post("/investment_policies/{policy_id}/payments", status_code=201, dependencies=[Depends(require_user)])
def create_policy_payment(policy_id: int, body: PolicyPaymentIn):
    conn = acquire_connection()
    try:
        if get_investment_policy(conn, policy_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe la póliza {policy_id}")
        new_id = add_policy_payment(
            conn, policy_id, body.payment_date, body.amount, source="manual", note=body.note,
        )
        if new_id is None:
            raise HTTPException(
                status_code=409,
                detail="Ya existe un pago con esa fecha y monto para esta póliza.",
            )
        return get_policy_payment(conn, new_id)
    finally:
        release_connection(conn)


# app_pages/inversiones.py has always had an "importar del ledger" button
# calling this — the API grew CRUD for payments/values but never exposed the
# sync itself, so the mobile client had no way to do it. Closing that gap now
# rather than shipping a page that's missing a button the owner already uses.
@app.post(
    "/investment_policies/{policy_id}/payments/sync_from_ledger",
    dependencies=[Depends(require_user)],
)
def sync_policy_payments_endpoint(policy_id: int):
    conn = acquire_connection()
    try:
        if get_investment_policy(conn, policy_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe la póliza {policy_id}")
        imported = sync_policy_payments_from_ledger(conn, policy_id)
        return {"imported": imported}
    finally:
        release_connection(conn)


@app.delete(
    "/investment_policies/{policy_id}/payments/{payment_id}",
    status_code=204, dependencies=[Depends(require_user)],
)
def delete_policy_payment_endpoint(policy_id: int, payment_id: int):
    conn = acquire_connection()
    try:
        payment = get_policy_payment(conn, payment_id)
        if payment is None or payment["policy_id"] != policy_id:
            raise HTTPException(status_code=404, detail=f"No existe el pago {payment_id} en la póliza {policy_id}")
        delete_policy_payment(conn, payment_id)
    finally:
        release_connection(conn)


@app.get("/investment_policies/{policy_id}/values", dependencies=[Depends(require_api_key_or_user)])
def list_policy_values(policy_id: int, kind: Optional[str] = None):
    conn = acquire_connection()
    try:
        if get_investment_policy(conn, policy_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe la póliza {policy_id}")
        return _records(get_policy_values(conn, policy_id, kind=kind))
    finally:
        release_connection(conn)


@app.post("/investment_policies/{policy_id}/values", status_code=201, dependencies=[Depends(require_user)])
def create_policy_value(policy_id: int, body: PolicyValueIn):
    if body.kind not in _POLICY_VALUE_KINDS:
        raise HTTPException(status_code=400, detail=f"kind debe ser uno de {sorted(_POLICY_VALUE_KINDS)}")
    conn = acquire_connection()
    try:
        if get_investment_policy(conn, policy_id) is None:
            raise HTTPException(status_code=404, detail=f"No existe la póliza {policy_id}")
        new_id = add_policy_value(
            conn, policy_id, body.as_of_date, body.kind, body.value,
            projected_contributions=body.projected_contributions, note=body.note,
        )
        return get_policy_value(conn, new_id)
    finally:
        release_connection(conn)


@app.delete(
    "/investment_policies/{policy_id}/values/{value_id}",
    status_code=204, dependencies=[Depends(require_user)],
)
def delete_policy_value_endpoint(policy_id: int, value_id: int):
    conn = acquire_connection()
    try:
        value = get_policy_value(conn, value_id)
        if value is None or value["policy_id"] != policy_id:
            raise HTTPException(status_code=404, detail=f"No existe el valor {value_id} en la póliza {policy_id}")
        delete_policy_value(conn, value_id)
    finally:
        release_connection(conn)


# ---------------------------------------------------------------------------
# Household (Gastos Hogar) — read-only. Writes already go through
# POST /transactions with labels="shared-couple" (the CRUD added earlier);
# there's no separate household entity to create/edit/delete, just these two
# aggregate views over the shared-tagged transactions.
# ---------------------------------------------------------------------------

def _require_known_currency(accounts_df, currency: str):
    """household_balance/shared_household_spend_by_category aggregate with a
    plain SUM, so an unrecognized currency doesn't error — it just matches
    zero rows and comes back as a confident-looking zeroed result (for
    household_balance specifically: {"owed_amount": 0, "owed_by_role": None, ...},
    indistinguishable from a genuinely settled household). Validating against
    the currencies actually in use — not a hardcoded list — keeps this
    correct for any clone of this repo with its own currency set, not just
    COP/EUR/USD/MXN/PEN."""
    known = set(accounts_df["currency"].unique())
    if currency not in known:
        raise HTTPException(
            status_code=400,
            detail=f"'{currency}' no es una moneda en uso en ninguna cuenta. Monedas conocidas: {sorted(known)}",
        )


@app.get("/household/config", dependencies=[Depends(require_api_key_or_user)])
def household_config_endpoint():
    """Household (shared expenses) configuration as stored in the DB: member
    names, the partner's ledger accounts per currency and each currency's
    settlement-tracking start. The single source for any client that used to
    hard-code these (the frontend still does — see CLAUDE.md)."""
    conn = acquire_connection()
    try:
        owner, partner = household_member_names(conn)
        ledger = household_ledger_accounts(conn)
        return {
            "owner_name": owner,
            "partner_name": partner,
            "base_currency": household_setting(conn, "base_currency"),
            "ledger_accounts": ledger,
            "tracking_start": {
                cur: household_tracking_start(conn, cur)
                for cur in sorted(set(ledger) | {r["currency"] for r in conn.execute(
                    "SELECT DISTINCT currency FROM household_settlements").fetchall()})
            },
        }
    finally:
        release_connection(conn)


def _household_alert_texts(crossings) -> list:
    out = []
    for c in crossings:
        spent, limit = fmt_amount(c["spent"], c["currency"]), fmt_amount(c["monthly_amount"], c["currency"])
        pct = c["pct"] * 100
        if c["level"] == "over":
            out.append(f"⚠️ Se pasaron del presupuesto del hogar en {c['category']}: {spent} de {limit} ({pct:.0f}%).")
        else:
            out.append(f"👀 Van acercándose al presupuesto del hogar en {c['category']}: {spent} de {limit} ({pct:.0f}%).")
    return out


class HouseholdBudgetIn(BaseModel):
    category_id: int
    currency: str
    monthly_amount: float = Field(ge=0)


@app.get("/household/budget_status", dependencies=[Depends(require_api_key_or_user)])
def household_budget_status(month: Optional[str] = None):
    """Household budget vs the couple's full shared spend this month, per
    category and currency (never summed across currencies)."""
    conn = acquire_connection()
    try:
        return _records(household_spend_vs_budget(conn, month))
    finally:
        release_connection(conn)


@app.post("/household/budgets", status_code=201, dependencies=[Depends(require_user)])
def set_household_budget(body: HouseholdBudgetIn):
    conn = acquire_connection()
    try:
        row_id = upsert_household_budget(conn, body.category_id, body.currency.upper(), body.monthly_amount)
        return {"id": row_id}
    finally:
        release_connection(conn)


@app.delete("/household/budgets", status_code=204, dependencies=[Depends(require_user)])
def remove_household_budget(category_id: int, currency: str):
    conn = acquire_connection()
    try:
        delete_household_budget(conn, category_id, currency.upper())
    finally:
        release_connection(conn)


@app.get("/household/balance", dependencies=[Depends(require_api_key_or_user)])
def household_balance_endpoint(
    currency: str, date_from: Optional[str] = None, date_to: Optional[str] = None,
):
    conn = acquire_connection()
    try:
        _require_known_currency(get_accounts(conn, include_archived=True), currency)
        return household_balance(conn, currency, date_from=date_from, date_to=date_to)
    finally:
        release_connection(conn)


@app.get("/household/spend_by_category", dependencies=[Depends(require_api_key_or_user)])
def household_spend_by_category_endpoint(
    currency: str, date_from: Optional[str] = None, date_to: Optional[str] = None,
):
    conn = acquire_connection()
    try:
        _require_known_currency(get_accounts(conn, include_archived=True), currency)
        df = shared_household_spend_by_category(conn, currency, date_from=date_from, date_to=date_to)
        return _records(df)
    finally:
        release_connection(conn)


# ---------------------------------------------------------------------------
# Staging endpoints — the agent appends movements here; nothing hits the
# ledger until POST /pending/confirm (a Telegram button or the exact word
# "confirma", never an LLM decision).
# ---------------------------------------------------------------------------

def _clean_category(name: Optional[str]) -> Optional[str]:
    """Category names reach the staging endpoints from an LLM or from text
    lifted out of an HTML email, and sometimes arrive HTML-escaped
    ("Rent, mortgage &amp; property tax"). The escaped spelling used to become
    a brand-new top-level category instead of matching the real one."""
    return html.unescape(name).strip() if name else name


def _validate_staged_date(v: Optional[str]) -> Optional[str]:
    """Staged dates are a bare YYYY-MM-DD: _movement_date appends the time, and
    find_similar_transactions casts the result to timestamptz. Anything else
    used to surface as a database error (or, for transfers, get stored as an
    unparseable date) — reject it here so the agent gets a clear message."""
    if v is None:
        return v
    try:
        dt.datetime.strptime(v, "%Y-%m-%d")
    except (ValueError, TypeError):
        raise ValueError("date debe tener el formato YYYY-MM-DD")
    return v


class TransactionIn(BaseModel):
    chat_id: str
    type: str  # 'expense' | 'income'
    account: str
    category: str
    # A magnitude — same invariant as TransactionCreateIn.amount.
    amount: float = Field(gt=0)
    payee: Optional[str] = None
    note: Optional[str] = None
    date: Optional[str] = None  # YYYY-MM-DD
    # Only meaningful in the partner's chat: whether they say this
    # specific expense is already squared with the owner directly (e.g. "ya
    # se lo pagué"), vs. the default of feeding the running household
    # balance. See LABEL_SHARED_COUPLE_SETTLED in db/queries.py.
    settled_directly: Optional[bool] = False
    # Only meaningful in the owner's chat: tags the expense `shared-couple`
    # (50/50 with the partner) on the owner's real account. The partner's chat gets that
    # label forced server-side regardless. settled_directly applies on top.
    shared_couple: Optional[bool] = False
    # The category must already exist unless the agent explicitly proposes a
    # new one (see _resolve_category). Parent = an existing top-level category.
    new_category: Optional[bool] = False
    new_category_parent: Optional[str] = None

    _clean = field_validator("category")(_clean_category)
    _check_date = field_validator("date")(_validate_staged_date)


class TransferIn(BaseModel):
    chat_id: str
    from_account: str
    to_account: str
    from_amount: float = Field(gt=0)
    to_amount: float = Field(gt=0)
    note: Optional[str] = None
    date: Optional[str] = None

    _check_date = field_validator("date")(_validate_staged_date)


_TRANSACTION_FIELDS = ("type", "account", "category", "amount", "payee", "settled_directly", "shared_couple")
_TRANSFER_FIELDS = ("from_account", "to_account", "from_amount", "to_amount")


class CorrectIn(BaseModel):
    chat_id: str
    item_number: int
    action: str  # 'ignore' | 'correct' | 'no_change'
    # Expense/income items
    type: Optional[str] = None
    account: Optional[str] = None
    category: Optional[str] = None
    amount: Optional[float] = Field(default=None, gt=0)
    payee: Optional[str] = None
    settled_directly: Optional[bool] = None  # see TransactionIn
    shared_couple: Optional[bool] = None  # see TransactionIn
    new_category: Optional[bool] = None  # see TransactionIn
    new_category_parent: Optional[str] = None
    # Transfer items — these could not be corrected at all before.
    from_account: Optional[str] = None
    to_account: Optional[str] = None
    from_amount: Optional[float] = Field(default=None, gt=0)
    to_amount: Optional[float] = Field(default=None, gt=0)
    # Either kind
    note: Optional[str] = None
    date: Optional[str] = None  # YYYY-MM-DD

    _clean = field_validator("category")(_clean_category)
    _check_date = field_validator("date")(_validate_staged_date)


class ChatIn(BaseModel):
    chat_id: str
    # The draft fingerprint the Telegram button was sent with. When given and
    # the draft has changed since, nothing is saved (see _batch_version).
    version: Optional[str] = None


class EmailResolveIn(BaseModel):
    chat_id: str
    action: str  # 'confirm' | 'correct' | 'ignore'
    category: Optional[str] = None
    note: Optional[str] = None
    new_category: Optional[bool] = False  # see TransactionIn
    new_category_parent: Optional[str] = None

    _clean = field_validator("category")(_clean_category)


@app.post("/pending/transaction", dependencies=[Depends(require_api_key)])
def stage_transaction(body: TransactionIn):
    conn = acquire_connection()
    try:
        accounts_df = get_accounts(conn)
        type_ = body.type
        account = body.account
        # Server-side partner forcing: everything from the partner's chat is a
        # shared household expense against a virtual account, no matter what
        # the agent inferred for account — except the *currency* of that
        # inferred value, which we still honor: the agent has no real partner
        # accounts to pick from, so it's told to put the currency there
        # instead (e.g. "EUR") when the message names one; otherwise it
        # defaults to COP. Transfers are rejected outright below.
        if _is_partner(body.chat_id):
            account = _partner_account_for(conn, body.account)
            type_ = "expense"
        _reject_partner_account_for_owner(conn, body.chat_id, account)

        if type_ not in ("expense", "income"):
            raise HTTPException(status_code=400, detail="type debe ser 'expense' o 'income'")
        account_row = _account_row(accounts_df, account)
        if account_row is None:
            raise HTTPException(status_code=400, detail=f"No reconozco la cuenta '{account}'")
        category, new_parent, is_new = _resolve_category(
            conn, body.category, body.new_category, body.new_category_parent
        )

        shared = _is_partner(body.chat_id) or bool(body.shared_couple)
        settled = bool(body.settled_directly) if shared else False
        date = _movement_date({"date": body.date})
        existing = find_similar_transactions(conn, int(account_row["id"]), float(body.amount), date)
        alert = (
            _budget_alert_for(conn, account_row["currency"], category,
                              _budget_amount(float(body.amount), shared and not settled))
            if type_ == "expense" and not is_new else None
        )

        with pending_confirmation_lock(conn, body.chat_id):
            movements = get_pending_confirmation(conn, body.chat_id) or []
            movement = {
                "id": _next_id(movements),
                "kind": "transaction",
                "type": type_,
                "account": account,
                "category": category,
                "amount": float(body.amount),
                "payee": body.payee,
                "note": body.note,
                "date": body.date,
                "possible_duplicate": not existing.empty,
                "settled_directly": settled,
                "shared_couple": bool(body.shared_couple) and not _is_partner(body.chat_id),
            }
            if is_new:
                movement["new_category"] = True
                movement["new_category_parent"] = new_parent
            if alert:
                movement["budget_alert"] = alert
            movements.append(movement)
            set_pending_confirmation(conn, body.chat_id, movements)
        return _summary_payload(movements, accounts_df)
    finally:
        release_connection(conn)


@app.post("/pending/transfer", dependencies=[Depends(require_api_key)])
def stage_transfer(body: TransferIn):
    conn = acquire_connection()
    try:
        if _is_partner(body.chat_id):
            raise HTTPException(
                status_code=400,
                detail="Por este chat solo se registran gastos del hogar, no transferencias.",
            )
        _reject_partner_account_for_owner(conn, body.chat_id, body.from_account, body.to_account)
        accounts_df = get_accounts(conn)
        for name in (body.from_account, body.to_account):
            if _account_row(accounts_df, name) is None:
                raise HTTPException(status_code=400, detail=f"No reconozco la cuenta '{name}'")
        if body.from_account == body.to_account:
            raise HTTPException(status_code=400, detail="La cuenta de origen y la de destino son la misma.")

        with pending_confirmation_lock(conn, body.chat_id):
            movements = get_pending_confirmation(conn, body.chat_id) or []
            movement = {
                "id": _next_id(movements),
                "kind": "transfer",
                "from_account": body.from_account,
                "to_account": body.to_account,
                "from_amount": float(body.from_amount),
                "to_amount": float(body.to_amount),
                "note": body.note,
                "date": body.date,
            }
            movements.append(movement)
            set_pending_confirmation(conn, body.chat_id, movements)
        return _summary_payload(movements, accounts_df)
    finally:
        release_connection(conn)


@app.get("/pending", dependencies=[Depends(require_api_key)])
def list_pending(chat_id: str):
    conn = acquire_connection()
    try:
        movements = get_pending_confirmation(conn, chat_id) or []
        accounts_df = get_accounts(conn)
        return _summary_payload(movements, accounts_df)
    finally:
        release_connection(conn)


def _apply_correction(conn, body: CorrectIn, m: dict, accounts_df) -> dict:
    """Returns the corrected movement. Raises 400 for a correction that
    doesn't fit the item (e.g. a category on a transfer)."""
    is_partner = _is_partner(body.chat_id)
    given = {f: getattr(body, f) for f in _TRANSACTION_FIELDS + _TRANSFER_FIELDS + ("note", "date")
             if getattr(body, f) is not None}
    if body.type is not None and body.type not in ("expense", "income"):
        raise HTTPException(status_code=400, detail="type debe ser 'expense' o 'income'")
    if m["kind"] == "transaction" and any(f in given for f in _TRANSFER_FIELDS):
        raise HTTPException(status_code=400, detail="Ese ítem es un gasto/ingreso, no una transferencia.")
    if m["kind"] == "transfer" and any(f in given for f in _TRANSACTION_FIELDS):
        raise HTTPException(status_code=400, detail="Ese ítem es una transferencia: corrige from_account, "
                                                    "to_account, from_amount, to_amount, note o date.")
    if is_partner and any(f in given for f in _TRANSFER_FIELDS):
        raise HTTPException(status_code=400, detail="Por este chat solo se registran gastos del hogar.")
    _reject_partner_account_for_owner(conn, body.chat_id, body.account, body.from_account, body.to_account)

    m = dict(m)
    if "category" in given:
        category, new_parent, is_new = _resolve_category(
            conn, body.category, bool(body.new_category), body.new_category_parent
        )
        given["category"] = category
        m.pop("new_category", None)
        m.pop("new_category_parent", None)
        if is_new:
            m["new_category"] = True
            m["new_category_parent"] = new_parent
    m.update(given)

    # A transfer between two accounts in the same currency moves the same
    # amount on both sides: correcting one amount corrects the other.
    if m["kind"] == "transfer" and ("from_amount" in given) != ("to_amount" in given):
        from_row = _account_row(accounts_df, m.get("from_account"))
        to_row = _account_row(accounts_df, m.get("to_account"))
        if from_row is not None and to_row is not None and from_row["currency"] == to_row["currency"]:
            if "from_amount" in given:
                m["to_amount"] = m["from_amount"]
            else:
                m["from_amount"] = m["to_amount"]

    # A correction can supply what a clarify was missing — promote it back to
    # a real kind so _revalidate_movement re-checks it.
    if m["kind"] == "clarify":
        if m.get("from_account") and m.get("to_account") and m.get("from_amount") and m.get("to_amount"):
            m["kind"] = "transfer"
        elif m.get("account") and m.get("category") and m.get("amount") is not None and m.get("type"):
            m["kind"] = "transaction"
        if m["kind"] != "clarify":
            m.pop("clarification_question", None)
    m = _revalidate_movement(m, accounts_df)

    if is_partner and m["kind"] == "transaction":
        # Same currency-hint-via-account-field trick as staging (see
        # stage_transaction): only remap when this correction actually
        # touched `account` — otherwise an already-valid virtual account
        # (possibly the EUR one) stays as-is instead of being reset to COP.
        if body.account is not None:
            m["account"] = _partner_account_for(conn, body.account)
        elif m["account"] not in partner_ledger_account_names(conn):
            m["account"] = _partner_account_for(conn, "COP")
        m["type"] = "expense"
        m["kind"] = "transaction"
        m.pop("clarification_question", None)

    m.pop("budget_alert", None)
    if m["kind"] == "transaction" and m["type"] == "expense" and not m.get("new_category"):
        account_row = _account_row(accounts_df, m["account"])
        if account_row is not None:
            shared_open = (is_partner or m.get("shared_couple")) and not m.get("settled_directly")
            alert = _budget_alert_for(conn, account_row["currency"], m["category"],
                                      _budget_amount(float(m["amount"]), bool(shared_open)))
            if alert:
                m["budget_alert"] = alert
    return m


@app.post("/pending/correct", dependencies=[Depends(require_api_key)])
def correct_pending(body: CorrectIn):
    conn = acquire_connection()
    try:
        accounts_df = get_accounts(conn)
        with pending_confirmation_lock(conn, body.chat_id):
            movements = get_pending_confirmation(conn, body.chat_id) or []
            idx = body.item_number - 1
            if idx < 0 or idx >= len(movements):
                raise HTTPException(status_code=400, detail=f"No existe el ítem #{body.item_number}")

            if body.action == "ignore":
                del movements[idx]
            elif body.action == "correct":
                movements[idx] = _apply_correction(conn, body, movements[idx], accounts_df)
            elif body.action != "no_change":
                raise HTTPException(status_code=400, detail="action debe ser 'ignore', 'correct' o 'no_change'")

            if movements:
                set_pending_confirmation(conn, body.chat_id, movements)
            else:
                delete_pending_confirmation(conn, body.chat_id)
        return _summary_payload(movements, accounts_df)
    finally:
        release_connection(conn)


@app.post("/pending/confirm", dependencies=[Depends(require_api_key)])
def confirm_pending(body: ChatIn):
    """Commit the staged batch to the ledger. Called by the Telegram confirm
    button or the exact word "confirma" — never by the agent.

    The draft is claimed (read + deleted) under the chat's lock before anything
    is written, so a double tap or a retried request finds nothing left and
    can't save the batch twice. Items that can't be saved (clarify, unknown
    account or category) go back into the draft instead of being dropped."""
    conn = acquire_connection()
    try:
        accounts_df = get_accounts(conn)
        with pending_confirmation_lock(conn, body.chat_id):
            movements = get_pending_confirmation(conn, body.chat_id)
            if not movements:
                return {"saved": 0, "clarify": 0, "message": "No había nada pendiente por confirmar."}
            if body.version is not None and body.version != _batch_version(movements):
                return {"saved": 0, "clarify": 0, "stale": True, "message": STALE_BUTTON_MESSAGE}
            delete_pending_confirmation(conn, body.chat_id)

        is_partner = _is_partner(body.chat_id)
        saved = 0
        gmf_taxes_added = 0
        shared_saved = []  # (currency, category_id, amount) for household-budget alerts
        keep = []
        i = 0
        try:
            for i, m in enumerate(movements):
                if m["kind"] == "clarify":
                    keep.append(m)
                    continue
                date = _movement_date(m)
                if m["kind"] == "transaction":
                    account_row = _account_row(accounts_df, m["account"])
                    if account_row is None:
                        keep.append(_as_clarify(m, f"No reconozco la cuenta '{m['account']}' — ¿cuál es exactamente?"))
                        continue
                    category_id = _category_id_for_save(conn, m)
                    if category_id is None:
                        keep.append(_as_clarify(m, f"La categoría '{m['category']}' ya no existe — ¿cuál uso?"))
                        continue
                    labels = (
                        (LABEL_SHARED_COUPLE_SETTLED if m.get("settled_directly") else LABEL_SHARED_COUPLE)
                        if (is_partner or m.get("shared_couple")) else None
                    )
                    add_transaction(
                        conn, int(account_row["id"]), category_id, m["type"],
                        _payment_type_for(account_row), float(m["amount"]), date,
                        note=m.get("note"), payee=m.get("payee"), labels=labels, source="telegram",
                    )
                    saved += 1
                    if labels and m["type"] == "expense":
                        shared_saved.append((account_row["currency"], category_id, float(m["amount"])))
                elif m["kind"] == "transfer":
                    from_row = _account_row(accounts_df, m["from_account"])
                    to_row = _account_row(accounts_df, m["to_account"])
                    if from_row is None or to_row is None:
                        missing = m["from_account"] if from_row is None else m["to_account"]
                        keep.append(_as_clarify(m, f"No reconozco la cuenta '{missing}' — ¿cuál es exactamente?"))
                        continue
                    transfer_id = add_transfer(
                        conn, int(from_row["id"]), int(to_row["id"]),
                        float(m["from_amount"]), float(m["to_amount"]), date, note=m.get("note"), source="telegram",
                    )
                    saved += 1
                    try:
                        if maybe_add_gmf_tax(
                            conn, from_row, to_row["name"], float(m["from_amount"]), date,
                            f"transferencia a {to_row['name']}" + (f" ({m['note']})" if m.get("note") else "")
                            + f" (transfer {transfer_id})",
                        ):
                            gmf_taxes_added += 1
                    except Exception:  # noqa: BLE001 - the transfer itself is saved; don't requeue it
                        log.exception("4x1000 auto-charge failed for transfer %s", transfer_id)
        except Exception:
            # Item i and everything after it weren't written: put them back so
            # nothing is lost, while the ones already saved stay out of the
            # draft and can't be saved again on retry.
            _requeue_safely(conn, body.chat_id, keep + movements[i:])
            raise

        _requeue_safely(conn, body.chat_id, keep)
        message = f"Guardé {saved} movimiento{'s' if saved != 1 else ''} ✅."
        if gmf_taxes_added:
            message += f" (incluye {gmf_taxes_added} cargo{'s' if gmf_taxes_added != 1 else ''} de 4x1000 automático{'s' if gmf_taxes_added != 1 else ''} — superaste el tope mensual exento)"
        if keep:
            message += f" {len(keep)} quedó en el borrador porque falta aclararlo."
        household_alerts = []
        try:
            household_alerts = _household_alert_texts(household_budget_crossings(conn, shared_saved))
        except Exception:  # noqa: BLE001 - the save succeeded; a failed alert must not turn it into an error
            log.exception("household budget alert failed")
        return {"saved": saved, "clarify": len(keep), "message": message, "household_alerts": household_alerts}
    finally:
        release_connection(conn)


@app.delete("/pending", dependencies=[Depends(require_api_key)])
def cancel_pending(chat_id: str, version: Optional[str] = None):
    conn = acquire_connection()
    try:
        with pending_confirmation_lock(conn, chat_id):
            movements = get_pending_confirmation(conn, chat_id)
            if not movements:
                return {"message": "No había nada pendiente."}
            if version is not None and version != _batch_version(movements):
                return {"stale": True, "message": STALE_BUTTON_MESSAGE}
            delete_pending_confirmation(conn, chat_id)
        return {"message": "Cancelado, no guardé nada."}
    finally:
        release_connection(conn)


# ---------------------------------------------------------------------------
# Email-candidate endpoints (from reconcile-email-transactions-auto).
# ---------------------------------------------------------------------------

@app.get("/email_candidates", dependencies=[Depends(require_api_key)])
def email_candidates(chat_id: str):
    conn = acquire_connection()
    try:
        df = get_open_email_candidates(conn, chat_id)
        return _records(df)
    finally:
        release_connection(conn)


@app.post("/email_candidates/{candidate_id}/resolve", dependencies=[Depends(require_api_key)])
def resolve_email_candidate(candidate_id: int, body: EmailResolveIn):
    """Ported from the retired bot's _handle_email_candidate_reply write path."""
    conn = acquire_connection()
    try:
        candidate = get_email_candidate(conn, candidate_id)
        if candidate is None or str(candidate["chat_id"]) != str(body.chat_id):
            raise HTTPException(status_code=404, detail=f"No hay un correo pendiente #{candidate_id}")

        if body.action == "ignore":
            delete_email_candidate(conn, candidate_id)
            return {"message": f"Descarté el correo #{candidate_id}, no guardé nada."}

        raw_category = body.category or candidate.get("proposed_category")
        if not raw_category:
            raise HTTPException(
                status_code=400,
                detail=f"Todavía no sé la categoría del correo #{candidate_id} — dime cuál es.",
            )
        category, new_parent, is_new = _resolve_category(
            conn, raw_category, bool(body.new_category), body.new_category_parent
        )

        accounts_df = get_accounts(conn)
        account_row = accounts_df[accounts_df["id"] == candidate["account_id"]]
        if account_row.empty:
            raise HTTPException(status_code=400, detail=f"La cuenta del correo #{candidate_id} ya no existe.")
        account_row = account_row.iloc[0]

        category_id = _category_id_for_save(
            conn, {"category": category, "new_category": is_new, "new_category_parent": new_parent}
        )
        date = f"{candidate['date']}T12:00:00.000Z"
        add_transaction(
            conn, int(account_row["id"]), category_id, "expense", _payment_type_for(account_row),
            float(candidate["amount"]), date, note=body.note, payee=candidate.get("payee"), source="email",
        )
        delete_email_candidate(conn, candidate_id)

        amount_str = fmt_amount(float(candidate["amount"]), account_row["currency"])
        payee_str = f" en {candidate['payee']}" if candidate.get("payee") else ""
        return {"message": f"✅ Guardado correo #{candidate_id}: {amount_str}{payee_str} — {category}."}
    finally:
        release_connection(conn)


# Mounted last on purpose: api/telegram_webhook.py's tools call the endpoint
# functions defined above, so this import has to happen once they all exist.
from api.telegram_webhook import router as telegram_router  # noqa: E402

app.include_router(telegram_router)
