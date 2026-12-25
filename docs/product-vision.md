# BillyBot product vision

> Product north star: enable people to understand, plan and grow their wealth, independently or together, without losing clarity about ownership, cash flow or privacy.

This is the long-term direction, not a description of capabilities already implemented. Use it when scoping improvements, choosing data models, or making architecture decisions. Start with a two-person household as the MVP; preserve a path to individuals, couples and families with more than two members.

## Product principles

- **One product, one codebase.** Maintain a canonical repository and shared release path, not separate forks or bespoke deployments per person. Users have independent logins; they do not need repository, database or deployment access to use the app.
- **Personal by default, shared by explicit choice.** Every user owns a private financial space. A person may additionally belong to zero or more shared spaces (couple, family or other household). Membership and capabilities belong to each space, not to an arbitrary global "owner" or "partner" role.
- **My finances / Our finances.** The same product provides personal and shared experiences: accounts, movements, net worth, cash flow, budgets, goals and reports. Private assets, income, liabilities, investments, notes and balances are not exposed through shared membership; consolidated wealth is opt-in and limited to explicitly shared records or summaries.
- **Financial truth before UI.** Distinguish ownership, payer, beneficiaries, expense allocation, cash movement and reimbursement. Do not duplicate economic expenses or count settlements as consumption or salary. Preserve each currency separately unless a reporting conversion explicitly identifies its FX rate and date.
- **Simple now, extensible later.** Deliver the smallest end-to-end slice safely. Do not build every future feature upfront, but never entrench a hard-coded pair, global lookup, or fixed 50/50 assumption in a new abstraction.

## Target experience

| Capability | Personal space | Shared space |
| --- | --- | --- |
| Accounts / transactions | Owner's actual balances and movements | Shared accounts if explicitly created; shared expense details and contributions |
| Wealth | Individual assets, liabilities, investments and net worth by currency | Only jointly owned or deliberately shared wealth; avoid double counting |
| Budgets | Category/currency limits, effective periods, own consumption plus allocated shared share | Total shared spend, category limits and period, contributions as appropriate |
| Goals | Private savings or investment targets | Target amount/currency/date, agreed funding plan, individual contributions, progress and projected completion |
| Reports | Personal financial health and progress | Shared spend, savings progress, allocation and settlements |
| Access | Owner | Current authorized members, according to scoped permissions |

An individual can use the personal space without creating a household or inviting another user. Each household may have two or more members, potentially with different roles/permissions. Members can join or leave without sacrificing personal history or leaking the data of another space.

## Target data and authorization model

These are conceptual boundaries, not a mandated schema or database migration:

- `profiles`: app identity backed by Supabase Auth's stable user ID; personal preferences.
- `spaces` and `space_memberships`: personal and shared space identity, membership state, permissions and lifecycle. A household is a shared space; the number of participants is not fixed.
- Accounts, transactions, transfers, personal budgets, loans, investment policies and related records must have unambiguous owner/space scope. Scope unique constraints, lookups, foreign keys and aggregate queries accordingly.
- `shared_expenses` and `expense_splits`: one economic expense, payer (or payment records), beneficiaries and per-member amounts. Model 50/50, equal N-way, percentage or amount splits through explicit allocations; optionally offer income-proportional presets without exposing private income. Store agreed allocation amounts for historical reproducibility. Round deterministically and require splits to sum to the shared expense.
- `settlements`: reimbursement/payment events reduce inter-member claims and reflect real cash movements, not additional expense or income. Keep historical cost allocations independent of settlement timing.
- Budgets belong to a financial space and have currency, category, time period/effective date and limit. Shared budgets measure total shared consumption; personal budgets measure the member's allocated consumption. Expenses excluded from a budget can still belong to the financial history.
- `goals` and `goal_contributions`: scope to personal or shared space, with target, currency, due date, agreed contribution plan, actual contribution ledger, progress and forecast. Funding a goal is not consumption. Link funding to existing transfers/accounts where applicable; never count a goal balance as additional wealth on top of the backing account.
- Common category taxonomy may be shared as reference data; personal custom categories, preferences and budgets remain scoped. Shared spaces can use a common taxonomy without reading anyone's private custom data.

