"use client";

import { useState } from "react";
import { Card } from "@/components/ui/Card";
import { AccountsList } from "@/components/cuentas/AccountsList";
import { ArchivedAccountsList } from "@/components/cuentas/ArchivedAccountsList";
import { NewAccountForm } from "@/components/cuentas/NewAccountForm";
import { useT } from "@/lib/i18n/useT";

const TABS = ["active", "archived", "new"] as const;
type Tab = (typeof TABS)[number];

export default function CuentasPage() {
  const { t } = useT();
  const [tab, setTab] = useState<Tab>("active");

  const tabLabels: Record<Tab, string> = {
    active: t("tab_activas"),
    archived: t("tab_archivadas"),
    new: t("tab_nueva_cuenta"),
  };

  return (
    <div className="mx-auto flex max-w-lg flex-col gap-4">
      <div className="flex gap-1 rounded-lg bg-gray-100 p-1 text-xs font-medium">
        {TABS.map((tabKey) => (
          <button
            key={tabKey}
            type="button"
            onClick={() => setTab(tabKey)}
            className={`flex-1 rounded-md py-1.5 ${
              tab === tabKey ? "bg-white text-gray-900 shadow-sm" : "text-gray-500"
            }`}
          >
            {tabLabels[tabKey]}
          </button>
        ))}
      </div>

      {tab === "active" && <AccountsList />}
      {tab === "archived" && <ArchivedAccountsList />}
      {tab === "new" && (
        <Card>
          <NewAccountForm onSaved={() => setTab("active")} />
        </Card>
      )}
    </div>
  );
}
