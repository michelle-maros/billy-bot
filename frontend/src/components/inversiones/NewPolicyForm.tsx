"use client";

import { useState, type FormEvent } from "react";
import { useCreatePolicy } from "@/lib/api/hooks/investmentPolicies";
import { useCategories } from "@/lib/api/hooks/categories";
import { useT } from "@/lib/i18n/useT";
import { CURRENCIES } from "@/lib/constants";
import { ApiError } from "@/lib/api/client";
import { todayLocalIso } from "@/lib/format";

export function NewPolicyForm({ onSaved }: { onSaved?: (id: number) => void }) {
  const { t, translateCategory } = useT();
  const createPolicy = useCreatePolicy();
  const { data: categories } = useCategories();

  const [name, setName] = useState("");
  const [provider, setProvider] = useState("");
  const [policyNumber, setPolicyNumber] = useState("");
  const [currency, setCurrency] = useState<(typeof CURRENCIES)[number]>("COP");
  const [monthlyPremium, setMonthlyPremium] = useState("");
  const [startDate, setStartDate] = useState(todayLocalIso());
  const [maturityDate, setMaturityDate] = useState("");
  const [expectedPayout, setExpectedPayout] = useState("");
  const [categoryId, setCategoryId] = useState<string>("");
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
    if (!startDate) {
      setError(t("err_fecha_vacia"));
      return;
    }
    const premiumNum = monthlyPremium === "" ? 0 : Number(monthlyPremium);
    if (Number.isNaN(premiumNum) || premiumNum < 0) {
      setError(t("err_monto_mayor_cero"));
      return;
    }
    const payoutNum = expectedPayout === "" ? null : Number(expectedPayout);
    if (payoutNum !== null && (Number.isNaN(payoutNum) || payoutNum < 0)) {
      setError(t("err_monto_mayor_cero"));
      return;
    }

    try {
      const created = await createPolicy.mutateAsync({
        name: name.trim(),
        currency,
        start_date: startDate,
        provider: provider.trim() || null,
        policy_number: policyNumber.trim() || null,
        maturity_date: maturityDate || null,
        monthly_premium: premiumNum,
        expected_payout: payoutNum,
        category_id: categoryId ? Number(categoryId) : null,
        note: note.trim() || null,
      });
      setSuccess(t("success_poliza_guardada"));
      setName("");
      setProvider("");
      setPolicyNumber("");
      setMonthlyPremium("");
      setMaturityDate("");
      setExpectedPayout("");
      setNote("");
      onSaved?.(created.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error");
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_nombre_poliza")}</label>
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
        />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_aseguradora")}</label>
          <input
            type="text"
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_numero_poliza")}</label>
          <input
            type="text"
            value={policyNumber}
            onChange={(e) => setPolicyNumber(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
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
          <label className="block text-sm font-medium text-gray-700">{t("label_prima_mensual")}</label>
          <input
            type="number"
            min="0"
            step="any"
            value={monthlyPremium}
            onChange={(e) => setMonthlyPremium(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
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
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_fecha_vencimiento")}</label>
          <input
            type="date"
            value={maturityDate}
            onChange={(e) => setMaturityDate(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_pago_esperado")}</label>
          <input
            type="number"
            min="0"
            step="any"
            value={expectedPayout}
            onChange={(e) => setExpectedPayout(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_categoria_prima")}</label>
          <select
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">—</option>
            {categories?.map((cat) => (
              <option key={cat.id} value={cat.id}>
                {translateCategory(cat.display_name)}
              </option>
            ))}
          </select>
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

      {error && <p className="text-sm text-red-600">{error}</p>}
      {success && <p className="text-sm text-green-700">{success}</p>}

      <button
        type="submit"
        disabled={createPolicy.isPending}
        className="w-full rounded-md bg-gray-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
      >
        {t("btn_guardar")}
      </button>
    </form>
  );
}
