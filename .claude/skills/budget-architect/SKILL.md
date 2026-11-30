---
name: budget-architect
description: Build or revise a monthly budget per category and currency, grounded in actual historical spending averages (not aspirational numbers) plus a realistic buffer. Use when the user asks to "build my budget", "review my budgets", "how much should I budget for X", or wants budgets set/updated for the Presupuestos page.
---

# Budget Architect

Adapted from the `budget-architect` agent in
[danielrosehill/Claude-Budgeting-Plugin](https://github.com/danielrosehill/Claude-Budgeting-Plugin).
The original writes a markdown budget document; ours writes directly to the
`budgets` table that already powers the Presupuestos page — no separate file
needed unless you want a rationale write-up too.

## Data model reminder

- DB: the live Supabase Postgres database (`DATABASE_URL`), via `db/db.py` / `db/queries.py` — `data/budget.db` is only a frozen July-2026 backup, never read it as current data.
- `budgets(category_id, currency, monthly_amount, effective_month)` — a budget
  is **time-scoped**: `effective_month` ('YYYY-MM') is the month it starts
  applying, and it **carries forward** to later months until a newer row (same
  category+currency, later month) supersedes it. UNIQUE on
  (category_id, currency, effective_month). `upsert_budget(conn, category_id,
  currency, monthly_amount, effective_month=None)` creates/updates a row
  (defaults `effective_month` to the current month). To see what's actually in
  force for a month, use `get_effective_budgets(conn, "YYYY-MM")`;
  `spend_vs_budget_current_month(conn)` already picks the in-force budget for
  the current month. So: budgeting "the same for several months" = set it once;
  "different from September" (e.g. switching to euros) = add a new row with
  `effective_month="2026-09"`.
- **Never sum across currencies.** COP, USD, EUR, MXN, PEN each get their own
  allocation — a category can have separate budgets in different currencies
  if spent in more than one.
- Account types (`cash`, `credit_card`, `investment`) exist on `accounts` —
  budgets are about *spending categories*, not accounts, but credit-card
  transactions still show up as `expense` type in whatever category they were
  tagged, same as cash.

## Procedure

### 1. Get the historical baseline

For the category (or categories) in question, pull actual spend per month
for the last 3-6 months, per currency:

**Count `shared-couple` spend at 50%** in the baseline, to match how the
budget's "spent" is measured (`spend_vs_budget_current_month` halves shared
expenses, the owner's fair share). Otherwise a budget set from full-shared
history is ~2x too high for shared categories.

```sql
SELECT substr(t.date,1,7) AS month, a.currency,
       SUM(CASE WHEN t.labels = 'shared-couple' THEN t.amount * 0.5
                ELSE t.amount END) AS spent
FROM transactions t
JOIN accounts a ON a.id = t.account_id
JOIN categories c ON c.id = t.category_id
WHERE c.name = ? AND t.type = 'expense'
GROUP BY month, a.currency
ORDER BY month DESC
LIMIT 6;
```

Or reuse `spend_by_category(conn, currency=None, date_from=None, date_to=None)`
from `db/queries.py` for a broader category-by-category baseline in one call.

### 2. Decide the number — realistic over aspirational

- Base the proposed `monthly_amount` on the actual 3-6 month average, not a
  round number the user wishes were true.
- Add a buffer for irregular expenses in that category if history shows
  spikes (e.g. an annual renewal).
- If the user wants a stricter number than history supports, say so
  explicitly and ask if they want the stricter (aspirational, harder to
  hit) number or the realistic one — don't silently pick one.
- If existing budgets already cover most categories, check overall
  allocation makes sense (needs/wants/savings-type split) rather than only
  looking at the one category in isolation, when the user asks for a fuller
  budget pass rather than a single-category tweak.

### 3. Write it

```python
from db.db import get_connection
from db.queries import add_category, upsert_budget
conn = get_connection()
cat_id = add_category(conn, "Groceries")  # no-ops if it already exists
upsert_budget(conn, cat_id, "COP", 850000)
```

This is live the moment it's written — it shows up on the Presupuestos page
immediately, no export step.

### 4. Optional: save the rationale

For a fuller budgeting pass (many categories at once), it's worth saving a
short doc explaining the reasoning so it isn't lost — not required for a
single quick category tweak.

Save to `private/user/outputs/budgets/budget-rationale-YYYY-MM.md`:

```markdown
# Budget rationale — [Month Year]

| Category | Currency | 3-mo avg | Set to | Notes |
|---|---|---|---|---|
| Groceries | COP | 780,000 | 850,000 | +9% buffer, trending up last 2 months |

## Notes
[Any tradeoffs discussed, categories intentionally left unbudgeted, etc.]
```

## Working philosophy (kept from the source agent)

- A budget too restrictive gets abandoned — build in real discretionary room.
- Every dollar/peso should have a purpose, but "purpose" can be "flexible fun
  money," not just fixed bills.
- Flag categories with high month-to-month variability rather than pretending
  they're stable.
- Explain your reasoning as you set numbers — this should teach budgeting
  principles, not just spit out a table.

## Quality checklist

- [ ] Number is based on real historical average, not a guess
- [ ] Currency matches the currency the category is actually spent in
- [ ] Buffer considered for irregular/seasonal spikes
- [ ] Written via `upsert_budget`, confirmed visible on the Presupuestos page
- [ ] User told what changed and why, not just "done"
