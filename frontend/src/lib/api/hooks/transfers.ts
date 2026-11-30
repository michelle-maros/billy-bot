import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api/client";
import { queryKeys } from "@/lib/api/queryKeys";
import { toQueryString } from "@/lib/api/hooks/transactions";
import type { TransferListItem } from "@/lib/api/types";

export type TransferFilters = {
  account_id?: number[]; // matches either side of the transfer
  date_from?: string;
  date_to?: string;
  limit?: number;
  offset?: number;
};

export function useTransfers(filters: TransferFilters = {}, options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: queryKeys.transfers(filters),
    queryFn: () => apiFetch<TransferListItem[]>(`/transfers${toQueryString(filters)}`),
    enabled: options.enabled ?? true,
  });
}

export type CreateTransferInput = {
  from_account_id: number;
  to_account_id: number;
  from_amount: number;
  to_amount: number;
  date: string;
  note?: string | null;
};

export function useCreateTransfer() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateTransferInput) =>
      apiFetch("/transfers", { method: "POST", body: JSON.stringify(body) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["transfers"] });
      queryClient.invalidateQueries({ queryKey: ["accountBalances"] });
    },
  });
}
