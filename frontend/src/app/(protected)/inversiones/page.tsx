"use client";

import { useState } from "react";
import { Card } from "@/components/ui/Card";
import { PolicyStatusCard } from "@/components/inversiones/PolicyStatusCard";
import { PolicyValuesTab } from "@/components/inversiones/PolicyValuesTab";
import { PolicyPaymentsTab } from "@/components/inversiones/PolicyPaymentsTab";
import { NewPolicyForm } from "@/components/inversiones/NewPolicyForm";
import { usePolicies } from "@/lib/api/hooks/investmentPolicies";
import { useT } from "@/lib/i18n/useT";

const TABS = ["status", "values", "payments", "new"] as const;
type Tab = (typeof TABS)[number];

export default function InversionesPage() {
  const { t } = useT();
  const [tab, setTab] = useState<Tab>("status");
  const { data: policies } = usePolicies();
  const [selectedPolicyId, setSelectedPolicyId] = useState<number | null>(null);

  // Mirrors app_pages/inversiones.py's `_policy_picker`: with a single policy
  // there's nothing to choose, so the selector only shows up once there's
  // more than one. Falls back to the first policy once the list loads.
  const policyId = selectedPolicyId ?? policies?.[0]?.id ?? null;

  const tabLabels: Record<Tab, string> = {
    status: t("tab_estado_poliza"),
    values: t("tab_valores_poliza"),
    payments: t("tab_aportes_poliza"),
    new: t("tab_nueva_poliza"),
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

      {tab !== "new" && policies && policies.length > 1 && (
        <Card>
          <label className="block text-sm font-medium text-gray-700">{t("label_nombre_poliza")}</label>
          <select
            value={policyId ?? ""}
            onChange={(e) => setSelectedPolicyId(Number(e.target.value))}
            className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
          >
            {policies.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </Card>
      )}

      {tab === "status" && <PolicyStatusCard policyId={policyId} />}
      {tab === "values" && <PolicyValuesTab policyId={policyId} />}
      {tab === "payments" && <PolicyPaymentsTab policyId={policyId} />}
      {tab === "new" && (
        <Card>
          <NewPolicyForm
            onSaved={(id) => {
              setSelectedPolicyId(id);
              setTab("status");
            }}
          />
        </Card>
      )}
    </div>
  );
}
