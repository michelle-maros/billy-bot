"use client";

import { useMemo } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useLoans, useUpdateLoan } from "@/lib/api/hooks/loans";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

export function ArchivedLoansList() {
  const { t } = useT();
  const { data, isLoading, error } = useLoans(true);
  const updateLoan = useUpdateLoan();

  const archived = useMemo(() => (data ?? []).filter((loan) => loan.is_active === 0), [data]);

  if (isLoading) {
    return (
      <Card className="space-y-2">
        <Skeleton className="h-5 w-24" />
        <Skeleton className="h-10 w-full" />
      </Card>
    );
  }

  if (error) return <Card className="text-sm text-red-600">{(error as Error).message}</Card>;

  if (archived.length === 0) {
    return <Card className="text-sm text-gray-500">{t("caption_sin_deudas_archivadas")}</Card>;
  }

  return (
    <Card>
      <ul className="divide-y divide-gray-100">
        {archived.map((loan) => (
          <li key={loan.id} className="flex items-center justify-between gap-2 py-2">
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm text-gray-900">{loan.name}</div>
              <div className="text-xs text-gray-500">
                ({loan.currency}) {fmtAmount(loan.principal, loan.currency)}
              </div>
            </div>
            <button
              type="button"
              disabled={updateLoan.isPending}
              onClick={() => updateLoan.mutate({ id: loan.id, is_active: true })}
              className="whitespace-nowrap rounded-md border border-gray-300 px-2 py-1 text-xs text-gray-600 disabled:opacity-50"
            >
              {t("btn_reactivar")}
            </button>
          </li>
        ))}
      </ul>
    </Card>
  );
}
