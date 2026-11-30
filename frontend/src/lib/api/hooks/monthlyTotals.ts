import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api/client";
import { queryKeys } from "@/lib/api/queryKeys";
import type { MonthlyTotal } from "@/lib/api/types";

export function useMonthlyTotals(currency?: string) {
  return useQuery({
    queryKey: queryKeys.monthlyTotals(currency),
    queryFn: () => apiFetch<MonthlyTotal[]>(`/monthly_totals${currency ? `?currency=${currency}` : ""}`),
  });
}
