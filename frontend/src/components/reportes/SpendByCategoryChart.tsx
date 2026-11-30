"use client";

import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useSpendByCategory } from "@/lib/api/hooks/spendByCategory";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

// Streamlit shows a horizontal Plotly bar chart, top 20 categories. No
// charting library is installed in frontend/ (same call already made for
// Inversiones and Gastos Hogar) — a sorted list with proportional bars
// covers the same "what's biggest" read without a new dependency.
const TOP_N = 20;

export function SpendByCategoryChart({ currency }: { currency: string }) {
  const { t, translateCategory } = useT();
  const { data, isLoading, error } = useSpendByCategory(currency);

  return (
    <Card className="space-y-2">
      <h3 className="text-sm font-semibold text-gray-900">
        {t("subheader_gasto_por_categoria", { currency })}
      </h3>

      {isLoading ? (
        <Skeleton className="h-40 w-full" />
      ) : error ? (
        <p className="text-sm text-red-600">{(error as Error).message}</p>
      ) : !data || data.length === 0 ? (
        <p className="text-sm text-gray-500">{t("caption_sin_gastos_moneda")}</p>
      ) : (
        <SortedBars data={data.slice(0, TOP_N)} currency={currency} translateCategory={translateCategory} />
      )}
    </Card>
  );
}

function SortedBars({
  data,
  currency,
  translateCategory,
}: {
  data: { category: string; total: number }[];
  currency: string;
  translateCategory: (name: string | null | undefined) => string | null | undefined;
}) {
  const max = Math.max(...data.map((row) => row.total));
  return (
    <ul className="space-y-1.5">
      {data.map((row) => (
        <li key={row.category} className="space-y-0.5">
          <div className="flex items-center justify-between text-sm">
            <span className="text-gray-900">{translateCategory(row.category)}</span>
            <span className="text-gray-500">{fmtAmount(row.total, currency)}</span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-gray-100">
            <div
              className="h-full rounded-full bg-gray-900"
              style={{ width: `${max > 0 ? (row.total / max) * 100 : 0}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}
