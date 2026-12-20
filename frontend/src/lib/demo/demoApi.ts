// Stand-in for the backend in demo mode (see isDemo.ts). Everything here is
// invented: names, amounts and merchants are not anyone's real data. GETs for
// the pages that exist return realistic shapes. Unknown GETs return [] and
// writes are accepted but not stored, so forms "work" without persisting.
import type {
  Account,
  AccountBalance,
  Budget,
  BudgetStatusRow,
  Category,
  HouseholdBalance,
  HouseholdBudgetStatusRow,
  HouseholdCategorySpend,
  HouseholdConfig,
  InvestmentPolicyWithStatus,
  Loan,
  MonthlyTotal,
  SpendByCategoryRow,
  TransactionListItem,
  TransferListItem,
} from "@/lib/api/types";

const now = new Date();
const pad = (n: number) => String(n).padStart(2, "0");
const MONTH = `${now.getFullYear()}-${pad(now.getMonth() + 1)}`;
// Never later than today, so the demo shows no future-dated transactions.
const day = (d: number) => `${MONTH}-${pad(Math.min(d, 28, now.getDate()))}T12:00:00.000Z`;
const monthsAgo = (n: number) => {
  const d = new Date(now.getFullYear(), now.getMonth() - n, 1);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
};

const accounts: Account[] = [
  { id: 1, name: "Main - Euro", currency: "EUR", account_type: "cash" },
  { id: 2, name: "Savings - Euro", currency: "EUR", account_type: "cash" },
  { id: 3, name: "Salary - Pesos", currency: "COP", account_type: "cash" },
  { id: 4, name: "Credit Card - Pesos", currency: "COP", account_type: "credit_card" },
  { id: 5, name: "Brokerage - Dollars", currency: "USD", account_type: "investment" },
  { id: 6, name: "Partner - Household EUR", currency: "EUR", account_type: "cash" },
].map((a) => ({
  ...a,
  account_type: a.account_type as Account["account_type"],
  is_archived: 0,
  gmf_group: null,
  is_event_account: false,
  notification_aliases: null,
  aliases: null,
  name_en: null,
}));

const balances: AccountBalance[] = [
  [1, 2480.5], [2, 5200], [3, 6_450_000], [4, -1_280_000], [5, 3150.75],
].map(([id, balance]) => {
  const a = accounts.find((x) => x.id === id)!;
  return { account_id: a.id, name: a.name, currency: a.currency, account_type: a.account_type, balance, is_archived: 0 };
});

const cat = (id: number, name: string, parent_id: number | null, spending_type: Category["spending_type"] = null): Category => ({
  id, name, parent_id, spending_type, display_name: parent_id ? `${categories_parent(parent_id)} > ${name}` : name,
  exclude_from_personal_spend: false, name_es: null, agent_hint: null,
});
const PARENTS: Record<number, string> = {
  10: "Food & Dining", 20: "Entertainment & Leisure", 30: "Transportation", 40: "Home",
  60: "Shopping", 61: "Health & Medical", 62: "Subscriptions & Software", 63: "Insurance & Debt",
};
function categories_parent(id: number) { return PARENTS[id]; }
const categories: Category[] = [
  cat(10, "Food & Dining", null), cat(11, "Groceries", 10, "need"), cat(12, "Restaurants", 10, "want"), cat(13, "Coffee shops", 10, "want"),
  cat(20, "Entertainment & Leisure", null), cat(21, "Nightlife & parties", 20, "want"), cat(22, "Movies & culture", 20, "want"),
  cat(30, "Transportation", null), cat(31, "Rideshare & taxi", 30, "want"), cat(32, "Public transit", 30, "need"),
  cat(40, "Home", null), cat(41, "Home goods & maintenance", 40, "need"), cat(42, "Cleaning services", 40, "need"),
  cat(50, "Salary & invoices", null),
  cat(60, "Shopping", null), cat(64, "Clothing & footwear", 60, "want"), cat(65, "Gifts given", 60, "want"),
  cat(61, "Health & Medical", null), cat(66, "Doctor & exams", 61, "need"), cat(67, "Phone & internet", 40, "need"),
  cat(62, "Subscriptions & Software", null), cat(68, "Apps & streaming", 62, "want"), cat(69, "Software & tools", 62, "want"),
  cat(63, "Insurance & Debt", null), cat(70, "Life insurance", 63, "must"), cat(71, "Loan payments", 63, "must"),
  cat(72, "Property tax", 63, "must"), cat(73, "Health & travel insurance", 63, "must"),
];
const catName = (id: number) => categories.find((c) => c.id === id)!.name;
const catGroup = (id: number) => {
  const c = categories.find((x) => x.id === id)!;
  return c.parent_id ? catName(c.parent_id) : c.name;
};