Authentication is not authorization. Resolve a request's actor from a verified JWT or the trusted Telegram chat-to-user mapping; never accept an arbitrary user identity from an untrusted request body. Route all clients through the same authorization-aware application/data services. Enforce membership and resource ownership for reads, writes, aggregates, ID lookups, exports and bot context. Use a least-privilege application DB role, appropriately scoped Row Level Security or equivalently enforced database access, and prevent privileged views or functions from bypassing the intended policies. Protect pooled connection request identity and client-side cache isolation.

Project administrators and privileged database operators may retain technical access as an operational reality; ordinary app users must not be granted those privileges. Do not expose a bank account's private balance, unrelated notes, credential or account identifiers in a shared expense projection. Private configuration, secrets and financial records never belong in the repository.

## Accounting example (illustrative, not user data)

Two members share a 100 EUR expense equally; one pays the entire 100 EUR from a personal account. The payer's bank balance decreases by 100 EUR; both personal consumption reports count 50 EUR; shared spend counts 100 EUR once; the second member owes 50 EUR until settlement. When reimbursed, the two real bank balances change and the amount owed disappears; historical personal consumption and shared spend do not change. For three members, the same model works with three allocation rows that sum to 100 EUR.

A shared savings goal with a 1,000 EUR target is separate from the account holding the savings. A contribution of 100 EUR increases funded progress, but the transfer is not spending and the contribution must not create another 100 EUR of net worth.

## Delivery roadmap (adapt as evidence evolves)

1. **Foundation / isolation.** Introduce profiles, spaces and membership; migrate existing records to the appropriate personal space; make authorization mandatory across every route, query, aggregate and integration. Keep signup/invitations gated until cross-user tests pass.
2. **Two-person MVP.** Enable a second login and shared space, retaining existing single-user UI wherever possible. Separate personal dashboards and actual account balances; migrate legacy shared-transaction labels, partner virtual ledgers and settlement history into explicit payer/split records. Support equal splits and correct reconciliation without inventing historical personal bank balances. Ensure the old personal and household reports reconcile with the new model; distinguish legacy already-settled share-only amounts from full expenses, flag ambiguity rather than guessing.
3. **Shared planning.** Scope existing household budgets to spaces and effective periods; add personal and shared savings goals with contribution plans, actual progress and funding transfers. Add configurable allocation rules. Provide the same planning features for a solo user without requiring a shared space.
4. **Family readiness.** Expand invitations, membership lifecycle, roles and permissions, multiple concurrent shared spaces, N-way allocations, jointly owned accounts/assets and authorized reporting. Test three or more members, membership removal and users belonging to multiple spaces.
5. **Wealth management.** Build on trustworthy personal/shared net worth, debt, investment and cash-flow data with forecasting, allocation analysis, goals and opt-in consolidated reporting. Prioritize insights and planning rather than acting as an investment adviser or moving money automatically.

Before each migration, back up and test against synthetic/sanitized data, compare per-currency balances, totals and budget allocations, and verify rollback. Use at least two distinct users and unrelated households in negative authorization tests; exercise HTTP endpoints, direct ID access, bot reads/writes, cached sessions, settlement and reports. Do not enable another real user's access before checks pass.

## Improvement planning checklist

Every feature proposal should answer:

1. Which space(s) is it for, and who can see or change the data?
2. Does it work for a solo user, two members and potentially more than two without special-casing actual people?
3. Is ownership distinguishable from payer, allocation, sharing and cash movement?
4. Are currency, dates, historical totals, privacy, permissions and reconciliation preserved?
5. Does this change advance the product vision with the smallest safe, testable increment?

When in doubt, keep the feature private by default and do not silently broaden access or introduce a second source of truth.
