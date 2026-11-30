"use client";

import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { BudgetBars } from "@/components/presupuestos/BudgetBars";
import { useHouseholdBudgetStatus } from "@/lib/api/hooks/household";
import { useT } from "@/lib/i18n/useT";

export function HouseholdBudgetProgressList() {
  const { t, translateCategory } = useT();
  const { data, isLoading, error } = useHouseholdBudgetStatus();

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
    return <Card className="text-sm text-gray-500">{t("info_sin_presupuesto_hogar")}</Card>;
  }

  return (
    <BudgetBars
      overKey="caption_hogar_te_pasaron"
      rows={data.map((row) => ({
        key: `${row.category_id}-${row.currency}`,
        label: translateCategory(row.category) ?? row.category,
        currency: row.currency,
        limit: row.monthly_amount,
        spent: row.spent,
      }))}
    />
  );
}
