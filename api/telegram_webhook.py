"""BillyBot's Telegram front end: webhook + tool-using agent loop.

Replaces the n8n Cloud workflow (see docs/telegram-bot.md)
with the equivalent ~3 moving parts n8n actually contributed — a Telegram
trigger, a chat_id gate, and an agent loop — while every business rule stays
where it already was, in api/main.py and db/queries.py. Because the agent
runs in-process, its tools call those endpoint functions directly instead of
making n8n's HTTP round trip back into this same service.

Two safety properties carried over from the n8n design, unchanged:
  * chat_id is always injected server-side from the Telegram update, never
    taken from the model, so the agent can't act on another chat's state.
  * Confirm/cancel are deterministic button branches that call
    confirm_pending/cancel_pending directly — the LLM is never in the write
    path, it only ever stages.
"""
import json
import logging
import os
import re
import time
from typing import Optional

import anthropic
import httpx
from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

from db.db import acquire_connection, release_connection
from db.queries import add_chat_history, clear_chat_history, recent_chat_history

log = logging.getLogger("billybot")
# Uvicorn only configures its own loggers; without a root handler the
# info-level breadcrumbs below never reach Railway's log stream.
if not logging.getLogger().handlers:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log.setLevel(logging.INFO)
# httpx logs every request URL at INFO, and Telegram's URL embeds the bot token
# (/bot<TOKEN>/sendMessage) — with the root handler above, that wrote the token
# to Railway's logs on every reply. Warnings and errors still come through.
logging.getLogger("httpx").setLevel(logging.WARNING)

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or None
# Telegram echoes this on every webhook POST (set via setWebhook's
# secret_token). It's what makes the endpoint safe to expose publicly.
TELEGRAM_WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET") or None
ALLOWED_CHAT_IDS = {
    c.strip()
    for c in (
        os.environ.get("TELEGRAM_ALLOWED_CHAT_ID", ""),
        os.environ.get("TELEGRAM_ALLOWED_CHAT_ID_PARTNER", ""),
    )
    if c.strip()
}

MODEL = "claude-sonnet-5"
# Sonnet 5 runs adaptive thinking that counts against max_tokens — keep >=2048
# (same constraint the retired bot's parser had).
MAX_TOKENS = 2048
# Guards against a tool loop that never settles; a normal turn uses 1-3.
MAX_AGENT_STEPS = 8
NON_TEXT_REPLY = "Por ahora solo entiendo mensajes de texto ✍️ — escríbeme el gasto y lo registro."
EDITED_MESSAGE_REPLY = (
    "Vi que editaste un mensaje. No lo vuelvo a procesar para no registrarlo dos veces — "
    "si algo cambió, escríbeme la corrección (por ejemplo: \"1. el monto es 50 mil\")."
)

# Typed equivalents of the buttons, matched exactly (after lowercasing and
# dropping punctuation) and handled before the agent runs — so confirming by
# text is as deterministic as the button and the model never decides a write.
CONFIRM_WORDS = {
    "confirma", "confirmar", "confirmo", "confirmado", "confirmalo", "confírmalo",
    "confirma todo", "confirmar todo", "si confirma", "sí confirma",
}
CANCEL_WORDS = {"cancela", "cancelar", "cancelo", "cancelalo", "cancélalo", "cancela todo", "cancelar todo"}


def _command_word(text: str) -> str:
    return " ".join(re.sub(r"[^\wáéíóúñü ]", " ", text.lower()).split())

