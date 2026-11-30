"use client";

import { useMemo } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAccountBalances, useUpdateAccount } from "@/lib/api/hooks/accounts";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";
import { ACCOUNT_TYPES, type AccountType } from "@/lib/constants";
import type { AccountBalance } from "@/lib/api/types";

export function AccountsList() {
  const { t, translateAccount, accountTypeLabel } = useT();
  const { data, isLoading, error } = useAccountBalances(false, false);
  const updateAccount = useUpdateAccount();

  const byType = useMemo(() => {
    const groups = new Map<AccountType, AccountBalance[]>();
    for (const row of data ?? []) {
      const list = groups.get(row.account_type) ?? [];
      list.push(row);
      groups.set(row.account_type, list);
    }
    return groups;
  }, [data]);

  if (isLoading) {
    return (
      <Card className="space-y-2">
        <Skeleton className="h-5 w-24" />
        <Skeleton className="h-16 w-full" />
      </Card>
    );
  }

  if (error) return <Card className="text-sm text-red-600">{(error as Error).message}</Card>;

  if (!data || data.length === 0) {
    return <Card className="text-sm text-gray-500">{t("info_sin_cuentas_activas")}</Card>;
  }

  return (
    <div className="space-y-4">
      {ACCOUNT_TYPES.map((accountType) => {
        const rows = byType.get(accountType);
        if (!rows || rows.length === 0) return null;
        return (
          <Card key={accountType}>
            <h3 className="text-xs font-semibold text-gray-700">{accountTypeLabel(accountType)}</h3>
            <ul className="mt-2 divide-y divide-gray-100">
              {rows.map((row) => (
                <li key={row.account_id} className="flex flex-wrap items-center gap-2 py-3">
                  <div className="flex w-full min-w-0 items-baseline justify-between gap-3">
                    <div className="truncate text-sm text-gray-900">{translateAccount(row.name)}</div>
                    <div className="shrink-0 text-sm font-medium text-gray-700">
                      {fmtAmount(row.balance, row.currency)}
                    </div>
                  </div>
                  <select
                    value={row.account_type}
                    disabled={updateAccount.isPending}
                    onChange={(e) =>
                      updateAccount.mutate({
                        id: row.account_id,
                        account_type: e.target.value as AccountType,
                      })
                    }
                    className="min-w-0 flex-1 rounded-md border border-gray-300 bg-white px-2 text-xs"
                  >
                    {ACCOUNT_TYPES.map((opt) => (
                      <option key={opt} value={opt}>
                        {accountTypeLabel(opt)}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    disabled={updateAccount.isPending}
                    onClick={() => updateAccount.mutate({ id: row.account_id, is_archived: true })}
                    className="whitespace-nowrap rounded-md border border-gray-300 px-3 text-xs text-gray-600 disabled:opacity-50"
                  >
                    {t("btn_archivar")}
                  </button>
                </li>
              ))}
            </ul>
          </Card>
        );
      })}
    </div>
  );
}
