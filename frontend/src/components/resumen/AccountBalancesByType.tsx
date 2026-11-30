"use client";

import { useMemo } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAccountBalances } from "@/lib/api/hooks/accounts";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";
import { ACCOUNT_TYPES, type AccountType } from "@/lib/constants";
import type { AccountBalance } from "@/lib/api/types";

export function AccountBalancesByType() {
  const { t, translateAccount, accountTypeLabel } = useT();
  const { data, isLoading, error } = useAccountBalances(true);

  const byType = useMemo(() => {
    if (!data) return new Map<AccountType, AccountBalance[]>();
    const groups = new Map<AccountType, AccountBalance[]>();
    for (const row of data) {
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

  return (
    <Card>
      <h2 className="text-sm font-medium text-gray-500">{t("subheader_saldos")}</h2>
      <div className="mt-3 space-y-4">
        {ACCOUNT_TYPES.map((accountType) => {
          const rows = byType.get(accountType);
          if (!rows || rows.length === 0) return null;
          const byCurrency = new Map<string, AccountBalance[]>();
          for (const row of rows) {
            const list = byCurrency.get(row.currency) ?? [];
            list.push(row);
            byCurrency.set(row.currency, list);
          }
          return (
            <div key={accountType}>
              <h3 className="text-xs font-semibold text-gray-700">{accountTypeLabel(accountType)}</h3>
              {Array.from(byCurrency.entries()).map(([currency, currencyRows]) => (
                <div key={currency} className="mt-1">
                  <div className="text-xs font-medium text-gray-500">{currency}</div>
                  <ul className="mt-1 divide-y divide-gray-100">
                    {currencyRows.map((row) => (
                      <li key={row.account_id} className="flex items-center justify-between py-1.5 text-sm">
                        <span className="text-gray-700">{translateAccount(row.name)}</span>
                        <span className="font-medium text-gray-900">{fmtAmount(row.balance, currency)}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          );
        })}
      </div>
    </Card>
  );
}
