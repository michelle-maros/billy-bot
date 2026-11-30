import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api/client";
import { queryKeys } from "@/lib/api/queryKeys";
import type { Loan } from "@/lib/api/types";

export function useLoans(includeArchived = false) {
  return useQuery({
    queryKey: queryKeys.loans(includeArchived),
    queryFn: () => apiFetch<Loan[]>(`/loans?include_archived=${includeArchived}`),
  });
}

export type CreateLoanInput = {
  name: string;
  currency: string;
  principal: number;
  monthly_rate: number;
  term_months: number;
  monthly_insurance: number;
  start_date: string;
  note?: string | null;
};

export function useCreateLoan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateLoanInput) =>
      apiFetch<Loan>("/loans", { method: "POST", body: JSON.stringify(body) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["loans"] });
    },
  });
}

export type UpdateLoanInput = {
  id: number;
  is_active?: boolean;
};

export function useUpdateLoan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...fields }: UpdateLoanInput) =>
      apiFetch<Loan>(`/loans/${id}`, { method: "PATCH", body: JSON.stringify(fields) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["loans"] });
    },
  });
}
