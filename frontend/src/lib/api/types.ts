// TS mirrors of the Pydantic/response shapes actually used by Resumen and
// Transacciones. Not a full port of api/main.py's models — extend as more
// pages get built.
import type { AccountType, PaymentType, TransactionType } from "@/lib/constants";

export type Account = {
  id: number;
  name: string;
  currency: string;
  account_type: AccountType;
  is_archived: number; // Postgres integer boolean column: 0 | 1
  // Per-account rules and display name, set with scripts/seed_rules.py.
  gmf_group: string | null;
  is_event_account: boolean;
  notification_aliases: string[] | null;
  aliases: string[] | null;
  name_en: string | null;
};

export type AccountBalance = {
  account_id: number;
  name: string;
  currency: string;
  account_type: AccountType;
  balance: number;
  is_archived: number;
};

export type Category = {
  id: number;
  name: string;
  parent_id: number | null;
  spending_type: "must" | "need" | "want" | null;
  display_name: string;
  exclude_from_personal_spend: boolean;
  name_es: string | null; // Spanish name for categories translations.py doesn't know
  agent_hint: string | null;
};

// GET /transactions rows — account/category already resolved to names.
export type TransactionListItem = {
  id: number;
  date: string;
  account: string;
  currency: string;
  category_group: string;
  category: string;
  type: TransactionType;
  payment_type: PaymentType;
  amount: number;
  note: string | null;
  payee: string | null;
  labels: string | null;
  source: string;
  needs_review: number;
};

// GET /transactions/{id}, POST/PATCH /transactions responses — raw ids.
export type Transaction = {
  id: number;
  account_id: number;
  category_id: number;
  type: TransactionType;
  payment_type: PaymentType;
  amount: number;
  date: string;
  note: string | null;
  payee: string | null;
  labels: string | null;
  source: string;
  needs_review: number;
  created_at: string;
};

// GET /transfers rows — accounts already resolved to names.
export type TransferListItem = {
  id: number;
  date: string;
  from_account: string;
  to_account: string;
  from_amount: number;
  from_currency: string;
  to_amount: number;
  to_currency: string;
  note: string | null;
  source: string;
};

export type MonthlyTotal = {
  month: string; // 'YYYY-MM'
  currency: string;
  income: number;
  expense: number;
};

export type Budget = {
  id: number;
  category: string;
  category_id: number;
  currency: string;
  monthly_amount: number;
  effective_month: string; // 'YYYY-MM'
};

// GET /budget_status rows — current month's spend vs. the budget in force.
export type BudgetStatusRow = {
  category: string;
  currency: string;
  monthly_amount: number;
  effective_month: string;
  spent: number;
};

// GET /household/budget_status rows — the couple's full shared spend this
// month vs. the household budget (not halved, unlike BudgetStatusRow).
export type HouseholdBudgetStatusRow = {
  category_id: number;
  category: string;
  currency: string;
  monthly_amount: number;
  spent: number;
};

// Mirrors db/queries.py's loan_amortization_status() — computed on every
// GET /loans read, not stored.
export type LoanStatus = {
  monthly_payment: number;
  total_monthly_cost: number;
  months_elapsed: number;
  months_remaining: number;
  remaining_balance: number;
  principal_paid: number;
  interest_paid: number;
  progress_pct: number;
};

export type Loan = {
  id: number;
  name: string;
  currency: string;
  principal: number;
  monthly_rate: number;
  term_months: number;
  monthly_insurance: number;
  start_date: string;
  note: string | null;
  is_active: number; // Postgres integer boolean column: 0 | 1
  created_at: string;
  status: LoanStatus;
};

// Mirrors db/queries.py's policy_status() — attached on GET/POST/PATCH of a
// single policy, but deliberately NOT on the list endpoint (would be an N+1:
// two extra queries per policy). Every field that depends on a missing
// input (no value reading yet, no illustration loaded) comes back null
// rather than 0 — render that as "—", not a zero.
export type PolicyStatus = {
  total_contributed: number;
  payments_count: number;
  current_value: number | null;
  value_as_of: string | null; // 'YYYY-MM-DD'
  value_age_days: number | null;
  value_is_stale: boolean;
  gain_abs: number | null;
  gain_pct: number | null;
  annual_return: number | null;
  months_elapsed: number | null;
  months_to_maturity: number | null;
  progress_pct: number | null;
  expected_contributions: number | null;
  expected_contributions_source: "plan" | "current_premium" | null;
  contribution_adherence_pct: number | null;
  projected_value_now: number | null;
  vs_plan_pct: number | null;
};

export type InvestmentPolicy = {
  id: number;
  name: string;
  provider: string | null;
  policy_number: string | null;
  currency: string;
  start_date: string;
  maturity_date: string | null;
  monthly_premium: number;
  expected_payout: number | null;
  category_id: number | null;
  note: string | null;
  is_active: number;
  created_at: string;
};

// GET /investment_policies/{id}, POST/PATCH responses — list responses don't
// carry `status`.
export type InvestmentPolicyWithStatus = InvestmentPolicy & { status: PolicyStatus };

export type PolicyPayment = {
  id: number;
  policy_id: number;
  payment_date: string;
  amount: number;
  source: "manual" | "ledger";
  note: string | null;
};

export type PolicyValueKind = "actual" | "projected" | "projected_min" | "projected_max";

export type PolicyValue = {
  id: number;
  policy_id: number;
  as_of_date: string;
  kind: PolicyValueKind;
  value: number;
  projected_contributions: number | null;
  note: string | null;
};

// GET /household/balance — one currency at a time, never summed.
export type HouseholdBalance = {
  currency: string;
  total: number;
  fair_share: number;
  net: number;
  owed_amount: number;
  owner_paid: number;
  partner_paid: number;
  owed_by_role: "owner" | "partner" | null;
};

// GET /household/config
export type HouseholdConfig = {
  owner_name: string;
  partner_name: string;
  base_currency: string | null;
  ledger_accounts: Record<string, string>; // currency -> partner's virtual account
  tracking_start: Record<string, string>; // currency -> 'YYYY-MM-DD' ('' = never settled)
};

// GET /household/spend_by_category rows.
export type HouseholdCategorySpend = {
  category: string;
  total: number;
};

// GET /spend_by_category rows — unlike the household variant, this one
// still carries `currency` in the response even when the request filtered
// to one (spend_by_category's SQL always selects+groups by a.currency).
export type SpendByCategoryRow = {
  category: string;
  currency: string;
  total: number;
};
