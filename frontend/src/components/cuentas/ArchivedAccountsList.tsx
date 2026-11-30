"use client";

import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAccountBalances, useUpdateAccount } from "@/lib/api/hooks/accounts";
import { useT } from "@/lib/i18n/useT";
import { fmtAmount } from "@/lib/format";

export function ArchivedAccountsList() {
  const { t, translateAccount, accountTypeLabel } = useT();
  const { data, isLoading, error } = useAccountBalances(false, true);
  const updateAccount = useUpdateAccount();

  const archived = (data ?? []).filter((row) => row.is_archived);

  if (isLoading) {
    return (
      <Card className="space-y-2">
        <Skeleton className="h-16 w-full" />
      </Card>
    );
  }

  if (error) return <Card className="text-sm text-red-600">{(error as Error).message}</Card>;

  if (archived.length === 0) {
    return <Card className="text-sm text-gray-500">{t("caption_sin_archivadas")}</Card>;
  }

  return (
    <Card>
      <ul className="divide-y divide-gray-100">
        {archived.map((row) => (
          <li key={row.account_id} className="flex items-center justify-between gap-2 py-2">
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm text-gray-900">
                {accountTypeLabel(row.account_type)} · {translateAccount(row.name)}
              </div>
              <div className="text-sm font-medium text-gray-500">{fmtAmount(row.balance, row.currency)}</div>
            </div>
            <button
              type="button"
              disabled={updateAccount.isPending}
              onClick={() => updateAccount.mutate({ id: row.account_id, is_archived: false })}
              className="whitespace-nowrap rounded-md border border-gray-300 px-2 py-1 text-xs text-gray-600 disabled:opacity-50"
            >
              {t("btn_reactivar")}
            </button>
          </li>
        ))}
      </ul>
    </Card>
  );
}