type Tx = [id: number, day: number, account: number, category: number, type: "expense" | "income", amount: number, payee: string, labels?: string];
const txRows: Tx[] = [
  [1, 25, 1, 50, "income", 2200, "Employer"],
  [2, 24, 1, 12, "expense", 28.5, "Corner Bistro", "shared-couple"],
  [3, 23, 6, 11, "expense", 61.2, "Market", "shared-couple"],
  [4, 21, 1, 31, "expense", 13.35, "Ride app"],
  [5, 20, 1, 21, "expense", 40, "Night Club", "shared-couple"],
  [6, 18, 1, 11, "expense", 74.8, "Supermarket", "shared-couple"],
  [7, 15, 2, 42, "expense", 35, "Cleaner", "shared-couple"],
  [8, 12, 1, 41, "expense", 26.79, "Hardware store", "shared-couple"],
  [9, 9, 1, 32, "expense", 11.4, "Metro"],
  [10, 5, 6, 12, "expense", 52, "Trattoria", "shared-couple"],
  [11, 3, 1, 22, "expense", 17, "Cinema"],
];
const transactions: TransactionListItem[] = txRows.map(([id, d, aid, cid, type, amount, payee, labels]) => ({
  id, date: day(d), account: accounts.find((a) => a.id === aid)!.name, currency: accounts.find((a) => a.id === aid)!.currency,
  category_group: catGroup(cid), category: catName(cid), type, payment_type: "cash", amount, note: null, payee,
  labels: labels ?? null, source: "demo", needs_review: 0,
}));

const transfers: TransferListItem[] = [{
  id: 1, date: day(19), from_account: "Salary - Pesos", to_account: "Main - Euro", from_amount: 4_000_000, from_currency: "COP",
  to_amount: 980, to_currency: "EUR", note: "Monthly conversion", source: "demo",
}];

const monthlyTotals: MonthlyTotal[] = [5, 4, 3, 2, 1, 0].flatMap((n, i) => [
  { month: monthsAgo(n), currency: "EUR", income: 2200, expense: 1500 + i * 55 },
  { month: monthsAgo(n), currency: "COP", income: 7_800_000, expense: 3_100_000 + i * 90_000 },
]);

// Personal budgets in two currencies, like the real page: euro ones for daily
// life, peso ones for what is paid in pesos, plus rows with a 0 limit (a
// currency that is not used for that category). [category, currency, limit, spent]
const budgetRows: [number, string, number, number][] = [
  [11, "EUR", 220, 137.2], [12, "EUR", 125, 104], [13, "EUR", 15, 3.05], [21, "EUR", 70, 41.6],
  [22, "EUR", 20, 17], [31, "EUR", 15, 13.35], [32, "EUR", 20, 11.4], [41, "EUR", 50, 28.6],
  [64, "EUR", 100, 78.75], [65, "EUR", 40, 0], [66, "EUR", 20, 4.4], [67, "EUR", 15, 0],
  [68, "COP", 160000, 30500], [69, "COP", 35000, 31500], [70, "COP", 650498, 0], [71, "COP", 395000, 0],
  [72, "COP", 270833, 0], [73, "COP", 168155, 0], [67, "COP", 0, 55668],
  [11, "COP", 0, 0], [12, "COP", 0, 0], [21, "COP", 0, 0], [31, "COP", 0, 0], [41, "COP", 0, 0], [64, "COP", 0, 0],
];
const budgets: Budget[] = budgetRows.map(([category_id, currency, monthly_amount], i) => ({
  id: i + 1, category: catName(category_id), category_id, currency, monthly_amount, effective_month: MONTH,
}));
const budgetStatus: BudgetStatusRow[] = budgetRows.map(([category_id, currency, monthly_amount, spent]) => ({
  category: catName(category_id), currency, monthly_amount, effective_month: MONTH, spent,
}));
const personalSpent: Record<string, number> = Object.fromEntries(
  budgetRows.filter((r) => r[1] === "EUR" && r[3] > 0).map((r) => [catName(r[0]), r[3]]),
);