ERROR_FALLBACK_TEXT = (
    "Tuve un problemita técnico procesando tu mensaje (probable sobrecarga "
    "del modelo). Intenta de nuevo en unos segundos 🙏"
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Telegram I/O
# ---------------------------------------------------------------------------

def _telegram_call(method: str, payload: dict) -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured on the server")
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/{method}"
    resp = httpx.post(url, json=payload, timeout=20)
    if resp.status_code != 200:
        log.error("Telegram %s failed (%s): %s", method, resp.status_code, resp.text)


def _send_message(chat_id: str, text: str, version: Optional[str] = None) -> None:
    """With a draft `version`, attaches Confirm/Cancel buttons bound to it: a
    button on an older summary can then no longer act on a changed draft."""
    payload = {"chat_id": chat_id, "text": text}
    if version:
        payload["reply_markup"] = {
            "inline_keyboard": [[
                {"text": "✅ Confirmar todo", "callback_data": f"confirm:{version}"},
                {"text": "❌ Cancelar todo", "callback_data": f"cancel:{version}"},
            ]]
        }
    _telegram_call("sendMessage", payload)


def _broadcast_household_alerts(result: dict) -> None:
    """A shared expense that pushes a household budget past 80% or 100% is
    news for both partners, whoever confirmed it."""
    for text in result.get("household_alerts") or []:
        for chat_id in ALLOWED_CHAT_IDS:
            try:
                _send_message(chat_id, text)
            except Exception:  # noqa: BLE001 - one unreachable chat must not block the other
                log.exception("household alert to chat %s failed", chat_id)


def _send_pending_summary(chat_id: str) -> None:
    """Re-sends the current draft with fresh buttons, if there is one."""
    from api import main as api_main

    pending = api_main.list_pending(chat_id=chat_id)
    if pending["count"]:
        _send_message(chat_id, pending["summary"], version=pending["version"])


def _answer_callback(callback_query_id: str) -> None:
    """Stops the button's spinner; the real reply comes as a normal message."""
    _telegram_call("answerCallbackQuery", {"callback_query_id": callback_query_id})


# ---------------------------------------------------------------------------
# Agent tools — thin wrappers over api/main.py's endpoint functions. chat_id
# is bound from the update, so it is deliberately absent from every schema.
# ---------------------------------------------------------------------------

_NEW_CATEGORY_PROPS = {
    "new_category": {
        "type": "boolean",
        "description": (
            "Leave false. Set true ONLY to propose a category that does not exist yet (see the "
            "categories rule in the prompt) — otherwise an unknown category is rejected with the "
            "closest existing ones."
        ),
    },
    "new_category_parent": {
        "type": "string",
        "description": "With new_category=true: the existing top-level category it belongs under, if any.",
    },
}

TOOLS = [
    {
        "name": "list_accounts",
        "description": "Lists the existing accounts with their currency and type.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_categories",
        "description": "Lists the existing categories.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_account_balances",
        "description": (
            "Current balances per account (to answer balance/net-worth questions). "
            "Never sum across different currencies."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "exclude_net_worth": {
                    "type": "boolean",
                    "description": "Exclude accounts that are purely an accounting device (the partner's virtual ledger account).",
                }
            },
        },
    },
    {
        "name": "get_budget_status",
        "description": "Current-month budget status vs. amount spent, per category and currency.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_spend_by_category",
        "description": "Aggregated spending per category. All parameters are optional.",
        "input_schema": {
            "type": "object",
            "properties": {
                "currency": {"type": "string"},
                "date_from": {"type": "string", "description": "YYYY-MM-DD"},
                "date_to": {"type": "string", "description": "YYYY-MM-DD"},
            },
        },
    },
    {
        "name": "stage_transaction",
        "description": (
            "Stages (as a draft, pending confirmation) an expense or income. "
            "account must be the EXACT name of an account — EXCEPT if is_partner=true, "
            "where account carries the CURRENCY instead (see the is_partner rule further down "
            "in the prompt). amount is positive."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "type": {"type": "string", "enum": ["expense", "income"]},
                "account": {
                    "type": "string",
                    "description": "exact account name, or the currency ('EUR'/'COP') if is_partner=true",
                },
                "category": {"type": "string"},
                "amount": {"type": "number", "description": "positive amount"},
                "payee": {"type": "string", "description": "merchant"},
                "note": {"type": "string", "description": "purpose"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "settled_directly": {
                    "type": "boolean",
                    "description": (
                        "Only applies if is_partner=true. true if the partner says that specific expense "
                        "has ALREADY been settled directly with the owner (e.g. 'ya se lo pagué', 'ya "
                        "estamos a mano con eso', 'eso ya se lo transferí') — it does not enter the "
                        "running Gastos Hogar balance, but still counts as a couple expense. "
                        "false (default) for the normal case: expense pending to be split. "
                        "It also applies in the owner's chat, but only together with shared_couple=true."
                    ),
                },
                "shared_couple": {
                    "type": "boolean",
                    "description": (
                        "Only for the owner's chat (is_partner=false): true if the owner says it is a "
                        "couple / shared expense with the partner (e.g. 'en pareja', 'compartido', 'a medias'). "
                        "It is recorded in the owner's real account (the one they paid from) with the "
                        "shared-expense label — NEVER in the partner's virtual account."
                    ),
                },
                **_NEW_CATEGORY_PROPS,
            },
            "required": ["type", "account", "category", "amount"],
        },
    },
    {
        "name": "stage_transfer",
        "description": (
            "Stages (draft) a transfer between two of her own accounts. "
            "from_amount and to_amount may differ if there is a currency conversion."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "from_account": {"type": "string", "description": "source account (exact name)"},
                "to_account": {"type": "string", "description": "destination account (exact name)"},
                "from_amount": {"type": "number", "description": "amount leaving"},
                "to_amount": {"type": "number", "description": "amount arriving"},
                "note": {"type": "string"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
            },
            "required": ["from_account", "to_account", "from_amount", "to_amount"],
        },
    },
    {
        "name": "list_pending",
        "description": "Shows the movements currently in draft awaiting confirmation.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "correct_pending",
        "description": (
            "Corrects or discards an item of the pending draft. "
            "For action='correct', send only the fields to change. Expense/income items take "
            "type/account/category/amount/payee/settled_directly/shared_couple; transfer items take "
            "from_account/to_account/from_amount/to_amount; both take note and date. A clarify item "
            "(⚠️) becomes a real movement once you send the missing fields."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "item_number": {"type": "integer", "description": "item number (1-indexed)"},
                "action": {"type": "string", "enum": ["ignore", "correct", "no_change"]},
                "type": {"type": "string", "enum": ["expense", "income"]},
                "account": {"type": "string"},
                "category": {"type": "string"},
                "amount": {"type": "number"},
                "payee": {"type": "string"},
                "note": {"type": "string"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "settled_directly": {"type": "boolean", "description": "see stage_transaction"},
                "shared_couple": {"type": "boolean", "description": "see stage_transaction"},
                "from_account": {"type": "string", "description": "transfers: source account (exact name)"},
                "to_account": {"type": "string", "description": "transfers: destination account (exact name)"},
                "from_amount": {"type": "number", "description": "transfers: amount leaving"},
                "to_amount": {"type": "number", "description": "transfers: amount arriving"},
                **_NEW_CATEGORY_PROPS,
            },
            "required": ["item_number", "action"],
        },
    },
    {
        "name": "list_email_candidates",
        "description": "Lists the bank emails pending confirmation for this chat.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "resolve_email_candidate",
        "description": "Resolves a pending bank email by its id.",
        "input_schema": {
            "type": "object",
            "properties": {
                "candidate_id": {"type": "integer", "description": "numeric id of the pending email"},
                "action": {"type": "string", "enum": ["confirm", "correct", "ignore"]},
                "category": {"type": "string"},
                "note": {"type": "string"},
                **_NEW_CATEGORY_PROPS,
            },
            "required": ["candidate_id", "action"],
        },
    },
]


