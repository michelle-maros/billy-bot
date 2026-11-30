"use client";

import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useMonthlyTotals } from "@/lib/api/hooks/monthlyTotals";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

// Streamlit shows a grouped Plotly bar chart (income vs. expense per month,
// all months, x-axis). No charting library here (same call as
// SpendByCategoryChart) — one row per month, two proportional bars each,
// scaled against the max across every month/series so bars stay comparable
// across the whole list, not just within a row. Most recent month first.
export function IncomeExpenseTrend({ currency }: { currency: string }) {
  const { t } = useT();
  const { data, isLoading, error } = useMonthlyTotals(currency);

  const rows = data ? [...data].sort((a, b) => b.month.localeCompare(a.month)) : [];
  const max = rows.length > 0 ? Math.max(...rows.flatMap((r) => [r.income, r.expense])) : 0;

  return (
    <Card className="space-y-2">
      <h3 className="text-sm font-semibold text-gray-900">
        {t("subheader_ingresos_vs_gastos", { currency })}
      </h3>

      {isLoading ? (
        <Skeleton className="h-40 w-full" />
      ) : error ? (
        <p className="text-sm text-red-600">{(error as Error).message}</p>
      ) : rows.length === 0 ? (
        <p className="text-sm text-gray-500">{t("caption_sin_tendencia")}</p>
      ) : (
        <ul className="space-y-3">
          {rows.map((row) => (
            <li key={row.month} className="space-y-1">
              <div className="text-xs font-medium text-gray-700">{row.month}</div>
              <div className="flex items-center gap-2">
                <span className="w-14 shrink-0 text-xs text-green-700">{t("val_income")}</span>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-gray-100">
                  <div
                    className="h-full rounded-full bg-green-600"
                    style={{ width: `${max > 0 ? (row.income / max) * 100 : 0}%` }}
                  />
                </div>
                <span className="w-24 shrink-0 text-right text-xs text-gray-600">
                  {fmtAmount(row.income, currency)}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-14 shrink-0 text-xs text-gray-700">{t("val_expense")}</span>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-gray-100">
                  <div
                    className="h-full rounded-full bg-gray-900"
                    style={{ width: `${max > 0 ? (row.expense / max) * 100 : 0}%` }}
                  />
                </div>
                <span className="w-24 shrink-0 text-right text-xs text-gray-600">
                  {fmtAmount(row.expense, currency)}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
