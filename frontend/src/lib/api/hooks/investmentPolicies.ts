import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api/client";
import { queryKeys } from "@/lib/api/queryKeys";
import type {
  InvestmentPolicy,
  InvestmentPolicyWithStatus,
  PolicyPayment,
  PolicyValue,
  PolicyValueKind,
} from "@/lib/api/types";

export function usePolicies(includeArchived = false) {
  return useQuery({
    queryKey: queryKeys.investmentPolicies(includeArchived),
    queryFn: () =>
      apiFetch<InvestmentPolicy[]>(`/investment_policies?include_archived=${includeArchived}`),
  });
}

export function usePolicy(policyId: number | null) {
  return useQuery({
    queryKey: queryKeys.investmentPolicy(policyId),
    queryFn: () => apiFetch<InvestmentPolicyWithStatus>(`/investment_policies/${policyId}`),
    enabled: policyId != null,
  });
}

export type CreatePolicyInput = {
  name: string;
  currency: string;
  start_date: string;
  provider?: string | null;
  policy_number?: string | null;
  maturity_date?: string | null;
  monthly_premium: number;
  expected_payout?: number | null;
  category_id?: number | null;
  note?: string | null;
};

export function useCreatePolicy() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: CreatePolicyInput) =>
      apiFetch<InvestmentPolicyWithStatus>("/investment_policies", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["investmentPolicies"] });
      queryClient.invalidateQueries({ queryKey: ["investmentPolicy"] });
    },
  });
}

export function usePolicyPayments(policyId: number | null) {
  return useQuery({
    queryKey: queryKeys.policyPayments(policyId),
    queryFn: () => apiFetch<PolicyPayment[]>(`/investment_policies/${policyId}/payments`),
    enabled: policyId != null,
  });
}

export type CreatePolicyPaymentInput = {
  policyId: number;
  payment_date: string;
  amount: number;
  note?: string | null;
};

export function useCreatePolicyPayment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ policyId, ...body }: CreatePolicyPaymentInput) =>
      apiFetch<PolicyPayment>(`/investment_policies/${policyId}/payments`, {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: (_data, { policyId }) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.policyPayments(policyId) });
      queryClient.invalidateQueries({ queryKey: queryKeys.investmentPolicy(policyId) });
    },
  });
}

export function useDeletePolicyPayment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ policyId, paymentId }: { policyId: number; paymentId: number }) =>
      apiFetch<void>(`/investment_policies/${policyId}/payments/${paymentId}`, {
        method: "DELETE",
      }),
    onSuccess: (_data, { policyId }) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.policyPayments(policyId) });
      queryClient.invalidateQueries({ queryKey: queryKeys.investmentPolicy(policyId) });
    },
  });
}

export function useSyncPolicyPayments() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (policyId: number) =>
      apiFetch<{ imported: number }>(
        `/investment_policies/${policyId}/payments/sync_from_ledger`,
        { method: "POST" },
      ),
    onSuccess: (_data, policyId) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.policyPayments(policyId) });
      queryClient.invalidateQueries({ queryKey: queryKeys.investmentPolicy(policyId) });
    },
  });
}

export function usePolicyValues(policyId: number | null) {
  return useQuery({
    queryKey: queryKeys.policyValues(policyId),
    queryFn: () => apiFetch<PolicyValue[]>(`/investment_policies/${policyId}/values`),
    enabled: policyId != null,
  });
}

export type CreatePolicyValueInput = {
  policyId: number;
  as_of_date: string;
  kind: PolicyValueKind;
  value: number;
  projected_contributions?: number | null;
  note?: string | null;
};

export function useCreatePolicyValue() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ policyId, ...body }: CreatePolicyValueInput) =>
      apiFetch<PolicyValue>(`/investment_policies/${policyId}/values`, {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: (_data, { policyId }) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.policyValues(policyId) });
      queryClient.invalidateQueries({ queryKey: queryKeys.investmentPolicy(policyId) });
    },
  });
}

export function useDeletePolicyValue() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ policyId, valueId }: { policyId: number; valueId: number }) =>
      apiFetch<void>(`/investment_policies/${policyId}/values/${valueId}`, { method: "DELETE" }),
    onSuccess: (_data, { policyId }) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.policyValues(policyId) });
      queryClient.invalidateQueries({ queryKey: queryKeys.investmentPolicy(policyId) });
    },
  });
}
