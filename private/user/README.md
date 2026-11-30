# `private/user/` — your personal folder

Everything with **real financial data** lives here, and stays **local** (it's
gitignored). Only the scaffolding — this README, the other `README.md` files,
`.env.example`, and `.gitkeep` files — is tracked in git, so the repo doubles
as a **shareable template**: a new person clones the repo, gets this empty
structure, and fills it with their own data (which stays private to them).

## What goes where

| Path | What it holds | Tracked? |
|---|---|---|
| `personal-decisions/` | Real financial context Claude uses (fee rates, merchant quirks, reconciliation notes). One `NNN-slug.md` per decision + `INDEX.md`. | Only `README.md` — the rest is gitignored |
| `outputs/` | Skill-generated markdown snapshots (budgets, analyses, reports, goals). | Only `README.md`s — snapshots gitignored |
| `backups/` | Readable Excel (`.xlsx`) exports of your database (see `scripts/export_excel.py`). | Only `README.md` — `.xlsx` gitignored |
| `onboarding/` | **Your copy** of `../../templates/budget-template.xlsx` (the tracked, generic-categories-only template — copy it here before filling it in), once it has your real transaction history. | Only `README.md` — `.xlsx` gitignored |
| `data/` | The SQLite database (`budget.db`) and raw imports. **Currently still at the repo root** (`../../data/`); legacy location, not used with Postgres. | gitignored |
| `household.yaml` | Config of shared/couple expenses (names, partner's virtual accounts, settlement history). Copy `household.example.yaml`, then load it with `scripts/seed_household.py` — the database is what the app reads. | Only `household.example.yaml` — the real file is gitignored |
| `.env` | Secrets (Telegram token, Anthropic key, and later Supabase keys). Copy from `.env.example`. | **Never** tracked |

## Setting this up as a new (non-technical) user

1. Copy `.env.example` to `.env` and fill in your keys.
2. Add your accounts and transaction history: run `scripts/seed_categories.py`,
   copy `../../templates/budget-template.xlsx` into `onboarding/`, fill it in,
   and import it with `scripts/import_excel_template.py` (`--dry-run` first).
   Or just use the app's **Cuentas** and **Transacciones** pages by hand if
   your history is short.
3. Your `personal-decisions/` and `outputs/` fill up as you use the app and its
   skills — you start with just the empty structure here.

Nothing in this folder except the tracked scaffolding ever leaves your machine.
