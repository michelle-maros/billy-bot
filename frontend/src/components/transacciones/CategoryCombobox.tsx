"use client";

import { useState } from "react";
import { useCategories } from "@/lib/api/hooks/categories";
import { useT } from "@/lib/i18n/useT";

const NEW_CATEGORY_VALUE = "__new__";

type Props = {
  categoryId: number | null;
  onCategoryIdChange: (id: number | null) => void;
  newCategoryName: string;
  onNewCategoryNameChange: (name: string) => void;
};

// Mirrors app_pages/transacciones.py's inline "+ Nueva categoría" flow: one
// select with a literal "create new" option; picking it reveals a text
// input below (picking a different, real category hides it again — same
// as the Streamlit page, no separate "cancel" control needed). The actual
// POST /categories call happens in the parent form's submit handler.
export function CategoryCombobox({
  categoryId,
  onCategoryIdChange,
  newCategoryName,
  onNewCategoryNameChange,
}: Props) {
  const { t, translateCategory } = useT();
  const { data: categories, isLoading } = useCategories();
  const [creatingNew, setCreatingNew] = useState(false);

  function handleSelectChange(value: string) {
    if (value === NEW_CATEGORY_VALUE) {
      setCreatingNew(true);
      onCategoryIdChange(null);
      return;
    }
    setCreatingNew(false);
    onCategoryIdChange(value ? Number(value) : null);
  }

  return (
    <div>
      <label className="block text-sm font-medium text-gray-700">{t("label_categoria")}</label>
      <select
        value={creatingNew ? NEW_CATEGORY_VALUE : (categoryId ?? "")}
        onChange={(e) => handleSelectChange(e.target.value)}
        disabled={isLoading}
        className="mt-1 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
      >
        <option value="" disabled>
          {isLoading ? "…" : t("label_categoria")}
        </option>
        {categories?.map((cat) => (
          <option key={cat.id} value={cat.id}>
            {translateCategory(cat.display_name)}
          </option>
        ))}
        <option value={NEW_CATEGORY_VALUE}>{t("opt_nueva_categoria")}</option>
      </select>
      {creatingNew && (
        <input
          type="text"
          autoFocus
          value={newCategoryName}
          onChange={(e) => onNewCategoryNameChange(e.target.value)}
          placeholder={t("label_nombre_nueva_categoria")}
          className="mt-2 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
        />
      )}
    </div>
  );
}
