import type { Metadata } from "next";
import type { ReactNode } from "react";

// The tab title per section, via the root layout's title template. Spanish
// only: metadata is resolved on the server, before the ES/EN toggle exists.
export const metadata: Metadata = { title: "Gastos Hogar" };

export default function SectionLayout({ children }: { children: ReactNode }) {
  return children;
}
