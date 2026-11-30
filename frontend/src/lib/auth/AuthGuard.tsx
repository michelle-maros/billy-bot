"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "./AuthContext";

// Client-side only (no @supabase/ssr, no middleware) — a deliberate
// simplicity call for this first slice. Means a logged-out user briefly sees
// a loading state before the redirect fires, rather than never seeing
// protected UI at all. Revisit only if that flash becomes an actual
// complaint; not worth the added complexity (cookie-based session storage,
// middleware) up front.
export function AuthGuard({ children }: { children: ReactNode }) {
  const { session, loading, configured } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && configured && !session) {
      router.replace("/login");
    }
  }, [loading, configured, session, router]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-gray-500">
        Cargando…
      </div>
    );
  }

  if (!configured) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6 text-center text-sm text-gray-500">
        Supabase Auth todavía no está configurado — ver frontend/README.md.
      </div>
    );
  }

  if (!session) return null; // redirecting

  return <>{children}</>;
}
