"use client";

import { useState, type FormEvent } from "react";
import { useCreateLoan } from "@/lib/api/hooks/loans";
import { useT } from "@/lib/i18n/useT";
import { CURRENCIES } from "@/lib/constants";
import { ApiError } from "@/lib/api/client";
import { todayLocalIso } from "@/lib/format";

export function NewLoanForm({ onSaved }: { onSaved?: () => void }) {
  const { t } = useT();
  const createLoan = useCreateLoan();

  const [name, setName] = useState("");
  const [currency, setCurrency] = useState<(typeof CURRENCIES)[number]>("COP");
  const [principal, setPrincipal] = useState("");
  const [ratePct, setRatePct] = useState("");
  const [termMonths, setTermMonths] = useState("12");
  const [insurance, setInsurance] = useState("");
  const [startDate, setStartDate] = useState(todayLocalIso());
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);

    if (!name.trim()) {
      setError(t("err_nombre_vacio"));
      return;
    }
    const principalNum = Number(principal);
    if (Number.isNaN(principalNum) || principalNum <= 0) {
      setError(t("err_monto_mayor_cero"));
      return;
    }
    const rateNum = ratePct === "" ? 0 : Number(ratePct);
    if (Number.isNaN(rateNum) || rateNum < 0) {
      setError(t("err_monto_mayor_cero"));
      return;
    }
    const insuranceNum = insurance === "" ? 0 : Number(insurance);
    if (Number.isNaN(insuranceNum) || insuranceNum < 0) {
      setError(t("err_monto_mayor_cero"));
      return;
    }
    const termNum = Number(termMonths);
    if (!Number.isInteger(termNum) || termNum < 1) {
      setError(t("err_monto_mayor_cero"));
      return;
    }
    if (!startDate) {
      setError(t("err_fecha_vacia"));
      return;
    }

    try {
      await createLoan.mutateAsync({
        name: name.trim(),
        currency,
        principal: principalNum,
        monthly_rate: rateNum / 100,
        term_months: termNum,
        monthly_insurance: insuranceNum,
        start_date: `${startDate}T00:00:00.000Z`,
        note: note.trim() || null,
      });
      setSuccess(t("success_deuda_guardada"));
      setName("");
      setPrincipal("");
      setRatePct("");
      setInsurance("");
      setNote("");
      onSaved?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error");
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_nombre_deuda")}</label>
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
        />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_moneda")}</label>
          <select
            value={currency}
            onChange={(e) => setCurrency(e.target.value as (typeof CURRENCIES)[number])}
            className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
          >
            {CURRENCIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_capital")}</label>
          <input
            type="number"
            min="0"
            step="any"
            value={principal}
            onChange={(e) => setPrincipal(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_tasa_mensual")}</label>
          <input
            type="number"
            min="0"
            step="any"
            value={ratePct}
            onChange={(e) => setRatePct(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_plazo_meses")}</label>
          <input
            type="number"
            min="1"
            step="1"
            value={termMonths}
            onChange={(e) => setTermMonths(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_seguro_mensual")}</label>
          <input
            type="number"
            min="0"
            step="any"
            value={insurance}
            onChange={(e) => setInsurance(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_fecha_inicio")}</label>
          <input
            type="date"
            required
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_nota_opcional_full")}</label>
        <input
          type="text"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
        />
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {success && <p className="text-sm text-green-700">{success}</p>}

      <button
        type="submit"
        disabled={createLoan.isPending}
        className="w-full rounded-md bg-gray-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
      >
        {t("btn_guardar")}
      </button>
    </form>
  );
}
