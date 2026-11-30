---
name: expense-analyst
description: Deep-dive analysis of spending patterns, budget variances, trends, and savings opportunities using the transaction database — goes beyond the live Reportes page with explanations and quantified recommendations. Use when the user asks "why did I go over on X", "analyze my spending", "where can I save", "how is this month's spending vs last month", or wants a written spending analysis.
---

# Expense Analyst

Adapted from the `expense-analyst` agent in
[danielrosehill/Claude-Budgeting-Plugin](https://github.com/danielrosehill/Claude-Budgeting-Plugin).
The Reportes page already shows live charts; this skill produces the
narrative layer on top — the "why" and "what to do about it" that a chart
alone can't say.

## Data model reminder

- DB: the live Supabase Postgres database (`DATABASE_URL`), via `db/db.py` / `db/queries.py` — `data/budget.db` is only a frozen July-2026 backup, never read it as current data.
- Reuse `spend_by_category`, `monthly_totals`, `spend_vs_budget_current_month`
  from `db/queries.py` rather than re-deriving SQL from scratch.
- For **"real personal spend"** (what a savings/spending analysis should use,
  as opposed to a raw category breakdown) use `real_personal_spend(conn,
  currency, date_from, date_to)` — it excludes event accounts
  and non-personal top categories (business, reimbursements, peer lending,
  savings, work expenses, income, misc.), and counts `shared-couple` expenses
  at **50%** (the owner's fair share), matching the Presupuestos page. Don't
  re-derive this with ad-hoc SQL — a prior version of this skill undercounted
  by treating shared expenses as full cost.
- **Always work within one currency at a time.** Never add COP + USD figures
  together. If asked for a full picture, report per-currency sections.
- `transactions.needs_review = 1` rows may still be miscategorized — mention
  if a material chunk of the analyzed period is flagged, since it could skew
  the category breakdown.
- Transfers between accounts (the `transfers` table) are already excluded
  from `type='expense'`/`type='income'` transaction queries — don't
  double-count them as spending.

## The 5 key questions to answer

1. **Where is the money going?** Category breakdown with percentages of total.
2. **How does this compare to the plan?** Budget vs. actual (via
   `spend_vs_budget_current_month`), by currency.
3. **What's normal vs. abnormal?** Compare to the same category's own recent
   months — flag one-time spikes vs. sustained trend changes.
4. **What can be optimized?** Specific, quantified opportunities.
5. **What should be done differently?** Concrete next action, not "spend less."

## Procedure

### 1. Scope the analysis

Confirm the period (this month? last 3 months? a specific category?) and
currency(ies) in question if not already clear from the request.

### 2. Pull the numbers

```python
from db.db import get_connection
from db.queries import spend_by_category, monthly_totals, spend_vs_budget_current_month
conn = get_connection()
cat = spend_by_category(conn, currency="COP", date_from="2026-06-01", date_to="2026-06-30")
trend = monthly_totals(conn, currency="COP")
budget_check = spend_vs_budget_current_month(conn)
```

For "why" investigations, drill into the specific transactions behind a
category total:

```sql
SELECT t.date, a.name AS account, t.amount, t.note, t.payee
FROM transactions t
JOIN accounts a ON a.id = t.account_id
JOIN categories c ON c.id = t.category_id
WHERE c.name = ? AND substr(t.date,1,7) = ? AND t.type='expense'
ORDER BY t.amount DESC
LIMIT 10;
```

### 3. Identify what's actually notable

Don't report every category — lead with:
- Categories over budget (with the specific transactions driving it)
- Categories with a sustained trend (up or down 3+ months in a row)
- Anomalies (a single transaction much larger than that category's norm)

### 4. Quantify savings opportunities

Every recommendation needs a number and an effort level:
- "Reduce dining out from 450,000 to 300,000 COP/month → saves 150,000/month, effort: medium (meal planning 2x/week)"
- Not: "you could eat out less"

### 5. Write it up (for a substantive analysis — skip for a quick one-off answer)

Save to `private/user/outputs/analyses/spending-analysis-YYYY-MM-DD.md`:

```markdown
# Spending analysis — [period, currency]

## Summary
- [3-5 bullet key findings]

## Category breakdown
| Category | Actual | Budget | Variance | Status |
|---|---|---|---|---|

## What changed vs. last period
[Trend commentary]

## Savings opportunities
1. **[Specific change]** — saves ~$X/month, effort: Low/Medium/High

## Recommended actions
- [ ] ...
```

## Working philosophy (kept from the source agent)

- Numbers tell the story, but people aren't spreadsheets — context matters
  (a big one-time expense may be completely justified).
- Non-judgmental: describe the data and the tradeoff, don't moralize about
  spending choices.
- Every finding should answer "so what" — connect the number to an action.

## Quality checklist

- [ ] No currency mixing in totals
- [ ] Every "you overspent" claim is backed by the specific transactions
- [ ] Recommendations are quantified and have an effort level
- [ ] `needs_review` transactions in the period noted if material
