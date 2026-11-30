"use client";

import { useMemo, useState } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { SpendByCategoryChart } from "@/components/reportes/SpendByCategoryChart";
import { IncomeExpenseTrend } from "@/components/reportes/IncomeExpenseTrend";
import { useAccountBalances } from "@/lib/api/hooks/accounts";
import { useT } from "@/lib/i18n/useT";

export default function ReportesPage() {
  const { t } = useT();
  // include_archived=true, matching app_pages/reportes.py — an archived
  // account's currency should still show up in reports even if the account
  // itself no longer takes new transactions.
  const { data: balances, isLoading, error } = useAccountBalances(false, true);

  const currencies = useMemo(
    () => [...new Set((balances ?? []).map((b) => b.currency))].sort(),
    [balances],
  );

  const [currency, setCurrency] = useState<string | null>(null);
  const activeCurrency = currency ?? currencies[0] ?? null;

  if (isLoading) {
    return (
      <div className="mx-auto flex max-w-lg flex-col gap-4">
        <Card>
          <Skeleton className="h-16 w-full" />
        </Card>
      </div>
    );
  }

  if (error) {
    return (
      <div className="mx-auto max-w-lg">
        <Card className="text-sm text-red-600">{(error as Error).message}</Card>
      </div>
    );
  }

  if (!activeCurrency) {
    return (
      <div className="mx-auto max-w-lg">
        <Card className="text-sm text-gray-500">{t("info_sin_datos_reportes")}</Card>
      </div>
    );
  }

  return (
    <div className="mx-auto flex max-w-lg flex-col gap-4">
      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_moneda")}</label>
        <select
          value={activeCurrency}
          onChange={(e) => setCurrency(e.target.value)}
          className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
        >
          {currencies.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      <SpendByCategoryChart currency={activeCurrency} />
      <IncomeExpenseTrend currency={activeCurrency} />
    </div>
  );
}
