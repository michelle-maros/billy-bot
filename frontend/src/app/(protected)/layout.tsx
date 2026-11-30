import type { ReactNode } from "react";
import { AuthGuard } from "@/lib/auth/AuthGuard";
import { TopBar } from "@/components/layout/TopBar";
import { BottomNav } from "@/components/layout/BottomNav";
import { DisplayNamesProvider } from "@/lib/i18n/DisplayNamesContext";

export default function ProtectedLayout({ children }: { children: ReactNode }) {
  return (
    <AuthGuard>
      <DisplayNamesProvider>
        <div className="flex min-h-screen flex-col">
          <TopBar />
          <main className="flex-1 overflow-y-auto p-4">{children}</main>
          <BottomNav />
        </div>
      </DisplayNamesProvider>
    </AuthGuard>
  );
}
