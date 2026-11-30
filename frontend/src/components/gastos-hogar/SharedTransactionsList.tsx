"use client";

import { useMemo, useState } from "react";
import { Card } from "@/components/ui/Card";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";
import type { TransactionListItem } from "@/lib/api/types";

type PayerFilter = "all" | "owner" | "partner";

export function SharedTransactionsList({
  currency,
  transactions,
  ownerName,
  partnerName,
  partnerAccounts,
}: {
  currency: string;
  transactions: TransactionListItem[];
  ownerName: string;
  partnerName: string;
  partnerAccounts: Set<string>; // the partner's virtual ledger accounts
}) {
  const { t, translateAccount, translateCategory } = useT();
  const [payerFilter, setPayerFilter] = useState<PayerFilter>("all");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");

  // Category options come from every payer in this currency/month slice —
  // matches app_pages/gastos_hogar.py, which computes them before applying
  // the payer filter, not after.
  const categoryOptions = useMemo(
    () => [...new Set(transactions.map((tx) => tx.category))].sort(),
    [transactions],
  );

  const rows = useMemo(() => {
    return transactions.filter((tx) => {
      if (payerFilter === "partner" && !partnerAccounts.has(tx.account)) return false;
      if (payerFilter === "owner" && partnerAccounts.has(tx.account)) return false;
      if (categoryFilter !== "all" && tx.category !== categoryFilter) return false;
      return true;
    });
  }, [transactions, payerFilter, categoryFilter, partnerAccounts]);

  return (
    <Card className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_pagado_por")}</label>
          <select
            value={payerFilter}
            onChange={(e) => setPayerFilter(e.target.value as PayerFilter)}
            className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
          >
            <option value="all">{t("opt_todos")}</option>
            <option value="owner">{ownerName}</option>
            <option value="partner">{partnerName}</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">{t("label_categoria")}</label>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
          >
            <option value="all">{t("opt_todas")}</option>
            {categoryOptions.map((cat) => (
              <option key={cat} value={cat}>
                {translateCategory(cat)}
              </option>
            ))}
          </select>
        </div>
      </div>

      <p className="text-xs text-gray-500">{t("caption_n_movimientos", { n: rows.length })}</p>

      <ul className="divide-y divide-gray-100">
        {rows.map((tx) => (
          <li key={tx.id} className="flex items-center justify-between gap-2 py-2 text-sm">
            <div className="min-w-0 flex-1">
              <div className="truncate font-medium text-gray-900">
                {translateCategory(tx.category)}
                {tx.payee ? ` · ${tx.payee}` : ""}
              </div>
              <div className="truncate text-xs text-gray-500">
                {tx.date.slice(0, 10)} · {translateAccount(tx.account)}
                {tx.note ? ` · ${tx.note}` : ""}
              </div>
            </div>
            <div
              className={`shrink-0 pl-3 font-medium ${
                tx.type === "income" ? "text-green-700" : "text-gray-900"
              }`}
            >
              {tx.type === "income" ? "+" : "-"}
              {fmtAmount(tx.amount, currency)}
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}
