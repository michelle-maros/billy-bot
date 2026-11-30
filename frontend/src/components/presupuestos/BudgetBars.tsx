"use client";

import { useMemo } from "react";
import { Card } from "@/components/ui/Card";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

// Same threshold the bot uses to start warning.
const NEAR = 0.8;

export type BudgetBarRow = {
  key: string;
  label: string; // already translated
  currency: string;
  limit: number;
  spent: number;
};

function fmtPlain(n: number): string {
  return n.toLocaleString("en-US", { maximumFractionDigits: 0 });
}

function barColor(ratio: number, over: boolean): string {
  return over ? "bg-red-500" : ratio >= NEAR ? "bg-amber-500" : "bg-gray-900";
}

// One summary per currency, then its budgets fullest first. Rows with a limit
// of 0 are not budgets (a currency that category never uses): they stay out
// of the way, and only the ones that actually spent show up, folded. Currencies
// are separate groups and are never added together.
export function BudgetBars({ rows, overKey }: { rows: BudgetBarRow[]; overKey: string }) {
  const { t } = useT();

  const groups = useMemo(() => {
    const byCurrency = new Map<string, { budgeted: BudgetBarRow[]; unbudgeted: BudgetBarRow[] }>();
    for (const row of rows) {
      const g = byCurrency.get(row.currency) ?? { budgeted: [], unbudgeted: [] };
      if (row.limit > 0) g.budgeted.push(row);
      else if (row.spent > 0) g.unbudgeted.push(row);
      byCurrency.set(row.currency, g);
    }
    return [...byCurrency.entries()]
      .filter(([, g]) => g.budgeted.length > 0 || g.unbudgeted.length > 0)
      .map(([currency, g]) => {
        g.budgeted.sort((a, b) => b.spent / b.limit - a.spent / a.limit);
        const limit = g.budgeted.reduce((sum, r) => sum + r.limit, 0);
        const spent = g.budgeted.reduce((sum, r) => sum + r.spent, 0);
        return { currency, ...g, limit, spent };
      });
  }, [rows]);

  return (
    <div className="space-y-6">
      {groups.map((g) => {
        const ratio = g.limit ? g.spent / g.limit : 0;
        return (
          <section key={g.currency} className="space-y-3">
            {g.limit > 0 && (
              <Card className="space-y-1.5">
                <div className="text-xs font-medium text-gray-500">
                  {g.currency} · {t("label_queda_mes")}
                </div>
                <div className="text-2xl font-semibold text-gray-900">
                  {fmtAmount(Math.max(g.limit - g.spent, 0), g.currency)}
                </div>
                <div className="text-xs text-gray-500">
                  {t("caption_quedan_de", {
                    total: fmtAmount(g.limit, g.currency),
                    spent: fmtAmount(g.spent, g.currency),
                  })}
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-gray-100">
                  <div
                    className={`h-full rounded-full ${barColor(ratio, g.spent > g.limit)}`}
                    style={{ width: `${Math.min(ratio, 1) * 100}%` }}
                  />
                </div>
              </Card>
            )}

            {g.budgeted.map((row) => {
              const rowRatio = row.spent / row.limit;
              const over = row.spent > row.limit;
              return (
                <Card key={row.key} className="space-y-1.5">
                  <div className="flex items-center justify-between gap-3 text-sm">
                    <span className="text-gray-900">
                      {row.label} ({row.currency})
                    </span>
                    <span className="shrink-0 whitespace-nowrap text-gray-500">
                      {fmtPlain(row.spent)} / {fmtPlain(row.limit)}
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-gray-100">
                    <div
                      className={`h-full rounded-full ${barColor(rowRatio, over)}`}
                      style={{ width: `${Math.min(rowRatio, 1) * 100}%` }}
                    />
                  </div>
                  {over ? (
                    <p className="text-xs text-red-600">
                      {t(overKey, { category: row.label, currency: row.currency })}
                    </p>
                  ) : (
                    <p className="text-xs text-gray-500">
                      {t("caption_hogar_queda", { amount: fmtAmount(row.limit - row.spent, row.currency) })}
                    </p>
                  )}
                </Card>
              );
            })}

            {g.unbudgeted.length > 0 && (
              <details className="rounded-lg border border-gray-200 bg-white px-4 py-2 text-sm">
                <summary className="flex min-h-11 cursor-pointer items-center text-gray-700">
                  {t("caption_sin_presupuesto_gasto", { n: String(g.unbudgeted.length) })} · {g.currency}
                </summary>
                <ul className="divide-y divide-gray-100 pb-2">
                  {g.unbudgeted.map((row) => (
                    <li key={row.key} className="flex items-center justify-between gap-3 py-2">
                      <span className="text-gray-900">{row.label}</span>
                      <span className="shrink-0 whitespace-nowrap text-gray-500">
                        {fmtAmount(row.spent, row.currency)}
                      </span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </section>
        );
      })}
    </div>
  );
}
