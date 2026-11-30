"use client";

import { useState, type FormEvent } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import {
  usePolicy,
  usePolicyValues,
  useCreatePolicyValue,
  useDeletePolicyValue,
} from "@/lib/api/hooks/investmentPolicies";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount, todayLocalIso } from "@/lib/format";
import { ApiError } from "@/lib/api/client";
import type { PolicyValueKind } from "@/lib/api/types";

const KIND_ORDER: PolicyValueKind[] = ["actual", "projected", "projected_min", "projected_max"];
const KIND_LABEL_KEYS: Record<PolicyValueKind, string> = {
  actual: "opt_valor_actual",
  projected: "opt_valor_proyectado",
  projected_min: "opt_valor_garantizado",
  projected_max: "opt_valor_historico",
};

export function PolicyValuesTab({ policyId }: { policyId: number | null }) {
  const { t } = useT();
  const { data: policy } = usePolicy(policyId);
  const { data: values, isLoading, error } = usePolicyValues(policyId);
  const createValue = useCreatePolicyValue();
  const deleteValue = useDeletePolicyValue();

  const [kind, setKind] = useState<PolicyValueKind>("actual");
  const [asOfDate, setAsOfDate] = useState(todayLocalIso());
  const [value, setValue] = useState("");
  const [projectedContributions, setProjectedContributions] = useState("");
  const [note, setNote] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  if (policyId === null) {
    return <Card className="text-sm text-gray-500">{t("info_sin_polizas")}</Card>;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setSuccess(null);

    if (!asOfDate) {
      setFormError(t("err_fecha_vacia"));
      return;
    }
    const valueNum = Number(value);
    if (Number.isNaN(valueNum) || valueNum <= 0) {
      setFormError(t("err_monto_mayor_cero"));
      return;
    }
    const projectedNum =
      projectedContributions === "" ? null : Number(projectedContributions);
    if (projectedNum !== null && (Number.isNaN(projectedNum) || projectedNum < 0)) {
      setFormError(t("err_monto_mayor_cero"));
      return;
    }

    try {
      await createValue.mutateAsync({
        policyId: policyId as number,
        as_of_date: asOfDate,
        kind,
        value: valueNum,
        projected_contributions: projectedNum,
        note: note.trim() || null,
      });
      setSuccess(t("success_valor_guardado"));
      setValue("");
      setProjectedContributions("");
      setNote("");
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Error");
    }
  }

  return (
    <div className="space-y-4">
      <Card>
        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium text-gray-700">{t("label_tipo_valor")}</label>
              <select
                value={kind}
                onChange={(e) => setKind(e.target.value as PolicyValueKind)}
                className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
              >
                {KIND_ORDER.map((k) => (
                  <option key={k} value={k}>
                    {t(KIND_LABEL_KEYS[k])}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">{t("label_fecha")}</label>
              <input
                type="date"
                required
                value={asOfDate}
                onChange={(e) => setAsOfDate(e.target.value)}
                className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium text-gray-700">{t("label_valor")}</label>
              <input
                type="number"
                min="0"
                step="any"
                value={value}
                onChange={(e) => setValue(e.target.value)}
                className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">
                {t("label_aportes_proyectados")}
              </label>
              <input
                type="number"
                min="0"
                step="any"
                value={projectedContributions}
                onChange={(e) => setProjectedContributions(e.target.value)}
                className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700">{t("label_nota_opcional")}</label>
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
            />
          </div>

          {formError && <p className="text-sm text-red-600">{formError}</p>}
          {success && <p className="text-sm text-green-700">{success}</p>}

          <button
            type="submit"
            disabled={createValue.isPending}
            className="w-full rounded-md bg-gray-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            {t("btn_guardar")}
          </button>
        </form>
      </Card>

      <div className="space-y-2">
        <h3 className="text-sm font-semibold text-gray-900">{t("subheader_valores_cargados")}</h3>
        {isLoading ? (
          <Card>
            <Skeleton className="h-10 w-full" />
          </Card>
        ) : error ? (
          <Card className="text-sm text-red-600">{(error as Error).message}</Card>
        ) : !values || values.length === 0 ? (
          <Card className="text-sm text-gray-500">{t("caption_sin_valores")}</Card>
        ) : (
          <Card>
            <ul className="divide-y divide-gray-100">
              {[...values]
                .sort((a, b) => b.as_of_date.localeCompare(a.as_of_date))
                .map((row) => (
                  <li key={row.id} className="flex items-center justify-between gap-2 py-2 text-sm">
                    <div className="min-w-0 flex-1">
                      <div className="text-gray-900">
                        {row.as_of_date} — {fmtAmount(row.value, policy?.currency ?? "")} (
                        {t(KIND_LABEL_KEYS[row.kind])})
                      </div>
                      {row.note && <div className="truncate text-xs text-gray-500">{row.note}</div>}
                    </div>
                    <button
                      type="button"
                      disabled={deleteValue.isPending}
                      onClick={() =>
                        deleteValue.mutate({ policyId: policyId as number, valueId: row.id })
                      }
                      className="whitespace-nowrap rounded-md border border-gray-300 px-2 py-1 text-xs text-gray-600 disabled:opacity-50"
                    >
                      {t("btn_eliminar")}
                    </button>
                  </li>
                ))}
            </ul>
          </Card>
        )}
      </div>
    </div>
  );
}
