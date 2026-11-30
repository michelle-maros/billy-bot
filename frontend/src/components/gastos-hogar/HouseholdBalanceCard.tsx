"use client";

import { Fragment } from "react";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useHouseholdBalance } from "@/lib/api/hooks/household";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

// info_le_debe is stored as "**{owed_by}** le debe a **{other}** {amount}."
// (translations.py, meant for Streamlit's Markdown renderer). This frontend
// has no Markdown layer anywhere else, so render the **bold** spans by hand
// rather than showing the literal asterisks.
function renderBold(text: string) {
  const parts = text.split("**");
  return parts.map((part, i) =>
    i % 2 === 1 ? <strong key={i}>{part}</strong> : <Fragment key={i}>{part}</Fragment>,
  );
}

export function HouseholdBalanceCard({
  currency,
  dateFrom,
  dateTo,
  ownerName,
  partnerName,
}: {
  currency: string;
  dateFrom?: string;
  dateTo?: string;
  ownerName: string;
  partnerName: string;
}) {
  const { t } = useT();
  const { data: balance, isLoading, error } = useHouseholdBalance(currency, dateFrom, dateTo);

  if (isLoading) {
    return (
      <Card className="space-y-2">
        <Skeleton className="h-5 w-24" />
        <Skeleton className="h-16 w-full" />
      </Card>
    );
  }

  if (error || !balance) return <Card className="text-sm text-red-600">{(error as Error)?.message}</Card>;

  return (
    <Card className="space-y-3">
      <h3 className="text-sm font-semibold text-gray-900">{currency}</h3>
      <div className="grid grid-cols-3 gap-2 text-sm">
        <div>
          <div className="text-xs text-gray-500">
            {t("label_pagado_por")} {ownerName}
          </div>
          <div className="font-medium text-gray-900">{fmtAmount(balance.owner_paid, currency)}</div>
        </div>
        <div>
          <div className="text-xs text-gray-500">
            {t("label_pagado_por")} {partnerName}
          </div>
          <div className="font-medium text-gray-900">{fmtAmount(balance.partner_paid, currency)}</div>
        </div>
        <div>
          <div className="text-xs text-gray-500">{t("metric_total_compartido")}</div>
          <div className="font-medium text-gray-900">{fmtAmount(balance.total, currency)}</div>
        </div>
      </div>
      {balance.owed_by_role ? (
        <p className="rounded-md bg-blue-50 px-3 py-2 text-sm text-blue-900">
          {renderBold(
            t("info_le_debe", {
              owed_by: balance.owed_by_role === "partner" ? partnerName : ownerName,
              other: balance.owed_by_role === "partner" ? ownerName : partnerName,
              amount: fmtAmount(balance.owed_amount, currency),
            }),
          )}
        </p>
      ) : (
        <p className="rounded-md bg-green-50 px-3 py-2 text-sm text-green-800">
          {t("success_cuentas_iguales")}
        </p>
      )}
    </Card>
  );
}