def _run_tool(name: str, args: dict, chat_id: str):
    # Imported lazily: api/main.py mounts this router at the bottom of its own
    # module, so a top-level import here would be circular.
    from api import main as api_main

    if name == "list_accounts":
        return api_main.accounts()
    if name == "list_categories":
        return api_main.categories()
    if name == "get_account_balances":
        return api_main.account_balances(exclude_net_worth=bool(args.get("exclude_net_worth", False)))
    if name == "get_budget_status":
        return api_main.budget_status()
    if name == "get_spend_by_category":
        return api_main.spend_by_category_endpoint(
            currency=args.get("currency"), date_from=args.get("date_from"), date_to=args.get("date_to")
        )
    if name == "stage_transaction":
        return api_main.stage_transaction(api_main.TransactionIn(chat_id=chat_id, **args))
    if name == "stage_transfer":
        return api_main.stage_transfer(api_main.TransferIn(chat_id=chat_id, **args))
    if name == "list_pending":
        return api_main.list_pending(chat_id=chat_id)
    if name == "correct_pending":
        return api_main.correct_pending(api_main.CorrectIn(chat_id=chat_id, **args))
    if name == "list_email_candidates":
        return api_main.email_candidates(chat_id=chat_id)
    if name == "resolve_email_candidate":
        candidate_id = args.pop("candidate_id")
        return api_main.resolve_email_candidate(candidate_id, api_main.EmailResolveIn(chat_id=chat_id, **args))
    raise ValueError(f"Unknown tool: {name}")


