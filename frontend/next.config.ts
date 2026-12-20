import type { NextConfig } from "next";

// Proxies /api/* to the live Railway API instead of adding CORS to it.
// Every call the browser makes goes to this same origin, so the FastAPI
// backend (api/main.py, deployed unchanged on Railway) never needs a
// CORSMiddleware. Works identically in `next dev` and on Vercel.
//
// Never create a real route under src/app/api/* — Next resolves filesystem
// routes before array-style rewrites, so a real route there would silently
// shadow the proxy instead of erroring.
//
// API_PROXY_TARGET is required, with no built-in default: a default pointing
// at one person's deployment would silently send a fresh clone's requests
// (and logins) to someone else's API.
const API_PROXY_TARGET = process.env.API_PROXY_TARGET;
if (!API_PROXY_TARGET) {
  throw new Error(
    "API_PROXY_TARGET is not set. Put your API's URL in frontend/.env.local " +
      "(local) and in the Vercel project's environment variables (deploy).",
  );
}

const nextConfig: NextConfig = {
  // Next 16.5 rewrites frontend/AGENTS.md on every dev/build run. Keep the
  // tracked file as written by hand, so a plain `npm run dev` leaves git clean.
  agentRules: false,
  experimental: { agentUpgrade: false },
  // Pins the workspace root to this directory — without it, Turbopack
  // searches upward for lockfiles and can pick a wrong root if one happens
  // to exist outside the repo (e.g. in the user's home directory).
  turbopack: {
    root: __dirname,
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${API_PROXY_TARGET}/:path*`,
      },
    ];
  },
};

export default nextConfig;
