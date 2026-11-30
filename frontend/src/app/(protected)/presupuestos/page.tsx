"use client";

import { useState } from "react";
import { Card } from "@/components/ui/Card";
import { SegmentedTabs } from "@/components/ui/SegmentedTabs";
import { BudgetProgressList } from "@/components/presupuestos/BudgetProgressList";
import { HouseholdBudgetProgressList } from "@/components/presupuestos/HouseholdBudgetProgressList";
import { NewBudgetForm } from "@/components/presupuestos/NewBudgetForm";
import { BudgetsConfiguredList } from "@/components/presupuestos/BudgetsConfiguredList";
import { useT } from "@/lib/i18n/useT";

type Tab = "personal" | "household" | "setup";

function currentMonth(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

// Three short views instead of one 5000px scroll: how I am doing, how we are
// doing, and the controls to change either.
export default function PresupuestosPage() {
  const { t } = useT();
  const [tab, setTab] = useState<Tab>("personal");

  return (
    <div className="mx-auto flex max-w-lg flex-col gap-4">
      <SegmentedTabs<Tab>
        value={tab}
        onChange={setTab}
        tabs={[
          { id: "personal", label: t("tab_presupuesto_personal") },
          { id: "household", label: t("tab_presupuesto_hogar") },
          { id: "setup", label: t("tab_presupuesto_configurar") },
        ]}
      />

      {tab === "personal" && (
        <section className="space-y-3">
          <p className="text-sm text-gray-500">
            {t("caption_presupuesto_mes_vigente", { month: currentMonth() })}
          </p>
          <BudgetProgressList />
        </section>
      )}

      {tab === "household" && (
        <section className="space-y-3">
          <p className="text-sm text-gray-500">{t("caption_presupuesto_hogar")}</p>
          <HouseholdBudgetProgressList />
        </section>
      )}

      {tab === "setup" && (
        <>
          <section className="space-y-2">
            <div>
              <h2 className="text-sm font-semibold text-gray-900">{t("subheader_configurar_presupuestos")}</h2>
              <p className="text-xs text-gray-500">{t("caption_presupuesto_arrastre")}</p>
            </div>
            <Card>
              <NewBudgetForm />
            </Card>
          </section>

          <section className="space-y-2">
            <h2 className="text-sm font-semibold text-gray-900">{t("subheader_presupuestos_configurados")}</h2>
            <BudgetsConfiguredList />
          </section>
        </>
      )}
    </div>
  );
}
