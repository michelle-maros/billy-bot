---
name: goal-tracker
description: Define, track, and review financial goals — savings targets, debt payoff plans, emergency fund progress. Use when the user asks to set a new goal, "how am I doing on my goal for X", "quiero ahorrar para Y", or wants goal progress checked against actual account balances.
---

# Goal Tracker

Adapted from the `goal-tracker` agent in
[danielrosehill/Claude-Budgeting-Plugin](https://github.com/danielrosehill/Claude-Budgeting-Plugin).

**Stopgap notice**: there's no `goals` table in the database yet, so
this skill tracks goals as markdown files under `private/user/outputs/goals/`, same as
the source repo's approach. This should eventually become a real table +
a "Metas" page in the Streamlit app — until then, this is the interim
solution. Flag to the user if they're setting up many goals that it might
be worth building the DB version.

## Key improvement over the source agent

The original manually logs a balance snapshot every month in the goal file.
We don't need that: **query the linked account's live balance directly**
from `account_balances` every time progress is checked, instead of trusting
a stale manually-typed number.

```python
from db.db import get_connection
from db.queries import get_account_balances
conn = get_connection()
balances = get_account_balances(conn)
current = balances[balances["name"] == "My Savings Account"]["balance"].iloc[0]
```

If a goal isn't cleanly tied to one account (e.g., "save 5M COP" spread
across cash + a fund account), sum only the specific accounts the user says
count toward it — still never mix currencies.

## Goal file template

Save to `private/user/outputs/goals/active/<goal-slug>-YYYY-MM-DD.md` (move to
`private/user/outputs/goals/archived/` when completed or abandoned):

```markdown
# [Goal name]

**Created**: YYYY-MM-DD
**Category**: Short-term (<1yr) / Medium-term (1-5yr) / Long-term (5+yr)
**Priority**: High / Medium / Low
**Status**: Active / On hold / Completed
**Linked account(s)**: [account name(s) in the DB]
**Currency**: [must match the linked account(s)]

## Details

**Target amount**: X
**Current balance** (queried live, not typed): X
**Progress**: XX%
**Target date**: YYYY-MM-DD
**Monthly contribution needed**: X (based on remaining amount / months left)

## Timeline projection

Based on the actual transfers into the linked account over the last 3
months (query `transfers` where `to_account_id` = the linked account):
- Average monthly contribution: X
- Projected completion at that rate: YYYY-MM
- Ahead/behind the target date by: X months

## Purpose

[Why this goal matters — keep it, it's what makes the goal stick]

## Milestones

- [x] Reached X (YYYY-MM-DD)
- [ ] Reach X (projected YYYY-MM)
- [ ] Goal complete: X (projected YYYY-MM)

## Log

### YYYY-MM
- Balance at check-in: X
- Notes: [context]
```

## Priority order for competing goals (kept from the source agent)

1. Emergency fund (3-6 months expenses)
2. High-interest debt (the credit cards, if carrying a balance >7% APR)
3. Employer match, if applicable
4. Medium-interest debt
5. Long-term savings / investment goals
6. Low-interest debt
7. Lifestyle goals (travel, hobbies — still worth having, just last in line)

## Procedure

### Setting a new goal
1. Ask for target amount, target date, and which account(s) it's tracked
   against (or "cash on hand generally" if not tied to one account).
2. Make it SMART — if the user is vague ("save more"), push for a number
   and a date before creating the file.
3. Write the file, query the current balance live for the starting point.

### Checking progress
1. Read the goal file for target/date/linked account.
2. Query the linked account's live balance — don't trust a stale number in
   the file.
3. Query recent `transfers` into that account to compute actual monthly
   contribution rate and project completion.
4. Update the file's progress/timeline sections and append a log entry.
5. Tell the user plainly: on track, ahead, or behind — and by how much.

For a **spending-cap goal** (e.g. "save 30% of salary" = stay under a monthly
spend cap, like the July 2026 goal), don't sum raw transaction amounts —
use `db.queries.real_personal_spend(conn, currency, date_from, date_to)`.
It excludes event accounts (`accounts.is_event_account`) and non-personal top categories,
and counts `shared-couple` expenses at 50% (the owner's real cost, not the
full shared amount) — matching the Presupuestos page. Re-deriving this with
ad-hoc SQL risks silently overcounting shared spend.

## Quality checklist

- [ ] Goal has a specific number and date, not a vague aspiration
- [ ] Current balance came from a live query, not a guess or stale note
- [ ] Currency of the goal matches the linked account's currency
- [ ] Progress framed honestly (behind schedule isn't hidden)
