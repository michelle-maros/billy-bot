"use client";

import { useState, type FormEvent } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import {
  usePolicy,
  usePolicyPayments,
  useCreatePolicyPayment,
  useDeletePolicyPayment,
  useSyncPolicyPayments,
} from "@/lib/api/hooks/investmentPolicies";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount, todayLocalIso } from "@/lib/format";
import { ApiError } from "@/lib/api/client";

export function PolicyPaymentsTab({ policyId }: { policyId: number | null }) {
  const { t } = useT();
  const { data: policy } = usePolicy(policyId);
  const { data: payments, isLoading, error } = usePolicyPayments(policyId);
  const createPayment = useCreatePolicyPayment();
  const deletePayment = useDeletePolicyPayment();
  const syncPayments = useSyncPolicyPayments();

  const [paymentDate, setPaymentDate] = useState(todayLocalIso());
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);

  if (policyId === null) {
    return <Card className="text-sm text-gray-500">{t("info_sin_polizas")}</Card>;
  }

  async function handleSync() {
    setSyncMessage(null);
    try {
      const result = await syncPayments.mutateAsync(policyId as number);
      setSyncMessage(
        result.imported > 0
          ? t("success_aportes_importados", { n: result.imported })
          : t("info_sin_aportes_nuevos"),
      );
    } catch (err) {
      setSyncMessage(err instanceof ApiError ? err.message : "Error");
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setSuccess(null);

    if (!paymentDate) {
      setFormError(t("err_fecha_vacia"));
      return;
    }
    const amountNum = Number(amount);
    if (Number.isNaN(amountNum) || amountNum <= 0) {
      setFormError(t("err_monto_mayor_cero"));
      return;
    }

    try {
      await createPayment.mutateAsync({
        policyId: policyId as number,
        payment_date: paymentDate,
        amount: amountNum,
        note: note.trim() || null,
      });
      setSuccess(t("success_aporte_guardado"));
      setAmount("");
      setNote("");
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setFormError(t("err_aporte_duplicado"));
      } else {
        setFormError(err instanceof ApiError ? err.message : "Error");
      }
    }
  }

  const total = payments?.reduce((sum, p) => sum + p.amount, 0) ?? 0;

  return (
    <div className="space-y-4">
      <Card className="space-y-2">
        <p className="text-xs text-gray-500">{t("caption_importar_del_ledger")}</p>
        <button
          type="button"
          disabled={syncPayments.isPending}
          onClick={handleSync}
          className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-700 disabled:opacity-50"
        >
          {t("btn_importar_del_ledger")}
        </button>
        {syncMessage && <p className="text-xs text-gray-600">{syncMessage}</p>}
      </Card>

      <Card>
        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium text-gray-700">{t("label_fecha_aporte")}</label>
              <input
                type="date"
                required
                value={paymentDate}
                onChange={(e) => setPaymentDate(e.target.value)}
                className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">{t("label_monto")}</label>
              <input
                type="number"
                min="0"
                step="any"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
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
            disabled={createPayment.isPending}
            className="w-full rounded-md bg-gray-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            {t("btn_guardar")}
          </button>
        </form>
      </Card>

      <div className="space-y-2">
        <h3 className="text-sm font-semibold text-gray-900">{t("subheader_historial_aportes")}</h3>
        {isLoading ? (
          <Card>
            <Skeleton className="h-10 w-full" />
          </Card>
        ) : error ? (
          <Card className="text-sm text-red-600">{(error as Error).message}</Card>
        ) : !payments || payments.length === 0 ? (
          <Card className="text-sm text-gray-500">{t("caption_sin_aportes")}</Card>
        ) : (
          <Card className="space-y-2">
            <div className="text-sm">
              <span className="text-xs text-gray-500">{t("metric_total_aportado")}: </span>
              <span className="font-medium text-gray-900">
                {fmtAmount(total, policy?.currency ?? "")}
              </span>
            </div>
            <ul className="divide-y divide-gray-100">
              {[...payments]
                .sort((a, b) => b.payment_date.localeCompare(a.payment_date))
                .map((row) => (
                  <li key={row.id} className="flex items-center justify-between gap-2 py-2 text-sm">
                    <div className="min-w-0 flex-1">
                      <div className="text-gray-900">
                        {row.payment_date} — {fmtAmount(row.amount, policy?.currency ?? "")}
                      </div>
                      <div className="text-xs text-gray-500">
                        {row.source}
                        {row.note ? ` — ${row.note}` : ""}
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={deletePayment.isPending}
                      onClick={() =>
                        deletePayment.mutate({ policyId: policyId as number, paymentId: row.id })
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
