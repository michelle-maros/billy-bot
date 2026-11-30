"use client";

import { useMemo, useState, type FormEvent } from "react";
import { useAccounts } from "@/lib/api/hooks/accounts";
import { useCreateTransfer } from "@/lib/api/hooks/transfers";
import { useT } from "@/lib/i18n/useT";
import { ApiError } from "@/lib/api/client";
import { todayLocalIso } from "@/lib/format";

export function AddTransferForm({ onSaved }: { onSaved?: () => void }) {
  const { t, translateAccount } = useT();
  const { data: accounts } = useAccounts();
  const createTransfer = useCreateTransfer();

  const [fromAccountId, setFromAccountId] = useState<number | "">("");
  const [toAccountId, setToAccountId] = useState<number | "">("");
  const [fromAmount, setFromAmount] = useState("");
  const [toAmount, setToAmount] = useState("");
  const [date, setDate] = useState(todayLocalIso());
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const fromAccount = accounts?.find((a) => a.id === fromAccountId);
  const toAccount = accounts?.find((a) => a.id === toAccountId);
  const sameCurrency = useMemo(
    () => Boolean(fromAccount && toAccount && fromAccount.currency === toAccount.currency),
    [fromAccount, toAccount],
  );

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(false);

    const from = Number(fromAmount);
    const to = sameCurrency ? from : Number(toAmount);
    if (!fromAccountId || !toAccountId || !from || from <= 0 || !to || to <= 0) {
      setError(t("err_monto_mayor_cero"));
      return;
    }

    try {
      await createTransfer.mutateAsync({
        from_account_id: Number(fromAccountId),
        to_account_id: Number(toAccountId),
        from_amount: from,
        to_amount: to,
        date: `${date}T12:00:00.000Z`,
        note: note || null,
      });
      setSuccess(true);
      setFromAmount("");
      setToAmount("");
      setNote("");
      onSaved?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error");
    }
  }

  if (!accounts || accounts.length < 2) {
    return <p className="text-sm text-gray-500">{t("info_necesitas_2_cuentas")}</p>;
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_desde")}</label>
        <select
          value={fromAccountId}
          onChange={(e) => setFromAccountId(e.target.value ? Number(e.target.value) : "")}
          className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
        >
          <option value="" disabled>
            {t("label_desde")}
          </option>
          {accounts.map((acc) => (
            <option key={acc.id} value={acc.id}>
              {translateAccount(acc.name)} ({acc.currency})
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_hacia")}</label>
        <select
          value={toAccountId}
          onChange={(e) => setToAccountId(e.target.value ? Number(e.target.value) : "")}
          className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
        >
          <option value="" disabled>
            {t("label_hacia")}
          </option>
          {accounts.map((acc) => (
            <option key={acc.id} value={acc.id}>
              {translateAccount(acc.name)} ({acc.currency})
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700">
          {t("label_monto_sale", { currency: fromAccount?.currency ?? "" })}
        </label>
        <input
          type="number"
          min="0"
          step="any"
          value={fromAmount}
          onChange={(e) => setFromAmount(e.target.value)}
          className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
        />
      </div>

      {sameCurrency ? (
        <p className="text-xs text-gray-500">
          {t("label_monto_entra", { currency: toAccount?.currency ?? "" })}: {fromAmount || "0"}
        </p>
      ) : (
        <div>
          <label className="block text-sm font-medium text-gray-700">
            {t("label_monto_entra", { currency: toAccount?.currency ?? "" })}
          </label>
          <input
            type="number"
            min="0"
            step="any"
            value={toAmount}
            onChange={(e) => setToAmount(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
      )}

      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_fecha")}</label>
        <input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
        />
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
      {success && <p className="text-sm text-green-700">{t("success_tx_guardada")}</p>}

      <button
        type="submit"
        disabled={createTransfer.isPending}
        className="w-full rounded-md bg-gray-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
      >
        {t("btn_guardar")}
      </button>
    </form>
  );
}
