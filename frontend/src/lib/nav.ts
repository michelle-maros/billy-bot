// The app's sections, in one place: the bottom bar, the "More" sheet and the
// page title in the top bar all read this, so a section is named once.
export type NavItem = { href: string; labelKey: string; icon: string };

// Always visible in the bottom bar.
export const PRIMARY_NAV: NavItem[] = [
  { href: "/resumen", labelKey: "nav_resumen", icon: "🏠" },
  { href: "/transacciones", labelKey: "nav_movimientos", icon: "💸" },
  { href: "/presupuestos", labelKey: "nav_presupuestos", icon: "🎯" },
  { href: "/gastos-hogar", labelKey: "nav_hogar", icon: "🏡" },
];

// Behind "More": used less often than the four above.
export const SECONDARY_NAV: NavItem[] = [
  { href: "/cuentas", labelKey: "nav_cuentas", icon: "🏦" },
  { href: "/deudas", labelKey: "nav_deudas", icon: "🏛️" },
  { href: "/inversiones", labelKey: "nav_inversiones", icon: "📈" },
  { href: "/reportes", labelKey: "nav_reportes", icon: "📊" },
];

// Page titles: the longer name where the bar label is shortened.
const TITLE_KEYS: Record<string, string> = { "/gastos-hogar": "nav_gastos_hogar" };

export function titleKeyFor(pathname: string | null): string | null {
  if (!pathname) return null;
  const item = [...PRIMARY_NAV, ...SECONDARY_NAV].find((i) => pathname.startsWith(i.href));
  return item ? (TITLE_KEYS[item.href] ?? item.labelKey) : null;
}
