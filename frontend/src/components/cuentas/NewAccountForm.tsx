"use client";

import { useState, type FormEvent } from "react";
import { useCreateAccount } from "@/lib/api/hooks/accounts";
import { useT } from "@/lib/i18n/useT";
import { ACCOUNT_TYPES, CURRENCIES, type AccountType } from "@/lib/constants";
import { ApiError } from "@/lib/api/client";

export function NewAccountForm({ onSaved }: { onSaved?: () => void }) {
  const { t, accountTypeLabel } = useT();
  const createAccount = useCreateAccount();

  const [name, setName] = useState("");
  const [currency, setCurrency] = useState<(typeof CURRENCIES)[number]>("COP");
  const [accountType, setAccountType] = useState<AccountType>("cash");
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

    try {
      await createAccount.mutateAsync({ name: name.trim(), currency, account_type: accountType });
      setSuccess(t("success_cuenta_creada", { name: name.trim() }));
      setName("");
      onSaved?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error");
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label className="block text-sm font-medium text-gray-700">{t("label_nombre_cuenta")}</label>
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
        />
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
        <label className="block text-sm font-medium text-gray-700">{t("label_tipo_cuenta")}</label>
        <select
          value={accountType}
          onChange={(e) => setAccountType(e.target.value as AccountType)}
          className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
        >
          {ACCOUNT_TYPES.map((opt) => (
            <option key={opt} value={opt}>
              {accountTypeLabel(opt)}
            </option>
          ))}
        </select>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {success && <p className="text-sm text-green-700">{success}</p>}

      <button
        type="submit"
        disabled={createAccount.isPending}
        className="w-full rounded-md bg-gray-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
      >
        {t("btn_crear_cuenta")}
      </button>
    </form>
  );
}
