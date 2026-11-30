"use client";

import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useLoans, useUpdateLoan } from "@/lib/api/hooks/loans";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

export function LoansList() {
  const { t } = useT();
  const { data, isLoading, error } = useLoans(false);
  const updateLoan = useUpdateLoan();

  if (isLoading) {
    return (
      <Card className="space-y-2">
        <Skeleton className="h-5 w-24" />
        <Skeleton className="h-24 w-full" />
      </Card>
    );
  }

  if (error) return <Card className="text-sm text-red-600">{(error as Error).message}</Card>;

  if (!data || data.length === 0) {
    return <Card className="text-sm text-gray-500">{t("info_sin_deudas")}</Card>;
  }

  return (
    <div className="space-y-4">
      {data.map((loan) => {
        const { status } = loan;
        const pct = Math.min(status.progress_pct, 1);
        return (
          <Card key={loan.id} className="space-y-2">
            <div>
              <h3 className="text-sm font-semibold text-gray-900">{loan.name}</h3>
              {loan.note && <p className="text-xs text-gray-500">{loan.note}</p>}
            </div>

            <div className="h-2 w-full overflow-hidden rounded-full bg-gray-100">
              <div className="h-full rounded-full bg-gray-900" style={{ width: `${pct * 100}%` }} />
            </div>
            <p className="text-xs text-gray-500">
              {/* The stored string is "{pct:.1f}%..." (a Python format spec, not
                  a plain placeholder) — useT's t() does literal substring
                  replacement, so the var key must match verbatim. */}
              {t("progress_pagado", { "pct:.1f": (pct * 100).toFixed(1) })}
            </p>

            <div className="grid grid-cols-2 gap-2 text-sm">
              <div>
                <div className="text-xs text-gray-500">{t("metric_saldo_pendiente")}</div>
                <div className="font-medium text-gray-900">
                  {fmtAmount(status.remaining_balance, loan.currency)}
                </div>
              </div>
              <div>
                <div className="text-xs text-gray-500">{t("metric_cuota_mensual")}</div>
                <div className="font-medium text-gray-900">
                  {fmtAmount(status.total_monthly_cost, loan.currency)}
                </div>
              </div>
              <div>
                <div className="text-xs text-gray-500">{t("metric_meses_restantes")}</div>
                <div className="font-medium text-gray-900">{status.months_remaining}</div>
              </div>
              <div>
                <div className="text-xs text-gray-500">{t("metric_capital_pagado")}</div>
                <div className="font-medium text-gray-900">
                  {fmtAmount(status.principal_paid, loan.currency)}
                </div>
              </div>
            </div>

            <button
              type="button"
              disabled={updateLoan.isPending}
              onClick={() => updateLoan.mutate({ id: loan.id, is_active: false })}
              className="w-full rounded-md border border-gray-300 px-3 py-1.5 text-xs text-gray-600 disabled:opacity-50"
            >
              {t("btn_marcar_pagada")}
            </button>
          </Card>
        );
      })}
    </div>
  );
}
