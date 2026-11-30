---
name: report-generator
description: Generate a point-in-time monthly, quarterly, or annual financial report — income, expenses by category, budget performance, net worth, goal progress — as a saved snapshot. Use when the user asks for "my report for this month", "annual summary", "how did the month close", or wants a historical record beyond what the live dashboard shows right now.
---

# Report Generator

Adapted from the `report-generator` agent in
[danielrosehill/Claude-Budgeting-Plugin](https://github.com/danielrosehill/Claude-Budgeting-Plugin).
The Streamlit app already shows live numbers — this skill's value is the
**saved snapshot**: what things looked like at this point in time, and how
that compares to previous snapshots, which the live dashboard can't show on
its own.

## Data model reminder

- DB: the live Supabase Postgres database (`DATABASE_URL`), via `db/db.py` / `db/queries.py` — `data/budget.db` is only a frozen July-2026 backup, never read it as current data.
- Reuse `get_account_balances`, `monthly_totals`, `spend_by_category`,
  `spend_vs_budget_current_month` — don't re-derive SQL that already exists.
- Goals: read from `private/user/outputs/goals/active/` (see the `goal-tracker` skill).
- **Report per currency, never combine.** A household with COP, USD, and EUR
  accounts gets separate net-worth and income/expense sections per currency.

## Net worth — simpler than the source template

The original agent tracks assets and liabilities as separate line items and
subtracts them. We don't need that split: because credit-card balances are
already stored as negative numbers in `account_balances` (expenses reduce
the balance, payments/transfers increase it), **net worth per currency is
just the sum of all non-archived account balances in that currency**:

```sql
SELECT currency, SUM(balance) AS net_worth
FROM account_balances
WHERE is_archived = 0
GROUP BY currency;
```

If you want the assets/liabilities breakdown for readability, group by
`account_type` first (cash + investment = assets, credit_card =
liabilities) and still sum to the same net worth number.

## Procedure

### 1. Determine the period

Monthly (`YYYY-MM`), quarterly, or annual — confirm with the user if not
specified.

### 2. Pull the data

```python
from db.db import get_connection
from db.queries import get_account_balances, monthly_totals, spend_by_category, spend_vs_budget_current_month
conn = get_connection()
balances = get_account_balances(conn)
trend = monthly_totals(conn)  # all currencies; filter per section
```

### 3. Compare to the previous report

Check `private/user/outputs/reports/` for the prior period's file. If it exists, pull its
net worth and top-line numbers for a vs.-last-period comparison. If it
doesn't exist, note this is the first report (no trend line yet).

### 4. Write the report

Save to `private/user/outputs/reports/monthly-report-YYYY-MM.md` (or
`quarterly-report-YYYY-QN.md` / `annual-report-YYYY.md`):

```markdown
# Financial report — [Month Year]

**Generated**: YYYY-MM-DD

## Net worth by currency

| Currency | This period | Last period | Change |
|---|---|---|---|

## Income & expenses by currency

| Currency | Income | Expenses | Net |
|---|---|---|---|

## Budget performance (per currency)

| Category | Currency | Actual | Budget | Status |
|---|---|---|---|---|

## Goals progress

[Pull from private/user/outputs/goals/active/ — one line per goal: on track / behind / ahead]

## Notable this period

- [Largest expense, biggest category change, anything worth flagging]

## Recommendations

- [Specific, from the numbers above — coordinate with expense-analyst or
  financial-advisor if deeper analysis is warranted]
```

### 5. Tell the user the headline

Don't just say "report saved" — lead with the 2-3 things that actually
matter from it (net worth direction, any budget blowouts, goal status).

## Quality checklist

- [ ] Every table is per-currency, nothing summed across currencies
- [ ] Net worth computed from live `account_balances`, not stale figures
- [ ] Compared to the previous report if one exists
- [ ] Saved to the correct `private/user/outputs/reports/` filename
- [ ] Led with the headline, not just "here's your report"
