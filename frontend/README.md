# Personal Budget Manager — mobile frontend

Next.js (App Router) + TypeScript + Tailwind + TanStack Query. Talks to the
existing FastAPI backend (`../api/main.py`) — no CORS needed, since
`next.config.ts` proxies `/api/*` to your deployed API (`API_PROXY_TARGET`) so every request is
same-origin from the browser's perspective. It deliberately doesn't run its own copy of
the API.

## Setup

```bash
npm install
cp .env.local.example .env.local   # then fill it in — see below
npm run dev
```

### Required: Supabase Auth setup (manual, one-time)

The backend's `require_user` dependency verifies a real Supabase Auth JWT —
this only works once Supabase Auth is actually configured, which is **not
done yet**. This is deliberately a manual step: per project convention,
Claude never handles login credentials. Do this once, in Supabase's own UI:

1. Supabase dashboard → **Authentication → Providers** → confirm **Email**
   (password) is enabled (on by default for new projects).
2. Supabase dashboard → **Project Settings → API** → copy the **Project URL**
   → set it as `SUPABASE_URL` on the Railway `web` service's environment
   variables and in the repo root's `.env` (see `../.env.example`).
   `api/security.py` verifies tokens against this project's public JWKS
   endpoint (`<url>/auth/v1/.well-known/jwks.json`) — no secret to copy for
   this path, and it survives Supabase rotating its signing key. Only
   needed as a fallback: `SUPABASE_JWT_SECRET` (Project Settings → API →
   JWT Settings → "JWT Secret"), for a project still on the legacy HS256
   shared-secret mode.
3. Same page → copy the **Project URL** and **anon public key** → paste
   into `.env.local` here (`NEXT_PUBLIC_SUPABASE_URL` /
   `NEXT_PUBLIC_SUPABASE_ANON_KEY`) and into the same two variables on the
   Vercel project once deployed.
4. Supabase dashboard → **Authentication → Users** → create your own user
   (email + password). The app has no sign-up page on purpose: keep
   "Allow new users to sign up" off in Supabase, and set `ALLOWED_USER_EMAILS`
   on the API (Railway) to your email so no other account is accepted.

Until this is done, every API call gets a clean `401` — that's the backend
correctly rejecting requests with no valid token, not a bug. `GET /api/health`
works with no login at all, and is the fastest way to confirm the proxy
itself is wired correctly before touching auth.

## Deploy (Vercel)

- Project **Root Directory** must be set to `frontend` (this is a monorepo —
  without this, Vercel may also notice `requirements.txt` at the repo root
  and misdetect a second deploy target).
- Env vars: `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`,
  `API_PROXY_TARGET` (the Railway API's URL). **Never** `SUPABASE_JWT_SECRET`
  or `BOT_API_KEY` — those are backend-only secrets and must never reach a
  browser bundle.

## i18n

`src/lib/i18n/generated/*.json` is committed, generated output — never edit
those files by hand. They're produced by `../scripts/export_translations_json.py`,
which reads `../translations.py` (the single source of truth for both the
Streamlit app and this frontend). Re-run that script and commit the result
whenever `translations.py` changes.

## Demo mode (no login, no backend)

`npm run dev:demo` runs the app on invented data (`src/lib/demo/demoApi.ts`)
with the login skipped, so the UI can be reviewed and checked without real
numbers or an account. Reads return demo data, writes are accepted but not
stored. It only works in development: `src/lib/demo/isDemo.ts` ignores
`NEXT_PUBLIC_DEMO` when `NODE_ENV` is `production`. A page with no demo data
yet gets an empty list and a console warning. Add its endpoint to the
`routes` map in `demoApi.ts`.
