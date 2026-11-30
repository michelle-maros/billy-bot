"use client";

import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useHouseholdSpendByCategory } from "@/lib/api/hooks/household";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

// Streamlit shows a bar chart here (st.bar_chart). No charting library is
// installed in frontend/ (same call made for Inversiones) — a sorted list
// with proportional bars covers the same "who's the biggest chunk" read
// without a new dependency.
export function CategoryBreakdownList({
  currency,
  dateFrom,
  dateTo,
}: {
  currency: string;
  dateFrom?: string;
  dateTo?: string;
}) {
  const { t, translateCategory } = useT();
  const { data, isLoading, error } = useHouseholdSpendByCategory(currency, dateFrom, dateTo);

  if (isLoading) {
    return (
      <Card>
        <Skeleton className="h-16 w-full" />
      </Card>
    );
  }

  if (error) return <Card className="text-sm text-red-600">{(error as Error).message}</Card>;
  if (!data || data.length === 0) return null;

  const max = Math.max(...data.map((row) => row.total));

  return (
    <Card className="space-y-2">
      <h4 className="text-xs font-semibold text-gray-700">{t("col_categoria")}</h4>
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
    </Card>
  );
}
