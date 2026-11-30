"use client";

import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { usePolicy } from "@/lib/api/hooks/investmentPolicies";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

function fmtPct(value: number | null): string {
  return value !== null ? `${(value * 100).toFixed(1)}%` : "—";
}

export function PolicyStatusCard({ policyId }: { policyId: number | null }) {
  const { t } = useT();
  const { data: policy, isLoading, error } = usePolicy(policyId);

  if (policyId === null) {
    return <Card className="text-sm text-gray-500">{t("info_sin_polizas")}</Card>;
  }

  if (isLoading) {
    return (
      <Card className="space-y-2">
        <Skeleton className="h-5 w-32" />
        <Skeleton className="h-24 w-full" />
      </Card>
    );
  }

  if (error || !policy) return <Card className="text-sm text-red-600">{(error as Error)?.message}</Card>;

  const { status } = policy;
  const currency = policy.currency;

  return (
    <Card className="space-y-3">
      <div>
        <h3 className="text-sm font-semibold text-gray-900">{policy.name}</h3>
        {(policy.provider || policy.policy_number) && (
          <p className="text-xs text-gray-500">
            {[policy.provider, policy.policy_number].filter(Boolean).join(" · ")}
          </p>
        )}
        {policy.note && <p className="text-xs text-gray-500">{policy.note}</p>}
      </div>

      {status.progress_pct !== null && (
        <div className="space-y-1">
          <div className="h-2 w-full overflow-hidden rounded-full bg-gray-100">
            <div
              className="h-full rounded-full bg-gray-900"
              style={{ width: `${Math.min(status.progress_pct, 1) * 100}%` }}
            />
          </div>
          <p className="text-xs text-gray-500">
            {t("progress_hacia_vencimiento", { "pct:.1f": (status.progress_pct * 100).toFixed(1) })}
          </p>
        </div>
      )}

      <div className="grid grid-cols-2 gap-2 text-sm">
        <div>
          <div className="text-xs text-gray-500">{t("metric_total_aportado")}</div>
          <div className="font-medium text-gray-900">{fmtAmount(status.total_contributed, currency)}</div>
        </div>
        <div>
          <div className="text-xs text-gray-500">{t("metric_valor_actual")}</div>
          <div className="font-medium text-gray-900">
            {status.current_value !== null ? fmtAmount(status.current_value, currency) : "—"}
          </div>
        </div>
        <div>
          <div className="text-xs text-gray-500">{t("metric_ganancia")}</div>
          <div className="font-medium text-gray-900">
            {status.gain_abs !== null ? fmtAmount(status.gain_abs, currency) : "—"}
            {status.gain_pct !== null && (
              <span className="ml-1 text-xs text-gray-500">({fmtPct(status.gain_pct)})</span>
            )}
          </div>
        </div>
        <div>
          <div className="text-xs text-gray-500">{t("metric_rentabilidad_anual")}</div>
          <div className="font-medium text-gray-900">{fmtPct(status.annual_return)}</div>
        </div>
        <div>
          <div className="text-xs text-gray-500">{t("metric_meses_para_pago")}</div>
          <div className="font-medium text-gray-900">
            {status.months_to_maturity !== null ? status.months_to_maturity : "—"}
          </div>
        </div>
        <div>
          <div className="text-xs text-gray-500">{t("metric_aportes")}</div>
          <div className="font-medium text-gray-900">{status.payments_count}</div>
        </div>
      </div>

      {(status.vs_plan_pct !== null || status.contribution_adherence_pct !== null) && (
        <div className="grid grid-cols-2 gap-2 border-t border-gray-100 pt-2 text-sm">
          <div>
            <div className="text-xs text-gray-500">{t("metric_vs_plan")}</div>
            <div className="font-medium text-gray-900">{fmtPct(status.vs_plan_pct)}</div>
          </div>
          <div>
            <div className="text-xs text-gray-500">{t("metric_adherencia_aportes")}</div>
            <div className="font-medium text-gray-900">{fmtPct(status.contribution_adherence_pct)}</div>
          </div>
          {status.expected_contributions_source === "plan" && (
            <p className="col-span-2 text-xs text-gray-500">{t("caption_esperado_segun_plan")}</p>
          )}
          {status.expected_contributions_source === "current_premium" && (
            <p className="col-span-2 text-xs text-gray-500">{t("caption_esperado_segun_prima")}</p>
          )}
        </div>
      )}

      {status.current_value === null ? (
        <p className="text-xs text-gray-500">{t("caption_sin_valor_actual")}</p>
      ) : (
        <>
          <p className="text-xs text-gray-500">
            {t("caption_valor_al", {
              date: status.value_as_of ?? "",
              days: status.value_age_days ?? 0,
            })}
          </p>
          {status.value_is_stale && (
            <p className="text-xs text-amber-600">
              {t("caption_valor_desactualizado", { days: status.value_age_days ?? 0 })}
            </p>
          )}
        </>
      )}
    </Card>
  );
}
