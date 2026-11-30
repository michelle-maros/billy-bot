"use client";

import { useMemo, useState, type FormEvent } from "react";
import { useCategories } from "@/lib/api/hooks/categories";
import { useUpsertBudget } from "@/lib/api/hooks/budgets";
import { useT } from "@/lib/i18n/useT";
import { CURRENCIES } from "@/lib/constants";
import { ApiError } from "@/lib/api/client";

// Port of app_pages/presupuestos.py's MONTHS: 3 months back to 18 forward
// from the current month, as 'YYYY-MM' strings.
function monthOptions(): string[] {
  const base = new Date();
  base.setDate(1);
  const months: string[] = [];
  for (let delta = -3; delta <= 18; delta++) {
    const d = new Date(base.getFullYear(), base.getMonth() + delta, 1);
    months.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`);
  }
  return months;
}

function currentMonth(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

export function NewBudgetForm({ onSaved }: { onSaved?: () => void }) {
  const { t, translateCategory } = useT();
  const { data: categories, isLoading: categoriesLoading } = useCategories();
  const upsertBudget = useUpsertBudget();

  const months = useMemo(() => monthOptions(), []);
  const [categoryId, setCategoryId] = useState<number | "">("");
  const [currency, setCurrency] = useState<(typeof CURRENCIES)[number]>("COP");
  const [monthlyAmount, setMonthlyAmount] = useState("");
  const [effectiveMonth, setEffectiveMonth] = useState(currentMonth());
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(false);

    if (!categoryId) return;
    const amount = Number(monthlyAmount);
    if (Number.isNaN(amount) || amount < 0) {
      setError(t("err_monto_mayor_cero"));
      return;
    }

    try {
      await upsertBudget.mutateAsync({
        category_id: Number(categoryId),
        currency,
        monthly_amount: amount,
        effective_month: effectiveMonth,
      });
      setSuccess(true);
      onSaved?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error");
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_categoria")}</label>
        <select
          value={categoryId}
          onChange={(e) => setCategoryId(e.target.value ? Number(e.target.value) : "")}
          disabled={categoriesLoading}
          className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
        >
          <option value="" disabled>
            {categoriesLoading ? "…" : t("label_categoria")}
          </option>
          {categories?.map((cat) => (
            <option key={cat.id} value={cat.id}>
              {translateCategory(cat.display_name)}
            </option>
          ))}
        </select>
      </div>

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
        <label className="block text-sm font-medium text-gray-700">{t("label_presupuesto_mensual")}</label>
        <input
          type="number"
          min="0"
          step="any"
          value={monthlyAmount}
          onChange={(e) => setMonthlyAmount(e.target.value)}
          className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
        />
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_vigente_desde")}</label>
        <select
          value={effectiveMonth}
          onChange={(e) => setEffectiveMonth(e.target.value)}
          className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
        >
          {months.map((m) => (
            <option key={m} value={m}>
              {m}
            </option>
          ))}
        </select>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {success && <p className="text-sm text-green-700">{t("success_presupuesto_guardado")}</p>}

      <button
        type="submit"
        disabled={upsertBudget.isPending || !categoryId}
        className="w-full rounded-md bg-gray-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
      >
        {t("btn_guardar")}
      </button>
    </form>
  );
}
