// Centralized so create/update mutations invalidate the right things without
// retyping key arrays (and risking a typo that silently skips a refetch).
export const queryKeys = {
  accounts: ["accounts"] as const,
  accountBalances: (excludeNetWorth?: boolean, includeArchived?: boolean) =>
    ["accountBalances", { excludeNetWorth, includeArchived }] as const,
  categories: ["categories"] as const,
  transactions: (filters?: Record<string, unknown>) => ["transactions", filters ?? {}] as const,
  transfers: (filters?: Record<string, unknown>) => ["transfers", filters ?? {}] as const,
  householdConfig: ["householdConfig"] as const,
  monthlyTotals: (currency?: string) => ["monthlyTotals", { currency }] as const,
  budgets: ["budgets"] as const,
  budgetStatus: ["budgetStatus"] as const,
  loans: (includeArchived?: boolean) => ["loans", { includeArchived }] as const,
  investmentPolicies: (includeArchived?: boolean) =>
    ["investmentPolicies", { includeArchived }] as const,
  investmentPolicy: (policyId: number | null) => ["investmentPolicy", policyId] as const,
  policyPayments: (policyId: number | null) => ["policyPayments", policyId] as const,
  policyValues: (policyId: number | null) => ["policyValues", policyId] as const,
  householdBudgetStatus: ["householdBudgetStatus"] as const,
  householdBalance: (currency: string, dateFrom?: string, dateTo?: string) =>
    ["householdBalance", { currency, dateFrom, dateTo }] as const,
  householdSpendByCategory: (currency: string, dateFrom?: string, dateTo?: string) =>
    ["householdSpendByCategory", { currency, dateFrom, dateTo }] as const,
  spendByCategory: (currency?: string, dateFrom?: string, dateTo?: string) =>
    ["spendByCategory", { currency, dateFrom, dateTo }] as const,
};
