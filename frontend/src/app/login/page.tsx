"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { supabase, isSupabaseConfigured } from "@/lib/supabase/client";
import { useAuth } from "@/lib/auth/AuthContext";

export default function LoginPage() {
  const router = useRouter();
  const { session, loading } = useAuth();
  // No sign-up here on purpose: this is a single-owner app, sign-ups are off in
  // Supabase, and the API also checks ALLOWED_USER_EMAILS.
  const [mode, setMode] = useState<"signin" | "forgot">("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [resetSent, setResetSent] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!loading && session) router.replace("/resumen");
  }, [loading, session, router]);

  if (!isSupabaseConfigured) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="max-w-sm text-center text-sm text-gray-600">
          <p className="font-medium text-gray-900">Supabase Auth todavía no está configurado.</p>
          <p className="mt-2">
            Ver el checklist en <code className="rounded bg-gray-100 px-1">frontend/README.md</code> para
            habilitarlo.
          </p>
        </div>
      </div>
    );
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!supabase) return;
    setSubmitting(true);
    setError(null);

    if (mode === "forgot") {
      const { error: resetError } = await supabase.auth.resetPasswordForEmail(email, {
        redirectTo: `${window.location.origin}/reset-password`,
      });
      setSubmitting(false);
      if (resetError) {
        setError(resetError.message);
        return;
      }
      setResetSent(true);
      return;
    }

    const { error: signInError } = await supabase.auth.signInWithPassword({ email, password });
    setSubmitting(false);
    if (signInError) {
      setError(signInError.message);
      return;
    }
    router.replace("/resumen");
  }

  if (resetSent) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="max-w-sm text-center text-sm text-gray-600">
          <p className="font-medium text-gray-900">Revisa tu correo</p>
          <p className="mt-2">
            Te enviamos un enlace para elegir una nueva contraseña a <strong>{email}</strong>.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <form onSubmit={handleSubmit} className="w-full max-w-sm space-y-4">
        <h1 className="text-xl font-semibold text-gray-900">
          {mode === "signin" ? "Iniciar sesión" : "Recuperar contraseña"}
        </h1>
        <div>
          <label className="block text-sm font-medium text-gray-700" htmlFor="email">
            Correo
          </label>
          <input
            id="email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
        {mode !== "forgot" && (
          <div>
            <label className="block text-sm font-medium text-gray-700" htmlFor="password">
              Contraseña
            </label>
            <input
              id="password"
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
            />
          </div>
        )}
        {error && <p className="text-sm text-red-600">{error}</p>}
        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-md bg-gray-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {submitting
            ? "…"
            : mode === "signin"
              ? "Entrar"
              : "Enviar enlace"}
        </button>
        {mode === "signin" && (
          <button
            type="button"
            onClick={() => {
              setMode("forgot");
              setError(null);
            }}
            className="w-full text-center text-xs text-gray-500 underline"
          >
            ¿Olvidaste tu contraseña?
          </button>
        )}
        {mode === "forgot" && (
          <button
            type="button"
            onClick={() => {
              setMode("signin");
              setError(null);
            }}
            className="w-full text-center text-xs text-gray-500 underline"
          >
            Volver a iniciar sesión
          </button>
        )}
      </form>
    </div>
  );
}
