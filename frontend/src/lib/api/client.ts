import { supabase } from "@/lib/supabase/client";
import { isDemo } from "@/lib/demo/isDemo";
import { demoFetch } from "@/lib/demo/demoApi";

export class ApiError extends Error {
  status: number;
  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
  }
}

// Every request goes to /api/... which next.config.ts's rewrites() proxies
// to the live Railway API — same-origin from the browser, no CORS needed.
export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  if (isDemo) return demoFetch<T>(path, init); // no backend, no login: see lib/demo

  const headers = new Headers(init?.headers);
  if (init?.body) headers.set("Content-Type", "application/json");

  if (supabase) {
    const { data } = await supabase.auth.getSession();
    const token = data.session?.access_token;
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`/api${path}`, { ...init, headers });

  if (res.status === 401) {
    // The backend is the single source of truth for token validity — this
    // covers both "never logged in" and "session expired mid-use" the same
    // way, rather than trying to guess expiry client-side.
    if (supabase) await supabase.auth.signOut();
    if (typeof window !== "undefined") window.location.href = "/login";
    throw new ApiError(401, "No autorizado");
  }

  if (!res.ok) {
    // FastAPI's HTTPException returns {"detail": "..."} in Spanish — surfaced
    // as-is. Known gap: this text isn't part of the UI_STRINGS i18n layer, so
    // an English-mode user still sees a Spanish error message on failure.
    // Deferred, not fixed, for this first slice.
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // body wasn't JSON — keep statusText
    }
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}
