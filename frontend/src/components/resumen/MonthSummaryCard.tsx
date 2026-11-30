"use client";

import { useMemo } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useMonthlyTotals } from "@/lib/api/hooks/monthlyTotals";
import { useT } from "@/lib/i18n/useT";
import { fmtNumber, todayLocalIso } from "@/lib/format";

// monthly_totals() has no server-side month filter (matches its current
// db/queries.py signature) — filtered to the current month client-side,
// same as app_pages/resumen.py already does.
export function MonthSummaryCard() {
  const { t, lang } = useT();
  const { data, isLoading, error } = useMonthlyTotals();

  // Local month, not the UTC one (which flipped at 01:00/02:00 in CET).
  const thisMonth = useMemo(() => todayLocalIso().slice(0, 7), []);
  const rows = useMemo(() => data?.filter((row) => row.month === thisMonth) ?? [], [data, thisMonth]);

  const monthName = useMemo(() => {
    const name = new Date().toLocaleDateString(lang === "es" ? "es-ES" : "en-US", { month: "long", year: "numeric" });
    return name.charAt(0).toUpperCase() + name.slice(1);
  }, [lang]);

  return (
    <Card>
      <h2 className="text-sm font-medium text-gray-500">
        {t("subheader_este_mes")} · {monthName}
      </h2>
      {isLoading && (
        <div className="mt-2">
          <Skeleton className="h-10 w-full" />
        </div>
      )}
      {error && <p className="mt-2 text-sm text-red-600">{(error as Error).message}</p>}
      {!isLoading && !error && rows.length === 0 && (
        <p className="mt-2 text-sm text-gray-500">{t("caption_sin_movimientos_mes")}</p>
      )}
      {rows.length > 0 && (
        <div className="mt-3 space-y-4">
          {rows.map((row) => (
            <div key={row.currency}>
              <div className="text-xs font-medium text-gray-500">{row.currency}</div>
              <div className="mt-1 grid grid-cols-3 gap-3">
                <div>
                  <div className="text-xs text-gray-500">{t("metric_ingresos")}</div>
                  <div className="text-sm font-semibold text-green-700">{fmtNumber(row.income, row.currency)}</div>
                </div>
                <div>
                  <div className="text-xs text-gray-500">{t("metric_gastos")}</div>
                  <div className="text-sm font-semibold text-red-700">{fmtNumber(row.expense, row.currency)}</div>
                </div>
                <div>
                  <div className="text-xs text-gray-500">{t("metric_neto")}</div>
                  <div
                    className={`text-sm font-semibold ${row.income - row.expense >= 0 ? "text-gray-900" : "text-red-700"}`}
                  >
                    {fmtNumber(row.income - row.expense, row.currency)}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
