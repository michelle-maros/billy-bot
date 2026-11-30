"use client";

import { useMemo, useState } from "react";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAccounts } from "@/lib/api/hooks/accounts";
import { useTransactions } from "@/lib/api/hooks/transactions";
import { useTransfers } from "@/lib/api/hooks/transfers";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount, todayLocalIso } from "@/lib/format";
import { categoryIcon } from "@/lib/categoryIcon";
import { LABEL_SHARED_COUPLE, LABEL_SHARED_COUPLE_SETTLED } from "@/lib/constants";
import type { LedgerFilterState } from "./LedgerFilters";

const PAGE_SIZE = 200;

// Remounted by the page whenever the filters change (key), so "load more"
// starts again from the first page for every new filter.
export function LedgerTable({ filters }: { filters: LedgerFilterState }) {
  const { t, lang, translateAccount, translateCategory } = useT();
  const { data: accounts } = useAccounts();
  const [limit, setLimit] = useState(PAGE_SIZE);

  // Account filters (type and/or explicit picks) resolve to ids sent to the
  // server. null = no account filter; [] = a filter that matches no account.
  const accountFilterActive = filters.accountIds.length > 0 || !!filters.accountType;
  const accountIds = useMemo(() => {
    if (!accountFilterActive) return null;
    if (!accounts) return undefined; // still loading
    const picked = new Set(filters.accountIds);
    return accounts
      .filter((acc) => !filters.accountType || acc.account_type === filters.accountType)
      .filter((acc) => picked.size === 0 || picked.has(acc.id))
      .map((acc) => acc.id);
  }, [accountFilterActive, accounts, filters.accountIds, filters.accountType]);

  const ready = accountIds !== undefined && !(accountIds !== null && accountIds.length === 0);
  const dateTo = filters.dateTo ? `${filters.dateTo}T23:59:59` : undefined;

  const { data: txData, isLoading: txLoading, error: txError } = useTransactions(
    {
      account_id: accountIds ?? undefined,
      category_id: filters.categoryId || undefined,
      date_from: filters.dateFrom || undefined,
      date_to: dateTo,
      needs_review: filters.onlyReview || undefined,
      labels: filters.onlyShared ? [LABEL_SHARED_COUPLE, LABEL_SHARED_COUPLE_SETTLED] : undefined,
      limit,
    },
    { enabled: ready },
  );

  // A transfer moves money between two of your OWN accounts — it has no
  // category, no needs_review flag, and is never shared-couple. So those
  // filters exclude every transfer outright; an account filter matches if
  // EITHER side is a selected account (handled by the server).
  const transfersApply = !filters.categoryId && !filters.onlyReview && !filters.onlyShared;
  const { data: transferData, isLoading: transferLoading, error: transferError } = useTransfers(
    {
      account_id: accountIds ?? undefined,
      date_from: filters.dateFrom || undefined,
      date_to: dateTo,
      limit,
    },
    { enabled: ready && transfersApply },
  );

  const isLoading = ready && (txLoading || (transfersApply && transferLoading));
  const error = txError ?? (transfersApply ? transferError : null);

  // Both lists are the newest `limit` rows of their kind, so the newest
  // `limit` rows of the merge are exact; more may exist if either list is full.
  const txRows = useMemo(() => (ready ? (txData ?? []) : []), [ready, txData]);
  const transferRows = useMemo(
    () => (ready && transfersApply ? (transferData ?? []) : []),
    [ready, transfersApply, transferData],
  );
  const hasMore = txRows.length >= limit || transferRows.length >= limit;

  const rows = useMemo(() => {
    const merged = [
      ...txRows.map((tx) => ({ kind: "tx" as const, date: tx.date, tx })),
      ...transferRows.map((tr) => ({ kind: "transfer" as const, date: tr.date, tr })),
    ];
    merged.sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
    return merged.slice(0, limit);
  }, [txRows, transferRows, limit]);

  if (isLoading) {
    return (
      <div className="space-y-2">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-12 w-full" />
        ))}
      </div>
    );
  }

  if (error) return <p className="text-sm text-red-600">{(error as Error).message}</p>;

  // Rows are already newest first, so grouping by day only starts a new
  // heading when the date changes. The date leaves each row and becomes the heading.
  const today = todayLocalIso();
  const yesterday = (() => {
    const d = new Date();
    d.setDate(d.getDate() - 1);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  })();
  const dayLabel = (iso: string) => {
    if (iso === today) return t("label_hoy");
    if (iso === yesterday) return t("label_ayer");
    const [y, m, d] = iso.split("-").map(Number);
    return new Date(y, m - 1, d).toLocaleDateString(lang === "es" ? "es-ES" : "en-US", {
      weekday: "short",
      day: "numeric",
      month: "short",
    });
  };
  const icon = "flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gray-100 text-base";

  return (
    <div>
      <p className="mb-2 text-xs text-gray-500">
        {t("caption_n_movimientos", { n: hasMore ? `${rows.length}+` : rows.length })}
      </p>
      <ul>
        {rows.map((row, i) => {
          const day = row.date.slice(0, 10);
          const newDay = i === 0 || rows[i - 1].date.slice(0, 10) !== day;
          return (
            <li key={row.kind === "tx" ? `tx-${row.tx.id}` : `transfer-${row.tr.id}`}>
              {newDay && (
                <div className="mt-3 border-b border-gray-100 pb-1 text-xs font-medium text-gray-500 first:mt-0">
                  {dayLabel(day)}
                </div>
              )}
              {row.kind === "tx" ? (
                <div className="flex items-center gap-3 py-2 text-sm">
                  <span className={icon} aria-hidden>
                    {categoryIcon(row.tx.category_group)}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="font-medium text-gray-900">{translateCategory(row.tx.category)}</div>
                    <div className="break-words text-xs text-gray-500">
                      {[row.tx.payee, translateAccount(row.tx.account), row.tx.note].filter(Boolean).join(" · ")}
                      {row.tx.needs_review === 1 && <span className="ml-1 text-amber-600">⚠</span>}
                    </div>
                  </div>
                  <div
                    className={`shrink-0 whitespace-nowrap font-medium ${
                      row.tx.type === "income" ? "text-green-700" : "text-gray-900"
                    }`}
                  >
                    {row.tx.type === "income" ? "+" : "-"}
                    {fmtAmount(row.tx.amount, row.tx.currency)}
                  </div>
                </div>
              ) : (
                <div className="flex items-center gap-3 py-2 text-sm">
                  <span className={icon} aria-hidden>
                    🔁
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="font-medium text-gray-900">{t("pay_transfer")}</div>
                    <div className="break-words text-xs text-gray-500">
                      {translateAccount(row.tr.from_account)} → {translateAccount(row.tr.to_account)}
                      {row.tr.note ? ` · ${row.tr.note}` : ""}
                    </div>
                  </div>
                  <div className="shrink-0 whitespace-nowrap text-right font-medium text-gray-900">
                    <div>-{fmtAmount(row.tr.from_amount, row.tr.from_currency)}</div>
                    {(row.tr.to_currency !== row.tr.from_currency || row.tr.to_amount !== row.tr.from_amount) && (
                      <div className="text-xs text-gray-500">+{fmtAmount(row.tr.to_amount, row.tr.to_currency)}</div>
                    )}
                  </div>
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {hasMore && (
        <button
          type="button"
          onClick={() => setLimit((n) => n + PAGE_SIZE)}
          className="mt-3 w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-700"
        >
          {t("btn_cargar_mas")}
        </button>
      )}
    </div>
  );
}