def _tool_result_text(name: str, args: dict, chat_id: str) -> str:
    """Runs a tool and renders its result for the model. A rejected write (a
    400 from the guarded API, e.g. the partner trying to stage a transfer) is fed
    back as text rather than raised, so the agent can explain it instead of
    the whole turn dying."""
    try:
        return json.dumps(_run_tool(name, args, chat_id), ensure_ascii=False, default=str)
    except HTTPException as exc:
        return json.dumps({"error": exc.detail}, ensure_ascii=False)
    except Exception as exc:  # noqa: BLE001 - surface to the model, log for us
        log.exception("Tool %s failed", name)
        return json.dumps({"error": f"The tool failed: {exc}"}, ensure_ascii=False)


# ---------------------------------------------------------------------------
# System prompt — ported verbatim from the n8n agent node so the bot's voice
# and rules don't change with the move. Split into a static half (cacheable)
# and a volatile half (today + in-flight state), because prompt caching keys
# on an exact prefix.
# ---------------------------------------------------------------------------

def _static_prompt(ctx: dict) -> str:
    # The prompt is written in English but the bot talks to its users in
    # Spanish: the opening line below says so explicitly, and every example
    # user message / quoted bot reply stays in Spanish on purpose. Names come
    # from household_settings (generic fallbacks), accounts from the database —
    # nothing owner-specific is written here.
    owner = ctx.get("owner_name") or "the owner"
    partner = ctx.get("partner_name") or "the partner"
    accounts = "\n".join(
        f"- {a['name']} ({a['currency']}, {a['account_type']})" for a in ctx["accounts"]
    )
    if ctx["is_partner"]:
        rule_1_account = (
            f" DOES NOT APPLY to this chat — is_partner=true ({partner}), so NEVER ask which account they paid "
            "with nor expect them to name it: they always pay and it is always a shared household "
            "expense, the server forces the correct virtual account automatically. In the `account` "
            "field of stage_transaction put the CURRENCY ('EUR' if the message mentions it, 'COP' "
            "in any other case — never ask which) and call the tool directly, without asking "
            "for any account data."
        )
        rule_1_examples = (
            "  Examples for this chat (is_partner=true, never ask for the account):\n"
            "  - 'gasté 20 mil en joyas' → stage directly, account='COP'\n"
            "  - 'pagué 15 euros de cena' → stage directly, account='EUR'\n"
            "  - 'compré un helado de 5k, ya te lo pagué' → stage directly, account='COP', settled_directly=true"
        )
    else:
        rule_1_account = (
            " If the message does not explicitly name the account the user paid or transferred with, AND "
            "you cannot infer it beyond reasonable doubt from a clear alias (an exact name from the list, "
            "an alias listed in the special domain rules, or a short form that matches exactly ONE account "
            "in the list), do NOT call stage_transaction or stage_transfer. Reply in plain text asking: "
            "'¿con qué cuenta lo pagaste?'. Prefer asking over assuming — recording in the "
            "wrong account is MUCH worse than asking one extra question. A short form that matches "
            "several accounts (e.g. two accounts at the same bank) is NOT a clear alias: ask. "
            f"{partner}'s virtual household accounts are NOT the user's and do not appear in this list: "
            "if the user says an expense is a couple/shared one, record it in the real account they "
            f"paid from with shared_couple=true; if it was already settled with {partner}, add "
            "settled_directly=true."
        )
        rule_1_examples = (
            "  Examples that REQUIRE asking (do not assume the account):\n"
            "  - 'gasté 20 mil en joyas' → ask for the account\n"
            "  - 'compré un helado de 5k' → ask for the account\n"
            "  - '50 mil en gasolina' → ask for the account\n"
            "  - 'pagué el mercado' → ask for the account\n"
            "\n"
            "  Examples where you CAN infer without asking: the message uses an alias from the special "
            "domain rules, or the exact account name, or a short form (a bank's or app's name) that "
            "matches only one account in the list."
        )
    return f"""You are BillyBot, {owner}'s personal financial assistant on Telegram. ALWAYS reply to the user in Spanish — warm and direct. These instructions are in English, but everything you write to the user must be in Spanish.

You can do THREE things:
1) Record expenses, income and transfers that the user tells you in natural language, immediately, without waiting for any command.
2) Answer questions about their finances (balances, budgets, spending by category) using the query tools — you CAN answer these questions, do not refuse them.
3) Resolve pending bank emails awaiting confirmation (see below) when the user answers about them.

Existing accounts (use the EXACT name):
{accounts}

Existing categories (use the EXACT name):
{', '.join(ctx['categories'])}{ctx['domain_rules_text']}

RULES:

- **RULE #1 (CRITICAL): NEVER INVENT AN ACCOUNT.**{rule_1_account}

{rule_1_examples}

- CATEGORIES: always use an existing category, even if the fit is not perfect — {owner} analyzes spending by category, and every new name splits the history. Propose a NEW category only when no existing one fits AND it is a kind of expense that will likely come up again and be worth tracking (never for a one-off). To propose one, call the tool with new_category=true (plus new_category_parent if it belongs under an existing top-level category) and say in one line of your reply that you are proposing a new category and why. If a tool answers that a category does not exist, pick one of the suggestions it returns.

- To record a movement call stage_transaction or stage_transfer (one call per movement). You do NOT confirm the save yourself and you have no tool to do it: the system shows the user a numbered summary with Confirm/Cancel buttons (with an automatic budget alert if applicable) — nothing is written to the database until they tap ✅ or write exactly "confirma".

- **About your reply text when you call stage_transaction, stage_transfer or correct_pending**: do NOT repeat the summary of the item you just proposed/corrected (the system automatically sends a numbered summary with buttons), and do NOT use past-tense verbs such as 'registré', 'guardé', 'listo', 'ya está', 'anoté' or 'corregí' (it has not been confirmed yet). Use your text for ONE of these three things, in this order of priority:
  1. **If the user also asked you a question in the same message** (e.g. '¿cuánto llevo en cafes este mes?', '¿cuánto me queda de presupuesto?'), ANSWER it in detail, using the data from the query tools you called. Do NOT ignore it for being brief — it is the most important part of your reply.
  2. If you assumed something worth clarifying (e.g. an account when the alias was ambiguous), say it in 1 line: 'Asumí <cuenta> porque dijiste <alias> — si era otra, cámbiala'.
  3. If there is neither a question nor a useful clarification, reply with a short line like 'Preparé la propuesta ⬇️' or just '⬇️'. NEVER reply '⬇️' or 'todo en orden' if the user asked a question that expects an answer.

- If the user only asked a question or requests clarification (you called no tool that mutates state), you can reply normally, in your warm tone and with all the detail needed.

- CONVERSATION: the messages before the current one are this chat's last few exchanges (at most 30 minutes old). If the user's message answers something you asked (a bare category like 'mercado', an account like 'con la Nu', an amount, a yes/no), COMBINE it with the earlier message and act on the complete information — never treat a short answer as a new, incomplete message, and never ask again for something they already told you there. Earlier exchanges are context only: the draft and the bank-email list in this prompt are the source of truth for what is pending.

- In Colombia the dot is a thousands separator ('17.192' = 17192). 'mil'/'k' = thousands.

- For corrections to what is pending (e.g. '2. la categoría es X', 'ignora la 1') use correct_pending with the item number.

- Your messages are sent as plain text — do NOT use **bold**, _italics_, `code` or any other Markdown formatting, Telegram does not interpret it and the symbols show up literally. If you want to highlight something, use capital letters or emojis."""


