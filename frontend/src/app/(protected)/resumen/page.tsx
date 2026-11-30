"use client";

import { NetWorthCard } from "@/components/resumen/NetWorthCard";
import { AccountBalancesByType } from "@/components/resumen/AccountBalancesByType";
import { MonthSummaryCard } from "@/components/resumen/MonthSummaryCard";
import { RecentTransactionsList } from "@/components/resumen/RecentTransactionsList";

export default function ResumenPage() {
  return (
    <div className="mx-auto flex max-w-lg flex-col gap-4">
      <NetWorthCard />
      <MonthSummaryCard />
      <AccountBalancesByType />
      <RecentTransactionsList />
    </div>
  );
}
