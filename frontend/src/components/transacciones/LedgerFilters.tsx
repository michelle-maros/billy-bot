"use client";

import { useAccounts } from "@/lib/api/hooks/accounts";
import { useCategories } from "@/lib/api/hooks/categories";
import { useT } from "@/lib/i18n/useT";
import { MultiSelectDropdown } from "@/components/ui/MultiSelectDropdown";
import { ACCOUNT_TYPES, type AccountType } from "@/lib/constants";

export type LedgerFilterState = {
  accountType: AccountType | "";
  accountIds: number[];
  categoryId: number | "";
  dateFrom: string;
  dateTo: string;
  onlyReview: boolean;
  onlyShared: boolean;
};

type Props = {
  value: LedgerFilterState;
  onChange: (next: LedgerFilterState) => void;
};

export function LedgerFilters({ value, onChange }: Props) {
  const { t, translateAccount, translateCategory, accountTypeLabel } = useT();
  const { data: accounts } = useAccounts();
  const { data: categories } = useCategories();

  function set<K extends keyof LedgerFilterState>(key: K, val: LedgerFilterState[K]) {
    onChange({ ...value, [key]: val });
  }

  // Picking a type narrows the account picker to that type and drops any
  // already-selected accounts of another type, so the two never contradict.
  const typedAccounts = (accounts ?? []).filter(
    (acc) => !value.accountType || acc.account_type === value.accountType,
  );

  function setAccountType(accountType: AccountType | "") {
    const allowed = new Set(
      (accounts ?? []).filter((acc) => !accountType || acc.account_type === accountType).map((acc) => acc.id),
    );
    onChange({ ...value, accountType, accountIds: value.accountIds.filter((id) => allowed.has(id)) });
  }

  return (
    <div className="grid grid-cols-2 gap-2 text-sm">
      <select
        value={value.accountType}
        onChange={(e) => setAccountType(e.target.value as AccountType | "")}
        className="col-span-2 rounded-md border border-gray-300 bg-white px-2 py-1.5"
      >
        <option value="">{t("label_tipo_cuenta")}: {t("opt_todas")}</option>
        {ACCOUNT_TYPES.map((type) => (
          <option key={type} value={type}>
            {accountTypeLabel(type)}
          </option>
        ))}
      </select>

      <div className="col-span-2">
        <MultiSelectDropdown
          options={typedAccounts.map((acc) => ({ value: acc.id, label: translateAccount(acc.name) ?? acc.name }))}
          selected={value.accountIds}
          onChange={(next) => set("accountIds", next)}
          label={t("label_cuenta")}
          allLabel={t("opt_todas")}
          nSelectedLabel={(n) => t("label_n_seleccionadas", { n })}
        />
      </div>

      <select
        value={value.categoryId}
        onChange={(e) => set("categoryId", e.target.value ? Number(e.target.value) : "")}
        className="col-span-2 rounded-md border border-gray-300 bg-white px-2 py-1.5"
      >
        <option value="">{t("label_categoria")}: {t("opt_todas")}</option>
        {categories?.map((cat) => (
          <option key={cat.id} value={cat.id}>
            {translateCategory(cat.display_name)}
          </option>
        ))}
      </select>

      <div>
        <label className="block text-xs text-gray-500">{t("label_fecha_desde")}</label>
        <input
          type="date"
          value={value.dateFrom}
          onChange={(e) => set("dateFrom", e.target.value)}
          className="mt-0.5 w-full rounded-md border border-gray-300 px-2 py-1.5"
        />
      </div>
      <div>
        <label className="block text-xs text-gray-500">{t("label_fecha_hasta")}</label>
        <input
          type="date"
          value={value.dateTo}
          onChange={(e) => set("dateTo", e.target.value)}
          className="mt-0.5 w-full rounded-md border border-gray-300 px-2 py-1.5"
        />
      </div>

      <label className="col-span-2 flex items-center gap-2 text-xs text-gray-600">
        <input
          type="checkbox"
          checked={value.onlyReview}
          onChange={(e) => set("onlyReview", e.target.checked)}
        />
        {t("checkbox_solo_revision")}
      </label>
      <label className="col-span-2 flex items-center gap-2 text-xs text-gray-600">
        <input
          type="checkbox"
          checked={value.onlyShared}
          onChange={(e) => set("onlyShared", e.target.checked)}
        />
        {t("checkbox_solo_compartido")}
      </label>
    </div>
  );
}
