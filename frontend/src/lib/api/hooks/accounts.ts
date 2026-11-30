import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api/client";
import { queryKeys } from "@/lib/api/queryKeys";
import type { Account, AccountBalance } from "@/lib/api/types";
import type { AccountType } from "@/lib/constants";

export function useAccounts() {
  return useQuery({
    queryKey: queryKeys.accounts,
    queryFn: () => apiFetch<Account[]>("/accounts"),
  });
}

// Every account, archived included — only used to look up display names
// (accounts.name_en) for rows that may point at an archived account.
export function useAllAccounts(enabled = true) {
  return useQuery({
    queryKey: [...queryKeys.accounts, "all"] as const,
    queryFn: () => apiFetch<Account[]>("/accounts?include_archived=true"),
    enabled,
    staleTime: 5 * 60 * 1000,
  });
}

export function useAccountBalances(excludeNetWorth = false, includeArchived = false) {
  return useQuery({
    queryKey: queryKeys.accountBalances(excludeNetWorth, includeArchived),
    queryFn: () =>
      apiFetch<AccountBalance[]>(
        `/account_balances?exclude_net_worth=${excludeNetWorth}&include_archived=${includeArchived}`,
      ),
  });
}

export type CreateAccountInput = {
  name: string;
  currency: string;
  account_type: AccountType;
};

export function useCreateAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateAccountInput) =>
      apiFetch<Account>("/accounts", { method: "POST", body: JSON.stringify(body) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts });
      queryClient.invalidateQueries({ queryKey: ["accountBalances"] });
    },
  });
}

export type UpdateAccountInput = {
  id: number;
  account_type?: AccountType;
  is_archived?: boolean;
};

export function useUpdateAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...fields }: UpdateAccountInput) =>
      apiFetch<Account>(`/accounts/${id}`, { method: "PATCH", body: JSON.stringify(fields) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.accounts });
      queryClient.invalidateQueries({ queryKey: ["accountBalances"] });
    },
  });
}
