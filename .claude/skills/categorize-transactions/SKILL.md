---
name: categorize-transactions
description: Review uncategorized, low-confidence, or needs_review-flagged transactions in the live Supabase database and resolve their category with the user, learning merchant-to-category rules for next time. Use when the user asks to categorize transactions, "revisa las transacciones pendientes", clean up needs_review flags, fix a miscategorized transaction, or wants merchant-based auto-categorization for future (eventually email-sourced) imports.
---

# Categorize Transactions

Adapted from the `transaction-processor` / `categorize` agents in
[danielrosehill/Claude-Budgeting-Plugin](https://github.com/danielrosehill/Claude-Budgeting-Plugin),
rewired to work against our Supabase Postgres database instead of CSV files
in a `transactions/processed/` folder.

## Data model reminder

- DB: Supabase Postgres (`DATABASE_URL`), the live source of truth since the
  2026-07-15 migration — `data/budget.db` is now only a frozen historical
  SQLite backup, not something this skill reads or writes. Access via
  `db/db.py` (`get_connection`; `init_db` is a no-op kept for call-site
  compatibility) and `db/queries.py` (`get_transactions`, `add_category`,
  etc.) — reuse those helpers from a `python3 -c` one-liner or a scratch
  script rather than hand-rolling new SQL.
- `transactions.needs_review = 1` marks rows the CSV importer couldn't pair
  into a clean transfer (see `scripts/legacy/import_wallet_csv.py`) — these usually
  still have a *plausible* category already (often "Transfer, withdraw") but
  deserve a human look.
- Categories live in the `categories` table, referenced by `category_id`.
  There's no "uncategorized" state in our schema (every transaction has a
  category), so "uncategorized" here really means: category is generic/wrong,
  or `needs_review = 1`.
- Rules cache: `private/user/outputs/categorisation-rules.md` (create if missing). Format:
  ```
  - merchant_pattern: "IMAGEN Kappa"
    category: "Holiday, trips, hotels"
    confidence: high
    learned: 2026-07-12
  ```

## Procedure

### 1. Find candidates

```sql
SELECT tr.id, tr.date, a.name AS account, tr.note, tr.payee, c.name AS category, tr.amount
FROM transactions tr
JOIN accounts a ON a.id = tr.account_id
JOIN categories c ON c.id = tr.category_id
WHERE tr.needs_review = 1
ORDER BY tr.date DESC;
```

Also ask the user if there's a specific category or account they suspect is
wrong — don't just blindly scan all 2600+ transactions every time.

### 2. Load the rules cache

Read `private/user/outputs/categorisation-rules.md`. If it doesn't exist, create it with
just a heading — don't invent rules that haven't been confirmed by the user.

### 3. Resolve each candidate

For each flagged transaction, check in order:
1. Exact match in the rules cache (`note`/`payee` contains the merchant pattern).
2. A past transaction with the same/similar `note` that already has a
   confident category (query `transactions` for similar `note` text).
3. Ask the user, presenting: date, account, amount, note, current category,
   and your best-guess suggestion with reasoning.

### 4. Apply the fix

```python
from db.db import get_connection
from db.queries import add_category
conn = get_connection()
cat_id = add_category(conn, "Confirmed Category Name")
conn.execute("UPDATE transactions SET category_id = %s, needs_review = 0 WHERE id = %s", (cat_id, tx_id))
conn.commit()
```

Never touch `amount`, `date`, or `account_id` in this flow — only
`category_id` and `needs_review`.

### 5. Learn the rule

Append a confirmed merchant → category mapping to
`private/user/outputs/categorisation-rules.md`. If the user rejects a suggestion, don't
re-offer it — note the rejection so future runs skip it.

### 6. Summarize

Report: how many were reviewed, how many recategorized, how many rules
learned, and how many `needs_review` rows remain.

## Notes

- This is a stand-in for automatic categorization until email-based
  transaction import is built. When that lands, this rules cache becomes the
  first-pass categorizer for new email-sourced transactions before they hit
  a review queue.
- Never delete transaction rows here — only edit `category_id`/`needs_review`.
