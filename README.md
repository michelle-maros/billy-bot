# Personal Budget Manager

**Quick start.** To see it: `cd frontend && npm install && npm run dev:demo`, then open
`http://localhost:3000`. To set it up for real: open this folder in Claude Code and
say "help me set this up".

A self-hosted personal-finance system: multi-currency accounts, transfers,
per-category budgets, debts, investment policies, expenses shared with a
partner, and optional credit-card email reconciliation. Three clients share
one Postgres database:

- a **mobile-first web app** (Next.js, deployed on Vercel),
- an optional **Telegram bot** (BillyBot, a FastAPI webhook plus a Claude agent,
  deployed on Railway or any host that runs Python),
- the **Claude Code skills and scripts** in this repo.

Currencies are never summed: every balance, budget and report is per currency.
The bot answers in Spanish. The app has a Spanish/English toggle.

This is a personal project, not financial advice. Use it at your own risk and
check your numbers. MIT license, see [`LICENSE`](LICENSE).

It was built around one person's setup, so some defaults assume Colombia and
Spain: the bot's prompt (Spanish, "mil" and "k" as thousands), the 4x1000 tax
logic (inert unless you configure it), and COP as the default in a few forms. Each is documented and changeable, see
[`CLAUDE.md`](CLAUDE.md), "Known caveats".

Nothing in this repo is personal data. Your own figures live in your database
and in `private/user/`, which is gitignored (only its empty scaffolding is
tracked).

## Product direction

BillyBot's long-term goal is personal and shared wealth management for individuals, couples and families, with private-by-default personal finances and explicitly shared budgets, goals and expenses. See [the product vision and roadmap](docs/product-vision.md) for the guiding principles and planned evolution. This describes the target direction rather than current functionality.

## Project structure

```
frontend/        Next.js (App Router), mobile-first dashboard
api/             FastAPI: main.py (API and all writes) + telegram_webhook.py (bot)
db/              schema_postgres.sql, connection handling, queries.py (all data access)
scripts/         schema, seeds, Excel import and export, Telegram utilities
templates/       budget-template.xlsx (generic categories, no data)
translations.py  ES/EN dictionaries (source of the frontend JSON)
private/user/    your own data (gitignored except the scaffolding)
.claude/skills/  Claude Code finance skills
```

## Easiest way to set up

Open this folder in Claude Code and say "help me set this up". The `setup-guide`
skill walks you through every step, does what it can for you, and remembers
your answers in `private/user/`. `python scripts/setup_check.py` shows at any
time which stages are done.

## Setup path for a new user (manual)

You need Python 3.11 or newer, Node.js 20 or newer (only for the website) and git.
Check with `python3 --version` and `node --version`.

1. **Python environment**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Database.** Create a Supabase project (or any Postgres). Copy `.env.example`
   to `.env` and set `DATABASE_URL`. With Supabase use the **connection pooler**
   string (`aws-*.pooler.supabase.com`): the direct host is IPv6-only.
   Also set `HOME_TIMEZONE` to your IANA time zone (for example `America/Bogota`).
   Without it the app uses UTC.

3. **Schema and categories**

   ```bash
   python scripts/migrate_sqlite_to_supabase.py --schema-only
   python scripts/seed_categories.py --skip-optional
   ```

   The schema script is idempotent. `seed_categories.py` creates the two-level
   taxonomy (106 categories, 100 with `--skip-optional`, which leaves out the
   side-business block). Transactions need a category, so seed first. Use
   `--dry-run` to preview.

4. **Accounts.** One command each, before step 5:

   ```bash
   python scripts/add_account.py --name "Main savings" --currency EUR
   python scripts/add_account.py --name "Visa" --currency USD --type credit_card
   ```

   `--type` is `cash` (default), `credit_card` or `investment`. After the app is
   online you can also use the Cuentas page. The Excel template in step 7 creates
   accounts too.

5. **Optional rules** (4x1000 bank groups, event accounts, notification aliases,
   chat short names, English account names). The accounts must exist first.

   ```bash
   cp private/user/rules.example.yaml private/user/rules.yaml   # edit it
   python scripts/seed_rules.py --dry-run
   python scripts/seed_rules.py
   ```

6. **Optional: partner or flatmate sharing.** Create the partner's virtual account
   (one per currency, it is not a real bank account) with
   `python scripts/add_account.py --name "Sam - Household Expenses EUR" --currency EUR`,
   then:

   ```bash
   cp private/user/household.example.yaml private/user/household.yaml   # edit it
   python scripts/seed_household.py --dry-run
   python scripts/seed_household.py
   ```

   The configuration is stored in the database (`household_*` tables) because the
   deployed API cannot read local files. Report and settlement:
   `python scripts/couple_expenses_report.py` and
   `python scripts/couple_expenses_report.py --record-settlement --amount N --currencies EUR`.

7. **Load history (optional).** Fill in the Excel template, then import:

   ```bash
   cp templates/budget-template.xlsx private/user/onboarding/budget-template.xlsx
   python scripts/import_excel_template.py --dry-run
   python scripts/import_excel_template.py --commit
   ```

   Details in [`private/user/onboarding/README.md`](private/user/onboarding/README.md).
   If you change the taxonomy in `scripts/seed_categories.py`, regenerate the
   template with `python scripts/generate_excel_template.py`.

8. **Put it online.** Follow [`docs/deploy.md`](docs/deploy.md): Supabase (database
   and login), the API on Railway, the website on Vercel. Check the API at
   `<api-address>/health` and the website at `<site>/api/health`.

9. **Optional: Telegram bot.** See [`docs/telegram-bot.md`](docs/telegram-bot.md).

## Try the screens first

`cd frontend && npm install && npm run dev:demo`, then open `http://localhost:3000`.
It shows the app with invented data, no database or login needed.

## Pages

- **Resumen**: net worth per currency, balances per account, month totals, latest transactions.
- **Cuentas**: create and archive accounts.
- **Transacciones**: view and filter movements, add transactions and transfers.
- **Presupuestos**: monthly budget per category and currency with progress.
- **Deudas**: personal loans with computed amortization.
- **Inversiones**: investment policies, values and contribution history.
- **Gastos Hogar**: 50/50 shared-expense balance with a partner.
- **Reportes**: spending by category and monthly income and expense trend.

## Backup

`python scripts/export_excel.py` writes a readable Excel copy of your database to
`private/user/backups/` (gitignored).

## Claude Code skills

Ask naturally, for example "build my budget for this month" or "how am I doing
on my savings goal": `setup-guide` (first install), `budget-architect`, `expense-analyst`, `financial-advisor`,
`goal-tracker`, `report-generator`, `categorize-transactions`. They read and
write through `db/queries.py`, like the app. Their snapshots go to
`private/user/outputs/` (gitignored).

See [`CLAUDE.md`](CLAUDE.md) for the architecture and the rules the code relies on.