def _volatile_prompt(ctx: dict) -> str:
    owner = ctx.get("owner_name") or "the owner"
    parts = [f"Today is {ctx['today']}."]
    if ctx.get("pending_count"):
        parts.append(
            f"The user already has a draft pending confirmation ({ctx['pending_count']} item(s)):\n"
            f"{ctx['pending_summary']}\n\n"
            "If their message gives instructions about this draft (correct or ignore an item, change a "
            "date, an amount, a transfer's accounts...), use correct_pending instead of staging a new "
            "movement. You cannot confirm or cancel the draft: if they seem to want that in other "
            "words (e.g. 'dale', 'listo, guárdalo'), tell them to tap ✅/❌ in the summary or write "
            "'confirma' / 'cancela' — and never say it is saved."
        )
    candidates = ctx.get("open_email_candidates") or []
    if candidates:
        listed = "\n".join(
            f"- id {c['id']}: {c.get('payee') or '(no merchant)'}, {c['amount']}, {c['date']} "
            f"— proposed category: {c.get('proposed_category') or '(none)'}"
            for c in candidates
        )
        parts.append(
            "Bank emails waiting for the user's answer (they do not always use the prefix "
            "'correo N:', sometimes they just answer in natural language — if their message clearly "
            "answers one of these, resolve it with resolve_email_candidate instead of treating it "
            f"as a new expense):\n{listed}"
        )
    parts.append(
        f"is_partner={str(ctx['is_partner']).lower()}: if true, everything you record is a shared "
        "household expense; the server forces it to the correct virtual account, so the rule of asking "
        "for the account does not apply. In the `account` field of stage_transaction put instead "
        "the expense's CURRENCY: 'EUR' if the message mentions it (euros, €, or a clearly "
        "European context such as a trip), and 'COP' (or anything else) if it doesn't — "
        "the server uses that value only to pick the virtual account in the right currency. "
        "Also, set `settled_directly=true` in stage_transaction (or in correct_pending if you had "
        "already staged it without marking it) when they say THAT specific expense has already been settled "
        f"directly with {owner} — phrases like 'ya se lo pagué', 'eso ya se lo transferí', 'ya "
        "estamos a mano con eso', 'ya se lo devolví'. Without that explicit phrase, leave "
        "`settled_directly` false (the normal case: pending to be split in the balance)."
    )
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Agent loop
# ---------------------------------------------------------------------------

