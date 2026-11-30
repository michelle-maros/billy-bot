"use client";

import { useMemo } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAccountBalances } from "@/lib/api/hooks/accounts";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

// Deliberate, documented gap (see the Phase 4 plan): Streamlit also folds
// investment policy current values into net worth (policy_current_values()),
// which has no dedicated endpoint yet — would need N+1 calls (list + per-
// policy status). Deferred to whenever Inversiones itself gets built, so
// this reads lower than the Streamlit dashboard until then.
export function NetWorthCard() {
  const { t } = useT();
  const { data, isLoading, error } = useAccountBalances(true);

  const perCurrency = useMemo(() => {
    if (!data) return [];
    const totals = new Map<string, number>();
    for (const row of data) {
      totals.set(row.currency, (totals.get(row.currency) ?? 0) + row.balance);
    }
    return Array.from(totals.entries());
  }, [data]);

  return (
    <Card>
      <h2 className="text-sm font-medium text-gray-500">{t("subheader_patrimonio_total")}</h2>
      {isLoading && (
        <div className="mt-2 space-y-2">
          <Skeleton className="h-8 w-32" />
        </div>
      )}
      {error && <p className="mt-2 text-sm text-red-600">{(error as Error).message}</p>}
      {!isLoading && !error && perCurrency.length === 0 && (
        <p className="mt-2 text-sm text-gray-500">{t("info_sin_cuentas")}</p>
      )}
      {perCurrency.length > 0 && (
        <ul className="mt-3 divide-y divide-gray-100">
          {perCurrency.map(([currency, balance]) => (
            <li key={currency} className="flex items-baseline justify-between gap-3 py-2 first:pt-0 last:pb-0">
              <span className="text-xs font-medium text-gray-500">{currency}</span>
              <span className="text-2xl font-semibold text-gray-900">{fmtAmount(balance, currency)}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
