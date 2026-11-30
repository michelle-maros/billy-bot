"use client";

import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useTransactions } from "@/lib/api/hooks/transactions";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

export function RecentTransactionsList() {
  const { t, translateAccount, translateCategory } = useT();
  const { data, isLoading, error } = useTransactions({ limit: 25 });

  return (
    <Card>
      <h2 className="text-sm font-medium text-gray-500">{t("subheader_ultimas_tx")}</h2>
      {isLoading && (
        <div className="mt-2 space-y-2">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-10 w-full" />
          ))}
        </div>
      )}
      {error && <p className="mt-2 text-sm text-red-600">{(error as Error).message}</p>}
      {!isLoading && !error && (
        <ul className="mt-2 divide-y divide-gray-100">
          {data?.map((tx) => (
            <li key={tx.id} className="flex items-center justify-between py-2 text-sm">
              <div className="min-w-0">
                <div className="truncate font-medium text-gray-900">
                  {translateCategory(tx.category)}
                  {tx.payee ? ` · ${tx.payee}` : ""}
                </div>
                <div className="truncate text-xs text-gray-500">
                  {tx.date.slice(0, 10)} · {translateAccount(tx.account)}
                  {tx.note ? ` · ${tx.note}` : ""}
                </div>
              </div>
              <div
                className={`shrink-0 pl-3 font-medium ${
                  tx.type === "income" ? "text-green-700" : "text-gray-900"
                }`}
              >
                {tx.type === "income" ? "+" : "-"}
                {fmtAmount(tx.amount, tx.currency)}
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
