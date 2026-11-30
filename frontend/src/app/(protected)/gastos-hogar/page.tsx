"use client";

import { useMemo, useState } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { MultiSelectDropdown } from "@/components/ui/MultiSelectDropdown";
import { HouseholdBalanceCard } from "@/components/gastos-hogar/HouseholdBalanceCard";
import { CategoryBreakdownList } from "@/components/gastos-hogar/CategoryBreakdownList";
import { SharedTransactionsList } from "@/components/gastos-hogar/SharedTransactionsList";
import { useTransactions } from "@/lib/api/hooks/transactions";
import { useHouseholdConfig } from "@/lib/api/hooks/household";
import { useT } from "@/lib/i18n/useT";
import { LABEL_SHARED_COUPLE } from "@/lib/constants";

function lastDayOfMonth(yyyyMM: string): number {
  const [year, month] = yyyyMM.split("-").map(Number);
  return new Date(year, month, 0).getDate();
}

export default function GastosHogarPage() {
  const { t } = useT();
  // Only the shared rows are fetched (the server filters by label) — this page
  // used to download the whole ledger to keep a few dozen of them.
  const { data: sharedData, isLoading: txLoading, error: txError } = useTransactions({
    labels: [LABEL_SHARED_COUPLE],
  });
  const { data: config, isLoading: configLoading, error: configError } = useHouseholdConfig();
  const isLoading = txLoading || configLoading;
  const error = txError ?? configError;

  const shared = useMemo(() => sharedData ?? [], [sharedData]);

  // Each currency's last settlement ('' = never settled).
  function trackingStart(currency: string): string {
    return config?.tracking_start[currency] ?? "";
  }

  const months = useMemo(
    () => [...new Set(shared.map((tx) => tx.date.slice(0, 7)))].sort().reverse(),
    [shared],
  );

  // Empty selection means "Todos" (all months) — mirrors the old "all"
  // sentinel but as a set so several months can be picked at once.
  const [monthFilters, setMonthFilters] = useState<string[]>([]);

  // The transaction list filters to exactly the selected months (skipping
  // any gap between them); the balance/category cards below take a single
  // contiguous date_from/date_to range instead (see their dateFrom/dateTo
  // comment), so a non-contiguous pick (e.g. Jun + Aug) still shows those
  // cards spanning the full Jun-Aug range rather than only the two months.
  const monthFiltered = useMemo(
    () =>
      monthFilters.length === 0 ? shared : shared.filter((tx) => monthFilters.includes(tx.date.slice(0, 7))),
    [shared, monthFilters],
  );

  const currencies = useMemo(
    () => [...new Set(monthFiltered.map((tx) => tx.currency))].sort(),
    [monthFiltered],
  );

  // One currency shown at a time — stacking every currency's cards
  // vertically meant a currency with no recent movements (so it sorted to
  // the bottom, alphabetically or otherwise) was invisible without
  // scrolling past everything else first. Defaults to the first currency
  // once `currencies` is known; if the previously selected one drops out
  // (e.g. a month filter with no movements in it), falls back to the first
  // available rather than rendering nothing.
  const [selectedCurrency, setSelectedCurrency] = useState<string | null>(null);
  const activeCurrency =
    selectedCurrency && currencies.includes(selectedCurrency) ? selectedCurrency : (currencies[0] ?? null);

  const sortedSelected = [...monthFilters].sort();
  const earliestSelected = sortedSelected[0];
  const latestSelected = sortedSelected[sortedSelected.length - 1];

  const dateFrom = monthFilters.length === 0 ? undefined : `${earliestSelected}-01`;
  const dateTo =
    monthFilters.length === 0
      ? undefined
      : `${latestSelected}-${String(lastDayOfMonth(latestSelected)).padStart(2, "0")}T23:59:59`;

  // household_balance()/shared_household_spend_by_category() clamp date_from
  // up to the currency's last settlement but never clamp date_to down — so a
  // month before it reads as "cuentas iguales" rather than "already settled".
  // The exclusion is deliberate (those expenses were settled); this caption
  // only adds the missing context. Per-currency: each settles on its own date.
  function monthPredatesTracking(currency: string): boolean {
    const start = trackingStart(currency);
    return monthFilters.length > 0 && !!start && earliestSelected < start.slice(0, 7);
  }

  if (isLoading) {
    return (
      <div className="mx-auto flex max-w-lg flex-col gap-4">
        <Card>
          <Skeleton className="h-16 w-full" />
        </Card>
      </div>
    );
  }

  if (error) {
    return (
      <div className="mx-auto max-w-lg">
        <Card className="text-sm text-red-600">{(error as Error).message}</Card>
      </div>
    );
  }

  return (
    <div className="mx-auto flex max-w-lg flex-col gap-4">
      <p className="text-xs text-gray-500">{t("caption_gastos_hogar_intro", { partner: config?.partner_name ?? "" })}</p>

      {shared.length === 0 ? (
        <Card className="text-sm text-gray-500">{t("info_sin_gastos_compartidos", { partner: config?.partner_name ?? "" })}</Card>
      ) : (
        <>
          {currencies.length > 1 && (
            <SegmentedTabs<string>
              value={activeCurrency ?? currencies[0]}
              onChange={setSelectedCurrency}
              tabs={currencies.map((currency) => ({ id: currency, label: currency }))}
            />
          )}

          {/* A dropdown, not a pill per month: with years of history that was 30+ buttons. */}
          <MultiSelectDropdown<string>
            options={months.map((m) => ({ value: m, label: m }))}
            selected={monthFilters}
            onChange={setMonthFilters}
            label={t("label_mes")}
            allLabel={t("opt_todos")}
            nSelectedLabel={(n) => t("label_n_meses", { n })}
          />

          {activeCurrency && (
            <div key={activeCurrency} className="space-y-3">
              {monthPredatesTracking(activeCurrency) && (
                <p className="rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-800">
                  {t("caption_balance_no_rastreado", { start: trackingStart(activeCurrency) })}
                </p>
              )}
              <HouseholdBalanceCard
                currency={activeCurrency}
                dateFrom={dateFrom}
                dateTo={dateTo}
                ownerName={config?.owner_name ?? ""}
                partnerName={config?.partner_name ?? ""}
              />
              <CategoryBreakdownList currency={activeCurrency} dateFrom={dateFrom} dateTo={dateTo} />
              <SharedTransactionsList
                currency={activeCurrency}
                transactions={monthFiltered.filter((tx) => tx.currency === activeCurrency)}
                ownerName={config?.owner_name ?? ""}
                partnerName={config?.partner_name ?? ""}
                partnerAccounts={new Set(Object.values(config?.ledger_accounts ?? {}))}
              />
            </div>
          )}
        </>
      )}
    </div>
  );
}
