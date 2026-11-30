"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

// Port of translations.py's get_lang()/set_lang() — Streamlit persists to a
// gitignored data/.lang file; the browser equivalent is localStorage.
export type Lang = "es" | "en";
const DEFAULT_LANG: Lang = "es";
const STORAGE_KEY = "lang";

const LangContext = createContext<{ lang: Lang; setLang: (lang: Lang) => void }>({
  lang: DEFAULT_LANG,
  setLang: () => {},
});

export function LangProvider({ children }: { children: ReactNode }) {
  // Starts at DEFAULT_LANG on both server and client render (matching SSR
  // output, no hydration mismatch), then syncs from localStorage after
  // mount. This is the one case where reading in an effect is correct
  // despite react-hooks/set-state-in-effect's general advice: localStorage
  // is a browser-only API with no server-side value, so a lazy useState
  // initializer that reads it would read real data on the client's first
  // render but DEFAULT_LANG on the server's — a genuine hydration mismatch
  // for any returning user who previously chose English.
  const [lang, setLangState] = useState<Lang>(DEFAULT_LANG);

  useEffect(() => {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- see comment above useState
    if (stored === "es" || stored === "en") setLangState(stored);
  }, []);

  function setLang(next: Lang) {
    setLangState(next);
    window.localStorage.setItem(STORAGE_KEY, next);
  }

  return <LangContext.Provider value={{ lang, setLang }}>{children}</LangContext.Provider>;
}

export function useLang() {
  return useContext(LangContext);
}
