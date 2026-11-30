// Keep in sync with db/queries.py.
export const LABEL_SHARED_COUPLE = "shared-couple";
// A couple expense already settled directly between them (see
// db.queries.LABEL_SHARED_COUPLE_SETTLED) — still "ours" for spend
// analysis, but not halved again nor counted in the running balance.
export const LABEL_SHARED_COUPLE_SETTLED = "shared-couple-settled";
export const SHARED_COUPLE_LABELS = new Set([LABEL_SHARED_COUPLE, LABEL_SHARED_COUPLE_SETTLED]);
// The partner's ledger account names and each currency's settlement date come
// from GET /household/config (useHouseholdConfig), not from constants here.

export const ACCOUNT_TYPES = ["cash", "credit_card", "investment"] as const;
export type AccountType = (typeof ACCOUNT_TYPES)[number];

export const CURRENCIES = ["COP", "USD", "EUR", "MXN", "PEN"] as const;

export const TRANSACTION_TYPES = ["expense", "income"] as const;
export type TransactionType = (typeof TRANSACTION_TYPES)[number];

export const PAYMENT_TYPES = ["cash", "credit_card", "transfer"] as const;
export type PaymentType = (typeof PAYMENT_TYPES)[number];
