"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useT } from "@/lib/i18n/useT";
import { PRIMARY_NAV, SECONDARY_NAV } from "@/lib/nav";

// Four sections in the bar plus "More", every one with its name: eight
// icon-only tabs were 40px tall and could only be told apart by guessing.
export function BottomNav() {
  const pathname = usePathname();
  const { t } = useT();
  // The sheet is open for one path only, so it closes by itself on navigation
  // without an effect that sets state.
  const [openPath, setOpenPath] = useState<string | null>(null);
  const moreOpen = openPath !== null && openPath === pathname;
  const setMoreOpen = (open: boolean) => setOpenPath(open ? (pathname ?? "") : null);

  // Close the sheet on Escape.
  useEffect(() => {
    if (!moreOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpenPath(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [moreOpen]);

  const inMore = SECONDARY_NAV.some((i) => pathname?.startsWith(i.href));
  // Same weight in every state (a bold active label widened its tab and pushed
  // the others); the active one is marked by colour and a bar on top.
  const tab = "flex min-h-14 flex-1 flex-col items-center justify-center gap-0.5 border-t-2 px-1 text-xs font-medium";
  const on = "border-gray-900 text-gray-900";
  const off = "border-transparent text-gray-500";

  return (
    <>
      {moreOpen && (
        <div className="fixed inset-0 z-40 flex flex-col justify-end">
          <button
            type="button"
            aria-label={t("btn_cerrar")}
            className="flex-1 cursor-default bg-black/30"
            onClick={() => setMoreOpen(false)}
          />
          <ul className="rounded-t-lg border-t border-gray-200 bg-white pb-16 shadow-lg">
            {SECONDARY_NAV.map((item) => {
              const active = pathname?.startsWith(item.href);
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    className={`flex min-h-14 items-center gap-3 px-6 text-base ${
                      active ? "font-semibold text-gray-900" : "text-gray-700"
                    }`}
                  >
                    <span className="text-xl leading-none">{item.icon}</span>
                    {t(item.labelKey)}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      )}
      <nav
        aria-label={t("label_navegacion")}
        className="sticky bottom-0 z-50 flex border-t border-gray-200 bg-white"
      >
        {PRIMARY_NAV.map((item) => {
          const active = pathname?.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={`${tab} ${active && !moreOpen ? on : off}`}
            >
              <span className="text-xl leading-none">{item.icon}</span>
              <span className="max-w-full truncate">{t(item.labelKey)}</span>
            </Link>
          );
        })}
        <button
          type="button"
          aria-expanded={moreOpen}
          onClick={() => setMoreOpen(!moreOpen)}
          className={`${tab} ${inMore || moreOpen ? on : off}`}
        >
          <span className="text-xl leading-none">⋯</span>
          <span>{t("nav_mas")}</span>
        </button>
      </nav>
    </>
  );
}
