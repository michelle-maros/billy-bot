"use client";

import { createContext, useContext, useMemo, type ReactNode } from "react";
import { useAllAccounts } from "@/lib/api/hooks/accounts";
import { useCategories } from "@/lib/api/hooks/categories";

// Translations for the owner's own data: account names (stored in the owner's
// wording, English name in accounts.name_en) and categories the shared
// translations.py doesn't know (categories.name_es). They live in the database,
// set with scripts/seed_rules.py, so the repo carries nothing owner-specific.
// Mounted inside the protected layout only: outside it (the login page) there's
// no session to fetch with, and the maps are simply empty.
type DisplayNames = {
  accountEn: Record<string, string>;
  categoryEs: Record<string, string>;
};

const DisplayNamesContext = createContext<DisplayNames>({ accountEn: {}, categoryEs: {} });

export function DisplayNamesProvider({ children }: { children: ReactNode }) {
  const { data: accounts } = useAllAccounts();
  const { data: categories } = useCategories();

  const value = useMemo<DisplayNames>(() => {
    const accountEn: Record<string, string> = {};
    for (const a of accounts ?? []) if (a.name_en) accountEn[a.name] = a.name_en;
    const categoryEs: Record<string, string> = {};
    for (const c of categories ?? []) if (c.name_es) categoryEs[c.name] = c.name_es;
    return { accountEn, categoryEs };
  }, [accounts, categories]);

  return <DisplayNamesContext.Provider value={value}>{children}</DisplayNamesContext.Provider>;
}

export function useDisplayNames() {
  return useContext(DisplayNamesContext);
}