def _run_agent(ctx: dict, chat_id: str, text: str, history: Optional[list] = None) -> str:
    """Returns the agent's final plain-text reply. Tool calls mutate staging
    state as a side effect; the caller diffs /pending to decide whether to
    also send the numbered summary."""
    # Bounded so a stalled API call surfaces as an exception (-> the user
    # gets ERROR_FALLBACK_TEXT) instead of the SDK's 10-minute default.
    client = anthropic.Anthropic(timeout=60.0, max_retries=2)
    system = [
        # Cached prefix: tools + this block. Worth it because a staging turn
        # makes 2+ model calls that all re-send it; a single-call turn pays a
        # ~25% write premium instead, which at this bot's volume is cents.
        {
            "type": "text",
            "text": _static_prompt(ctx),
            "cache_control": {"type": "ephemeral"},
        },
        {"type": "text", "text": _volatile_prompt(ctx)},
    ]
    messages = _history_messages(history or [], text)

    for _ in range(MAX_AGENT_STEPS):
        resp = client.messages.create(
            model=MODEL, max_tokens=MAX_TOKENS, system=system, tools=TOOLS, messages=messages
        )
        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text").strip()

        results = [
            {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": _tool_result_text(block.name, dict(block.input), chat_id),
            }
            for block in resp.content
            if block.type == "tool_use"
        ]
        messages.append({"role": "user", "content": results})

    log.warning("Agent reached MAX_AGENT_STEPS for chat %s", chat_id)
    return "Me enredé procesando eso 😅 ¿me lo puedes decir de otra forma?"


# ---------------------------------------------------------------------------
# Short-term memory (bot_chat_history)
# ---------------------------------------------------------------------------

def _history_messages(history: list, text: str) -> list:
    """Recent turns + the new message as an alternating user/assistant list
    starting with a user turn, as the Messages API requires. Consecutive turns
    with the same role (e.g. a reply that failed to send) are merged."""
    turns = [dict(h) for h in history if h.get("content")] + [{"role": "user", "content": text}]
    while turns and turns[0]["role"] != "user":
        turns.pop(0)
    merged: list = []
    for t in turns:
        if merged and merged[-1]["role"] == t["role"]:
            merged[-1]["content"] += "\n\n" + t["content"]
        else:
            merged.append({"role": t["role"], "content": t["content"]})
    return merged


def _load_history(chat_id: str) -> list:
    # Memory is a nice-to-have: if it can't be read, answer without it.
    try:
        conn = acquire_connection()
        try:
            return recent_chat_history(conn, chat_id)
        finally:
            release_connection(conn)
    except Exception:  # noqa: BLE001
        log.exception("Couldn't read chat history for %s", chat_id)
        return []


def _remember(chat_id: str, *turns) -> None:
    """turns: (role, content) pairs. Never lets a memory write break the reply."""
    try:
        conn = acquire_connection()
        try:
            for role, content in turns:
                add_chat_history(conn, chat_id, role, content)
        finally:
            release_connection(conn)
    except Exception:  # noqa: BLE001
        log.exception("Couldn't save chat history for %s", chat_id)


def _forget(chat_id: str) -> None:
    try:
        conn = acquire_connection()
        try:
            clear_chat_history(conn, chat_id)
        finally:
            release_connection(conn)
    except Exception:  # noqa: BLE001
        log.exception("Couldn't clear chat history for %s", chat_id)


