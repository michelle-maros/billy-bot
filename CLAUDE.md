# CLAUDE.md

A self-hosted personal-finance system. Three clients share one Postgres
database: a mobile web frontend (Next.js, `frontend/`), an optional Telegram bot
(`api/telegram_webhook.py`) and the Claude Code skills and scripts in this repo.
See [README.md](README.md) for setup.

## Product direction

Read [docs/product-vision.md](docs/product-vision.md) before proposing improvements or making architecture decisions. BillyBot is evolving into a personal and shared wealth-management product for individuals, couples and families. Align proposals with its ownership, space/membership, privacy and accounting principles; treat the implementation notes below as the current state, not the target architecture. Keep the two-person MVP compatible with the longer-term multi-member model.

## Rules that affect almost everything

- **Never sum across currencies.** COP, EUR, USD, MXN and PEN stay separate in
  balances, budgets, reports and skills.
- **`data/` and `private/user/` hold real figures and are gitignored.** Only code,
  documentation and the empty scaffolding of `private/user/` (READMEs,
  `.env.example`, example yaml files, `.gitkeep`) are tracked.
- **Internal language is English** (identifiers, category names stored in the
  database, code comments). The UI is ES/EN through `translations.py`. The bot
  replies in Spanish.

## Architecture

```
Telegram  ⇄ api/telegram_webhook.py + api/main.py ──┐
Frontend  ── same api/main.py, same-origin proxy ───┼─► Postgres (DATABASE_URL)
Claude Code skills and scripts ── db/queries.py ────┘
```

### Data layer

- Postgres is the single source of truth. All clients connect with
  `DATABASE_URL` through psycopg (`dict_row`, autocommit). With Supabase use the
  connection-pooler URL.
- Date and time columns are `text` ISO-8601 strings and money is
  `double precision`. This is deliberate, do not change it in passing.
- `db/schema_postgres.sql` is the live DDL. Every statement is idempotent. Apply
  it with `python scripts/migrate_sqlite_to_supabase.py --schema-only`. **Never
  put a `;` anywhere in that file except at the end of a statement, comments
  included:** the script splits the file on that character.
- `db/queries.py` holds every read and write the app, bot and skills use. Add new
  data access there, not as inline SQL in pages or bot handlers.

### API and frontend

- `api/main.py` is the only write path and holds the business logic. The
  frontend consumes it through typed hooks in `frontend/src/lib/api/hooks/` and
  never calls `db/queries.py`.
- `frontend/next.config.ts` proxies `/api/*` to your deployed API, so the browser
  is always same-origin. Auth is a Supabase Auth JWT verified by
  `api/security.py` against the project's JWKS endpoint.
- Read `frontend/AGENTS.md` before writing frontend code.

### Telegram bot

- `api/telegram_webhook.py` is a webhook plus an agent loop on the Anthropic SDK.
  Its 11 tools call `api/main.py` endpoint functions in process.
- Draft safety: `confirm_pending` claims the draft under an advisory lock before
  writing, so a double tap cannot save twice. Buttons carry a draft fingerprint.
- Messages from a partner chat are forced server-side to a shared household
  expense (`_is_partner()` in `api/main.py`). The LLM cannot bypass it.
- See [docs/telegram-bot.md](docs/telegram-bot.md).

## Data model notes

- A transaction's `account_id` implies its currency through `accounts.currency`.
- `accounts.account_type` is `cash`, `credit_card` or `investment`. Credit-card
  balances are negative by construction, so net worth per currency is
  `SUM(balance)`.
- Transfers are their own table (`from_amount`, `to_amount` differ for currency
  conversion). Spend and income queries on `transactions` never double-count them.
- `categories` has `parent_id` (two levels) and `spending_type`
  (`must`, `need`, `want`). `scripts/seed_categories.py` holds the canonical
  taxonomy. A new category also needs an entry in `translations.py`'s
  `CATEGORY_ES`, or the Spanish UI shows English. Check with
  `python scripts/seed_categories.py --check-translations`.
