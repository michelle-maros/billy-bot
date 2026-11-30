import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api/client";
import { queryKeys } from "@/lib/api/queryKeys";
import type { Budget, BudgetStatusRow } from "@/lib/api/types";

export function useBudgets() {
  return useQuery({
    queryKey: queryKeys.budgets,
    queryFn: () => apiFetch<Budget[]>("/budgets"),
  });
}

export function useBudgetStatus() {
  return useQuery({
    queryKey: queryKeys.budgetStatus,
    queryFn: () => apiFetch<BudgetStatusRow[]>("/budget_status"),
  });
}

export type UpsertBudgetInput = {
  category_id: number;
  currency: string;
  monthly_amount: number;
  effective_month?: string;
};

export function useUpsertBudget() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: UpsertBudgetInput) =>
      apiFetch<Budget>("/budgets", { method: "POST", body: JSON.stringify(body) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.budgets });
      queryClient.invalidateQueries({ queryKey: queryKeys.budgetStatus });
    },
  });
}

export function useDeleteBudget() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (budgetId: number) => apiFetch<void>(`/budgets/${budgetId}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.budgets });
      queryClient.invalidateQueries({ queryKey: queryKeys.budgetStatus });
    },
  });
}