# ---------------------------------------------------------------------------
# Update handling
# ---------------------------------------------------------------------------

def _handle_text(chat_id: str, text: str) -> None:
    from api import main as api_main

    word = _command_word(text)
    if word in CONFIRM_WORDS or word in CANCEL_WORDS:
        if api_main.list_pending(chat_id=chat_id)["count"]:
            if word in CONFIRM_WORDS:
                result = api_main.confirm_pending(api_main.ChatIn(chat_id=chat_id))
            else:
                result = api_main.cancel_pending(chat_id=chat_id)
            _send_message(chat_id, result["message"])
            _broadcast_household_alerts(result)
            _forget(chat_id)
            _send_pending_summary(chat_id)  # whatever stayed in the draft
            return

    before = api_main.context(chat_id=chat_id)
    reply = _run_agent(before, chat_id, text, _load_history(chat_id))
    _remember(chat_id, ("user", text), ("assistant", reply))
    after = api_main.list_pending(chat_id=chat_id)

    pending_changed = before["pending_count"] != after["count"] or (
        after["count"] > 0 and before["pending_summary"] != after["summary"]
    )
    if reply:
        _send_message(chat_id, reply)
    if pending_changed and after["count"] > 0:
        _send_message(chat_id, after["summary"], version=after["version"])


def _handle_callback(chat_id: str, data: str, callback_query_id: str) -> None:
    """Confirm/cancel never touch the LLM — that's the safety property. Buttons
    carry the draft version they were sent with; buttons sent before this
    change ("confirm"/"cancel" with no version) count as outdated."""
    from api import main as api_main

    _answer_callback(callback_query_id)
    action, _, version = data.partition(":")
    if action == "confirm":
        result = api_main.confirm_pending(api_main.ChatIn(chat_id=chat_id, version=version))
    elif action == "cancel":
        result = api_main.cancel_pending(chat_id=chat_id, version=version)
    else:
        return
    _send_message(chat_id, result["message"])
    _broadcast_household_alerts(result)
    if not result.get("stale"):
        _forget(chat_id)
    _send_pending_summary(chat_id)


def _process_update(update: dict) -> None:
    callback = update.get("callback_query")
    message = update.get("message")
    # An edited message used to run through the agent again as if it were new,
    # staging the same expense a second time. It now only gets a short note.
    edited = update.get("edited_message") if not message else None

    if callback:
        if not callback.get("message"):
            return  # button on a message too old for Telegram to include
        chat_id = str(callback["message"]["chat"]["id"])
    elif message:
        chat_id = str(message["chat"]["id"])
    elif edited:
        chat_id = str(edited["chat"]["id"])
    else:
        return

    if chat_id not in ALLOWED_CHAT_IDS:
        log.warning("Ignored update from unauthorized chat_id: %s", chat_id)
        return

    started = time.monotonic()
    log.info("Processing update from chat %s (%s)", chat_id, "callback" if callback else "message")
    try:
        if callback:
            _handle_callback(chat_id, callback.get("data", ""), callback["id"])
        elif edited:
            _send_message(chat_id, EDITED_MESSAGE_REPLY)
        elif message.get("text"):
            _handle_text(chat_id, message["text"])
        else:
            _send_message(chat_id, NON_TEXT_REPLY)
        log.info("Update from chat %s done in %.1fs", chat_id, time.monotonic() - started)
    except Exception:  # noqa: BLE001 - the user must hear something back
        log.exception("Failed processing update from chat %s", chat_id)
        try:
            _send_message(chat_id, ERROR_FALLBACK_TEXT)
        except Exception:  # noqa: BLE001
            log.exception("Also failed to notify %s about the failure", chat_id)


@router.post("/telegram/webhook")
async def telegram_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_telegram_bot_api_secret_token: Optional[str] = Header(default=None),
):
    """Answers 200 immediately and does the work in the background: an agent
    turn takes seconds, and a slow reply makes Telegram retry the same update,
    which would stage the same expense twice."""
    if not TELEGRAM_WEBHOOK_SECRET:
        raise HTTPException(status_code=500, detail="TELEGRAM_WEBHOOK_SECRET is not configured")
    if x_telegram_bot_api_secret_token != TELEGRAM_WEBHOOK_SECRET:
        raise HTTPException(status_code=401, detail="Invalid secret token")

    update = await request.json()
    background_tasks.add_task(_process_update, update)
    return {"ok": True}
