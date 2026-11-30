import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api/client";
import { queryKeys } from "@/lib/api/queryKeys";
import type { Transaction, TransactionListItem } from "@/lib/api/types";
import type { PaymentType, TransactionType } from "@/lib/constants";

// Filtering happens on the server: pages used to download the whole ledger
// (3,000+ rows) and filter it in the browser.
export type TransactionFilters = {
  account_id?: number[]; // matches any
  category_id?: number;
  date_from?: string;
  date_to?: string;
  labels?: string[]; // matches any
  needs_review?: boolean;
  limit?: number;
  offset?: number;
};

// Arrays become repeated params (?account_id=1&account_id=2), which is what
// the API's list parameters expect.
export function toQueryString(filters: Record<string, unknown>): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) {
      for (const item of value) params.append(key, String(item));
    } else {
      params.set(key, String(value));
    }
  }
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

export function useTransactions(filters: TransactionFilters = {}, options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: queryKeys.transactions(filters),
    queryFn: () => apiFetch<TransactionListItem[]>(`/transactions${toQueryString(filters)}`),
    enabled: options.enabled ?? true,
  });
}

export type CreateTransactionInput = {
  account_id: number;
  category_id: number;
  type: TransactionType;
  payment_type: PaymentType;
  amount: number;
  date: string;
  note?: string | null;
  payee?: string | null;
  labels?: string | null;
};

export function useCreateTransaction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateTransactionInput) =>
      apiFetch<Transaction>("/transactions", { method: "POST", body: JSON.stringify(body) }),
    onSuccess: () => {
      // A new transaction moves balances and month totals too, not just the
      // ledger itself.
      queryClient.invalidateQueries({ queryKey: ["transactions"] });
      queryClient.invalidateQueries({ queryKey: ["accountBalances"] });
      queryClient.invalidateQueries({ queryKey: ["monthlyTotals"] });
    },
  });
}
