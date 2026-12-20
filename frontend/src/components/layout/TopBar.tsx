"use client";

import { usePathname } from "next/navigation";
import { useT } from "@/lib/i18n/useT";
import { titleKeyFor } from "@/lib/nav";
import { useAuth } from "@/lib/auth/AuthContext";

export function TopBar() {
  const { lang, setLang, t } = useT();
  const { signOut, session } = useAuth();
  const pathname = usePathname();
  const titleKey = titleKeyFor(pathname);
  const title = titleKey ? t(titleKey) : t("app_titulo");

  return (
    <header className="flex items-center justify-between border-b border-gray-200 bg-white px-4 py-2">
      <h1 className="text-lg font-semibold text-gray-900">{title}</h1>
      <div className="flex items-center gap-3 text-sm">
        <button
          type="button"
          onClick={() => setLang(lang === "es" ? "en" : "es")}
          className="min-w-11 rounded-md border border-gray-300 px-3 text-xs font-medium text-gray-600"
        >
          {lang === "es" ? "EN" : "ES"}
        </button>
        {session && (
          <button type="button" onClick={() => signOut()} className="px-2 text-xs text-gray-500 underline">
            {t("btn_salir")}
          </button>
        )}
      </div>
    </header>
  );
}