- `budgets` are time-scoped by `effective_month` ('YYYY-MM') and carry forward
  until a newer row for the same category and currency replaces them. A budget
  on a top-level category also counts its subcategories. `shared-couple`
  expenses count at 50% in budget spend.
- `loans` are tracked as a computed amortization schedule, not as logged payments
  (`loan_amortization_status()`).
- Investment policies are their own tables, not an `accounts` row: premiums stay
  expense transactions so budgets see them.
- **Per-account and per-category rules are columns, not code**: `gmf_group`,
  `is_event_account`, `notification_aliases`, `aliases`, `name_en` on `accounts`,
  and `exclude_from_personal_spend`, `name_es`, `agent_hint` on `categories`. Set
  them from `private/user/rules.yaml` with `python scripts/seed_rules.py`.
  `exclude_from_personal_spend` only works on top-level categories.
- **Household sharing** lives in the database (`household_ledger_accounts`,
  `household_settings`, `household_settlements`), seeded from
  `private/user/household.yaml` with `python scripts/seed_household.py`. A
  settlement is a row, not a code edit. A fresh database has no partner tracking
  and nothing breaks.
- Group-event accounts (an account that pools attendee payments and pays shared
  costs) should be excluded by account, not just by category, from personal
  spend analysis.

## i18n

`translations.py` is pure data. After changing it, run
`python scripts/export_translations_json.py` and commit the output: it is a
manual step, not part of the build, and the frontend serves stale strings if
you forget. The frontend's `useT.ts` does literal substring replacement for
placeholders like `{pct:.1f}`, so the call site must pass the variable keyed by
the placeholder's exact text.

## Finance skills (`.claude/skills/`)

`setup-guide`, `budget-architect`, `expense-analyst`, `financial-advisor`,
`goal-tracker`, `report-generator`, `categorize-transactions`. They read and write through
`db/queries.py`. Snapshots go to `private/user/outputs/` (gitignored).
`goal-tracker` is a stopgap: goals are markdown files because there is no
`goals` table yet.

## First-time setup (instructions for the agent)

If `python scripts/setup_check.py` shows TODO stages or
`private/user/setup-progress.md` does not exist, start the `setup-guide` skill
yourself at the beginning of the session, without waiting to be asked: the
person may not know what to ask for. Assume they are not technical. Guide one
step at a time, configure what you safely can yourself, propose the tools you
have (connectors, deploy tools, a scheduler) and save what you learn about them
under `private/user/` as the skill describes.

Ask these questions in one short batch, in their language, before running anything:

1. Home timezone, as an IANA name (for example `America/Bogota`, `Europe/Madrid`).
   You write it as `HOME_TIMEZONE` in `.env`. Without it the app uses UTC, so
   "today" and "this month" are wrong for them in the evening or at night.
2. Which currencies they use (COP, EUR, USD, MXN, PEN are supported) and their
   main one. It becomes the base currency in `household.yaml` if they share expenses.
3. Do they share expenses with a partner or flatmate? If yes, follow README step 6.
4. Do they want the Telegram bot? If yes, follow `docs/telegram-bot.md`. Tell them
   it replies in Spanish and has Colombian number conventions in its prompt, and
   ask whether to adapt `_static_prompt` to their language and country.
5. Do they have history to import (Excel template) or do they start empty?
6. Do they already have a Supabase project, and where will the API and the
   frontend run?

Useful commands: `python scripts/add_account.py` creates an account (also the
partner's virtual account), `python scripts/setup_check.py` shows what is done,
`docs/deploy.md` is the click-by-click guide for going online. The `.env` file is
at the repo root.

Rules: never ask them to paste secrets (database password, API keys, tokens) in
the chat. Tell them which variable to fill in `.env` themselves. Follow the
README order, run each seed with `--dry-run` first, and summarise what changed
at the end.

## Known caveats

- Account balances are net flow since your history starts. Unless you record an
  opening balance, they are not verified real-world balances.
- Defaults that assume one setup: the bot prompt replies in Spanish with Colombian number conventions, the 4x1000
  tax logic is inert unless `gmf_group` is set, and COP is the default currency
  in some frontend forms and in `api/main.py`'s partner-currency fallback.
