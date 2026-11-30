"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { Session } from "@supabase/supabase-js";
import { supabase, isSupabaseConfigured } from "@/lib/supabase/client";
import { isDemo } from "@/lib/demo/isDemo";

// A made-up session so AuthGuard lets demo mode through. Never sent anywhere:
// apiFetch short-circuits to demo data before it would read a token.
const DEMO_SESSION = { access_token: "demo", user: { id: "demo", email: "demo@example.com" } } as unknown as Session;

type AuthState = {
  session: Session | null;
  loading: boolean;
  configured: boolean;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<AuthState>({
  session: null,
  loading: true,
  configured: false,
  signOut: async () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(isDemo ? DEMO_SESSION : null);
  // Safe as a lazy initializer (unlike LangContext's localStorage read):
  // NEXT_PUBLIC_* env vars are inlined at build time into both the server
  // and client bundles, so `supabase` is non-null identically in both
  // places — no hydration mismatch risk. Starts false (nothing to await)
  // when Supabase isn't configured, true otherwise until getSession()
  // resolves.
  const [loading, setLoading] = useState(() => !isDemo && supabase !== null);

  useEffect(() => {
    if (isDemo || !supabase) return;
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setLoading(false);
    });
    const { data: listener } = supabase.auth.onAuthStateChange((_event, newSession) => {
      setSession(newSession);
    });
    return () => listener.subscription.unsubscribe();
  }, []);

  async function signOut() {
    if (!supabase) return;
    await supabase.auth.signOut();
    setSession(null);
  }

  return (
    <AuthContext.Provider value={{ session, loading, configured: isDemo || isSupabaseConfigured, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