const householdBudgets: [number, number, number][] = [
  [11, 450, 265.29], [12, 165, 132.07], [21, 80, 40], [22, 25, 0], [31, 15, 12], [41, 150, 26.79], [42, 85, 90],
];
const householdBudgetStatus: HouseholdBudgetStatusRow[] = householdBudgets.map(([category_id, monthly_amount, spent]) => ({
  category_id, category: catName(category_id), currency: "EUR", monthly_amount, spent,
}));

const householdConfig: HouseholdConfig = {
  owner_name: "Alex", partner_name: "Sam", base_currency: "EUR",
  ledger_accounts: { EUR: "Partner - Household EUR" }, tracking_start: { EUR: `${MONTH}-01` },
};
const householdBalance = (currency: string): HouseholdBalance =>
  currency === "EUR"
    ? { currency, total: 588.34, fair_share: 294.17, net: 8.33, owed_amount: 8.33, owner_paid: 302.5, partner_paid: 285.84, owed_by_role: "partner" }
    : { currency, total: 0, fair_share: 0, net: 0, owed_amount: 0, owner_paid: 0, partner_paid: 0, owed_by_role: null };
const householdSpend: HouseholdCategorySpend[] = householdBudgetStatus
  .filter((r) => r.spent > 0).map((r) => ({ category: r.category, total: r.spent })).sort((a, b) => b.total - a.total);

const spendByCategory: SpendByCategoryRow[] = Object.entries(personalSpent).map(([category, total]) => ({ category, currency: "EUR", total }));

const loans: Loan[] = [{
  id: 1, name: "Family loan (my share)", currency: "COP", principal: 20_000_000, monthly_rate: 0.01, term_months: 60,
  monthly_insurance: 15_000, start_date: `${monthsAgo(10)}-01`, note: null, is_active: 1, created_at: day(1),
  status: { monthly_payment: 444_900, total_monthly_cost: 459_900, months_elapsed: 10, months_remaining: 50, remaining_balance: 17_100_000, principal_paid: 2_900_000, interest_paid: 1_650_000, progress_pct: 0.145 },
}];

const policy: InvestmentPolicyWithStatus = {
  id: 1, name: "Long-term policy", provider: "Demo Insurance", policy_number: "DEMO-001", currency: "USD", start_date: "2020-01-01",
  maturity_date: "2040-01-01", monthly_premium: 120, expected_payout: 60_000, category_id: null, note: null, is_active: 1, created_at: day(1),
  status: {
    total_contributed: 9000, payments_count: 75, current_value: 7400, value_as_of: `${MONTH}-01`, value_age_days: 25, value_is_stale: false,
    gain_abs: -1600, gain_pct: -0.178, annual_return: null, months_elapsed: 75, months_to_maturity: 165, progress_pct: 0.31,
    expected_contributions: 9000, expected_contributions_source: "plan", contribution_adherence_pct: 1, projected_value_now: 7800, vs_plan_pct: -0.051,
  },
};

export async function demoFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const method = (init?.method ?? "GET").toUpperCase();
  const url = new URL(path, "http://demo.local");
  const p = url.pathname;
  const currency = url.searchParams.get("currency") ?? "EUR";
  await new Promise((r) => setTimeout(r, 120)); // so loading states are visible too

  if (method !== "GET") {
    console.info(`[demo] ${method} ${path} accepted but not stored`);
    return (init?.body ? JSON.parse(String(init.body)) : undefined) as T;
  }

  const routes: Record<string, unknown> = {
    "/accounts": accounts, "/account_balances": balances, "/categories": categories, "/transactions": transactions,
    "/transfers": transfers, "/monthly_totals": monthlyTotals.filter((m) => !url.searchParams.get("currency") || m.currency === currency),
    "/budgets": budgets, "/budget_status": budgetStatus, "/household/budget_status": householdBudgetStatus,
    "/household/config": householdConfig, "/household/balance": householdBalance(currency),
    "/household/spend_by_category": currency === "EUR" ? householdSpend : [],
    "/spend_by_category": spendByCategory, "/loans": loans,
    "/investment_policies": [{ ...policy, status: undefined }],
    "/investment_policies/1": policy, "/investment_policies/1/payments": [], "/investment_policies/1/values": [],
  };
  if (p in routes) return routes[p] as T;
  console.warn(`[demo] no demo data for GET ${p}, returning []`);
  return [] as T;
}
