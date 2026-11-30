"use client";

import { useState } from "react";
import { Card } from "@/components/ui/Card";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { LedgerFilters, type LedgerFilterState } from "@/components/transacciones/LedgerFilters";
import { LedgerTable } from "@/components/transacciones/LedgerTable";
import { AddTransactionForm } from "@/components/transacciones/AddTransactionForm";
import { AddTransferForm } from "@/components/transacciones/AddTransferForm";
import { useT } from "@/lib/i18n/useT";

const TABS = ["ledger", "addTx", "addTransfer"] as const;
type Tab = (typeof TABS)[number];

const EMPTY_FILTERS: LedgerFilterState = {
  accountType: "",
  accountIds: [],
  categoryId: "",
  dateFrom: "",
  dateTo: "",
  onlyReview: false,
  onlyShared: false,
};

export default function TransaccionesPage() {
  const { t } = useT();
  const [tab, setTab] = useState<Tab>("ledger");
  const [filters, setFilters] = useState<LedgerFilterState>(EMPTY_FILTERS);
  // Filters start folded: six controls used to fill the first screen before the first movement.
  const [showFilters, setShowFilters] = useState(false);
  const activeFilters = [
    filters.accountType,
    filters.accountIds.length > 0,
    filters.categoryId,
    filters.dateFrom,
    filters.dateTo,
    filters.onlyReview,
    filters.onlyShared,
  ].filter(Boolean).length;

  const tabLabels: Record<Tab, string> = {
    ledger: t("tab_movimientos"),
    addTx: t("tab_agregar_tx"),
    addTransfer: t("tab_agregar_transferencia"),
  };

  return (
    <div className="mx-auto flex max-w-lg flex-col gap-4">
      <SegmentedTabs<Tab>
        value={tab}
        onChange={setTab}
        tabs={TABS.map((id) => ({ id, label: tabLabels[id] }))}
      />

      {tab === "ledger" && (
        <>
          <div className="flex items-center gap-2">
            <button
              type="button"
              aria-expanded={showFilters}
              onClick={() => setShowFilters((open) => !open)}
              className="flex flex-1 items-center justify-between rounded-md border border-gray-300 bg-white px-3 text-sm font-medium text-gray-700"
            >
              <span>
                {t("btn_filtros")}
                {activeFilters > 0 && (
                  <span className="ml-2 rounded-full bg-gray-900 px-2 py-0.5 text-xs text-white">
                    {activeFilters}
                  </span>
                )}
              </span>
              <span aria-hidden className="text-gray-500">
                {showFilters ? "▴" : "▾"}
              </span>
            </button>
            {activeFilters > 0 && (
              <button
                type="button"
                onClick={() => setFilters(EMPTY_FILTERS)}
                className="rounded-md px-3 text-sm text-gray-500 underline"
              >
                {t("btn_limpiar_filtros")}
              </button>
            )}
          </div>
          {showFilters && (
            <Card>
              <LedgerFilters value={filters} onChange={setFilters} />
            </Card>
          )}
          <Card>
            <LedgerTable key={JSON.stringify(filters)} filters={filters} />
          </Card>
        </>
      )}

      {tab === "addTx" && (
        <Card>
          <AddTransactionForm />
        </Card>
      )}

      {tab === "addTransfer" && (
        <Card>
          <AddTransferForm />
        </Card>
      )}
    </div>
  );
}
