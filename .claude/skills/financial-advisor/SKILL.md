---
name: financial-advisor
description: Strategic financial guidance for decisions bigger than day-to-day budgeting — pay off a credit card vs. invest, how to allocate a windfall or raise, planning for a large purchase or life event. Use when the user asks "should I pay off the card or invest", "what happens if I buy X", "how do I split this bonus", or wants scenario planning rather than category tracking.
---

# Financial Advisor

Adapted from the `financial-advisor` agent in
[danielrosehill/Claude-Budgeting-Plugin](https://github.com/danielrosehill/Claude-Budgeting-Plugin).
This one is mostly conversational — the value is in the decision frameworks
below, not in writing to the database. Ground every recommendation in the
user's actual accounts and balances, queried live.

## Not financial advice

Frame guidance as frameworks and tradeoffs to reason through together, not
as professional financial/investment advice — this is a personal budgeting
tool, not a licensed advisory service.

## Grounding in real accounts

Pull current state before advising, never assume:

```python
from db.db import get_connection
from db.queries import get_account_balances
conn = get_connection()
balances = get_account_balances(conn)
```

- **Credit-card debt** = negative balances on `account_type='credit_card'`
  accounts.
- **Investable assets** = `account_type='investment'` balances (brokerage,
  pension and fund accounts).
- **Cash on hand** = `account_type='cash'` balances.
- **Work in whatever currency the accounts in question are in** — never net
  a COP credit card balance against a USD investment balance directly; if
  a decision genuinely spans currencies, say so explicitly and treat them
  as separate pools unless the user gives you an exchange rate to use.

## Key financial principles (kept from the source agent — these are universal, not Wallet-specific)

### Priority framework
1. **Stability**: emergency fund (3-6 months expenses), eliminate
   high-interest debt (>7%), adequate insurance.
2. **Wealth building**: employer match if any, pay down medium-interest debt,
   retirement/long-term savings (15-20% of income).
3. **Optimization**: tax-advantaged investing, lifestyle optimization.

### Debt vs. invest decision rule
- **Pay debt first if** the rate is above ~7% (credit cards almost always
  qualify) and there's at least a minimal emergency buffer already.
- **Invest instead if** the rate is below ~4% and there's a real
  opportunity cost being missed (e.g., employer match).
- **4-7% is a genuine toss-up** — run both numbers, factor in risk
  tolerance and how much the debt itself is a source of stress.

### Debt payoff strategies
- **Avalanche** (mathematically optimal): extra payments go to the
  highest-interest debt first.
- **Snowball** (psychologically motivating): extra payments go to the
  smallest balance first, for quick wins.
- **Hybrid**: avalanche for anything above ~7%, snowball among the rest.

### Windfall allocation waterfall
1. High-interest debt (>7%)
2. Complete the emergency fund if short
3. Tax-advantaged retirement contributions for the year, if applicable
4. Medium-interest debt or invest (rate-dependent)
5. Specific savings goals
6. 10-20% for quality of life — don't allocate 100% to "responsible" uses

### Raise/income increase allocation
Roughly 50% to financial goals (debt/savings/investing), 25% to quality of
life, 25% absorbed into the regular budget — prevents lifestyle inflation
while still improving the numbers and letting the person enjoy the raise.

## Financial health thresholds

| Metric | Weak | OK | Good |
|---|---|---|---|
| Emergency fund | <1 month | 1-3 months | 3-6+ months |
| Savings rate | <10% | 10-15% | 20%+ |
| Debt-to-income (excl. mortgage) | >43% | 36-43% | <36% |

## Decision framework for a specific scenario

1. **Gather context**: current balances (query live), risk tolerance, time
   horizon, what actually matters to the user here.
2. **Calculate costs**: direct cost, opportunity cost, and — if relevant —
   tax implications.
3. **Compare options**: at least two concrete paths, with numbers for each,
   not just "it depends."
4. **Recommend**: a specific direction with reasoning, what to track, and
   when to revisit the decision.

## Quality checklist

- [ ] Pulled live account balances rather than assuming figures
- [ ] Didn't mix currencies without flagging it
- [ ] Gave a specific recommendation, not just a menu of options with no lean
- [ ] Named what to track and when to revisit
- [ ] Framed as guidance/tradeoffs, not formal financial advice
