"use client";

import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useBudgets, useDeleteBudget } from "@/lib/api/hooks/budgets";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

export function BudgetsConfiguredList() {
  const { t, translateCategory } = useT();
  const { data, isLoading, error } = useBudgets();
  const deleteBudget = useDeleteBudget();

  if (isLoading) {
    return (
      <Card className="space-y-2">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-full" />
      </Card>
    );
  }

  if (error) return <Card className="text-sm text-red-600">{(error as Error).message}</Card>;

  if (!data || data.length === 0) {
    return <Card className="text-sm text-gray-500">{t("caption_sin_presupuestos")}</Card>;
  }

  return (
    <Card>
      <ul className="divide-y divide-gray-100">
        {data.map((row) => (
          <li key={row.id} className="flex items-center justify-between gap-2 py-2">
            <div className="min-w-0 flex-1 text-sm text-gray-900">
              <span className="font-medium">{translateCategory(row.category)}</span> ({row.currency}):{" "}
              {fmtAmount(row.monthly_amount, row.currency)} — {t("label_desde_mes")} {row.effective_month}
            </div>
            <button
              type="button"
              disabled={deleteBudget.isPending}
              onClick={() => deleteBudget.mutate(row.id)}
              className="whitespace-nowrap rounded-md border border-gray-300 px-2 py-1 text-xs text-gray-600 disabled:opacity-50"
            >
              {t("btn_eliminar")}
            </button>
          </li>
        ))}
      </ul>
    </Card>
  );
}
