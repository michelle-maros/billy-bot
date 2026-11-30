"use client";

import { useState, type FormEvent } from "react";
import { useAccounts } from "@/lib/api/hooks/accounts";
import { useCreateTransaction } from "@/lib/api/hooks/transactions";
import { useCreateCategory } from "@/lib/api/hooks/categories";
import { CategoryCombobox } from "./CategoryCombobox";
import { useT } from "@/lib/i18n/useT";
import { LABEL_SHARED_COUPLE, LABEL_SHARED_COUPLE_SETTLED, PAYMENT_TYPES, TRANSACTION_TYPES } from "@/lib/constants";
import { ApiError } from "@/lib/api/client";
import { todayLocalIso } from "@/lib/format";

type SharedMode = "none" | "shared" | "shared_settled";

function labelForSharedMode(mode: SharedMode): string | null {
  if (mode === "shared") return LABEL_SHARED_COUPLE;
  if (mode === "shared_settled") return LABEL_SHARED_COUPLE_SETTLED;
  return null;
}

function nowTime() {
  return new Date().toTimeString().slice(0, 5);
}

export function AddTransactionForm({ onSaved }: { onSaved?: () => void }) {
  const { t, translateAccount } = useT();
  const { data: accounts } = useAccounts();
  const createCategory = useCreateCategory();
  const createTransaction = useCreateTransaction();

  const [accountId, setAccountId] = useState<number | "">("");
  const [type, setType] = useState<(typeof TRANSACTION_TYPES)[number]>("expense");
  const [categoryId, setCategoryId] = useState<number | null>(null);
  const [newCategoryName, setNewCategoryName] = useState("");
  const [amount, setAmount] = useState("");
  const [paymentType, setPaymentType] = useState<(typeof PAYMENT_TYPES)[number]>("cash");
  const [date, setDate] = useState(todayLocalIso());
  const [time, setTime] = useState(nowTime());
  const [note, setNote] = useState("");
  const [payee, setPayee] = useState("");
  const [sharedMode, setSharedMode] = useState<SharedMode>("none");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(false);

    const numericAmount = Number(amount);
    if (!numericAmount || numericAmount <= 0) {
      setError(t("err_monto_mayor_cero"));
      return;
    }
    if (!accountId) return;

    try {
      let finalCategoryId = categoryId;
      if (!finalCategoryId) {
        if (!newCategoryName.trim()) {
          setError(t("err_falta_categoria"));
          return;
        }
        const created = await createCategory.mutateAsync({ name: newCategoryName.trim() });
        finalCategoryId = created.id;
      }

      await createTransaction.mutateAsync({
        account_id: Number(accountId),
        category_id: finalCategoryId,
        type,
        payment_type: paymentType,
        amount: numericAmount,
        date: `${date}T${time}:00.000Z`,
        note: note || null,
        payee: payee || null,
        labels: labelForSharedMode(sharedMode),
      });

      setSuccess(true);
      setAmount("");
      setNote("");
      setPayee("");
      setCategoryId(null);
      setNewCategoryName("");
      setSharedMode("none");
      onSaved?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error");
    }
  }

  const submitting = createCategory.isPending || createTransaction.isPending;

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_cuenta")}</label>
        <select
          value={accountId}
          onChange={(e) => setAccountId(e.target.value ? Number(e.target.value) : "")}
          className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
        >
          <option value="" disabled>
            {t("label_cuenta")}
          </option>
          {accounts?.map((acc) => (
            <option key={acc.id} value={acc.id}>
              {translateAccount(acc.name)} ({acc.currency})
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_tipo")}</label>
        <select
          value={type}
          onChange={(e) => setType(e.target.value as (typeof TRANSACTION_TYPES)[number])}
          className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
        >
          <option value="expense">{t("opt_gasto")}</option>
          <option value="income">{t("opt_ingreso")}</option>
        </select>
      </div>

      <CategoryCombobox
        categoryId={categoryId}
        onCategoryIdChange={setCategoryId}
        newCategoryName={newCategoryName}
        onNewCategoryNameChange={setNewCategoryName}
      />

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

      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_medio_pago")}</label>
        <select
          value={paymentType}
          onChange={(e) => setPaymentType(e.target.value as (typeof PAYMENT_TYPES)[number])}
          className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
        >
          <option value="cash">{t("pay_cash")}</option>
          <option value="credit_card">{t("pay_credit_card")}</option>
          <option value="transfer">{t("pay_transfer")}</option>
        </select>
      </div>

      <div className="grid grid-cols-2 gap-2">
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
          <label className="block text-sm font-medium text-gray-700">{t("label_hora")}</label>
          <input
            type="time"
            value={time}
            onChange={(e) => setTime(e.target.value)}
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

      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_beneficiario")}</label>
        <input
          type="text"
          value={payee}
          onChange={(e) => setPayee(e.target.value)}
          className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
        />
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_compartido_pareja")}</label>
        <select
          value={sharedMode}
          onChange={(e) => setSharedMode(e.target.value as SharedMode)}
          className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
        >
          <option value="none">{t("opt_compartido_no")}</option>
          <option value="shared">{t("opt_compartido_pendiente")}</option>
          <option value="shared_settled">{t("opt_compartido_saldado")}</option>
        </select>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {success && <p className="text-sm text-green-700">{t("success_tx_guardada")}</p>}

      <button
        type="submit"
        disabled={submitting || !accountId}
        className="w-full rounded-md bg-gray-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
      >
        {t("btn_guardar")}
      </button>
    </form>
  );
}
