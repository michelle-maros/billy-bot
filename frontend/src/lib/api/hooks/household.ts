import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api/client";
import { queryKeys } from "@/lib/api/queryKeys";
import type {
  HouseholdBalance,
  HouseholdBudgetStatusRow,
  HouseholdCategorySpend,
  HouseholdConfig,
} from "@/lib/api/types";

// Names, partner ledger accounts and each currency's last-settlement date, as
// stored in the database (household_* tables) — replaces the values that used
// to be hard-coded in lib/constants.ts and went stale after every settlement.
export function useHouseholdConfig() {
  return useQuery({
    queryKey: queryKeys.householdConfig,
    queryFn: () => apiFetch<HouseholdConfig>("/household/config"),
  });
}

function dateQuery(dateFrom?: string, dateTo?: string): string {
  const params = new URLSearchParams();
  if (dateFrom) params.set("date_from", dateFrom);
  if (dateTo) params.set("date_to", dateTo);
  const qs = params.toString();
  return qs ? `&${qs}` : "";
}

export function useHouseholdBalance(currency: string, dateFrom?: string, dateTo?: string) {
  return useQuery({
    queryKey: queryKeys.householdBalance(currency, dateFrom, dateTo),
    queryFn: () =>
      apiFetch<HouseholdBalance>(
        `/household/balance?currency=${currency}${dateQuery(dateFrom, dateTo)}`,
      ),
    enabled: !!currency,
  });
}

export function useHouseholdSpendByCategory(currency: string, dateFrom?: string, dateTo?: string) {
  return useQuery({
    queryKey: queryKeys.householdSpendByCategory(currency, dateFrom, dateTo),
    queryFn: () =>
      apiFetch<HouseholdCategorySpend[]>(
        `/household/spend_by_category?currency=${currency}${dateQuery(dateFrom, dateTo)}`,
      ),
    enabled: !!currency,
  });
}

// The household budget vs. the couple's full shared spend this month.
export function useHouseholdBudgetStatus() {
  return useQuery({
    queryKey: queryKeys.householdBudgetStatus,
    queryFn: () => apiFetch<HouseholdBudgetStatusRow[]>("/household/budget_status"),
  });
}
