// Demo mode: the app runs with no login and no backend, on invented data
// (src/lib/demo/demoApi.ts). For looking at the UI and checking changes
// without real numbers. It is development-only on purpose: even if the env
// var leaked into a Vercel build, NODE_ENV === "production" keeps it off.
// Start it with `npm run dev:demo`.
export const isDemo =
  process.env.NEXT_PUBLIC_DEMO === "1" && process.env.NODE_ENV !== "production";
