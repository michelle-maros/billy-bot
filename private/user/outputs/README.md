# outputs/ (under `private/user/`)

Markdown snapshots written by the `.claude/skills/` finance skills. Everything
in this folder except the READMEs / `.gitkeep` is gitignored — these files
quote real amounts, balances, and merchant names from your actual financial
data.

- `budgets/` — budget-architect rationale docs (`budget-rationale-YYYY-MM.md`)
- `analyses/` — expense-analyst deep dives (`spending-analysis-YYYY-MM-DD.md`)
- `reports/` — report-generator snapshots (`monthly-report-YYYY-MM.md`, etc.) and financial-advisor scenario docs
- `goals/active/` and `goals/archived/` — goal-tracker goal files
- `categorisation-rules.md` — merchant → category rules learned by categorize-transactions

These are point-in-time markdown records for your own reference (a history
you can scroll back through) — the live source of truth is always
`data/budget.db`, viewed through the Streamlit app.
