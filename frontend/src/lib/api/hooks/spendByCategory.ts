import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api/client";
import { queryKeys } from "@/lib/api/queryKeys";
import type { SpendByCategoryRow } from "@/lib/api/types";

export function useSpendByCategory(currency?: string, dateFrom?: string, dateTo?: string) {
  const params = new URLSearchParams();
  if (currency) params.set("currency", currency);
  if (dateFrom) params.set("date_from", dateFrom);
  if (dateTo) params.set("date_to", dateTo);
  const qs = params.toString();

  return useQuery({
    queryKey: queryKeys.spendByCategory(currency, dateFrom, dateTo),
    queryFn: () => apiFetch<SpendByCategoryRow[]>(`/spend_by_category${qs ? `?${qs}` : ""}`),
  });
}
