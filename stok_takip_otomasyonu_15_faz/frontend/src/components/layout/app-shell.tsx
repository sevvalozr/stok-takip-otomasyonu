"use client";

import { Menu } from "lucide-react";
import { useRouter } from "next/navigation";
import { type ReactElement, type ReactNode, useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { errorMessage } from "@/lib/api/errors";
import { refreshSession } from "@/lib/api/session";
import { loginPath } from "@/lib/return-path";
import { useSessionStatus } from "@/lib/use-session";
import { Account } from "./account";
import { NavLinks } from "./nav-links";

interface AppShellProps {
  children: ReactNode;
  /** Oturum doğrulanırken içeriğin yerinde gösterilir. */
  fallback: ReactNode;
}

/** Menü ve oturum denetimi. Veriyi asıl koruyan sunucudur; burası yalnızca yönlendirir. */
export function AppShell({ children, fallback }: AppShellProps): ReactElement {
  const router = useRouter();
  const status = useSessionStatus();
  const [error, setError] = useState<string | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  const connect = useCallback(() => {
    setError(null);
    refreshSession().catch((reason: unknown) => setError(errorMessage(reason)));
  }, []);

  useEffect(() => {
    if (status === "unknown") connect();
    if (status === "signed-out") {
      router.replace(loginPath(window.location.pathname + window.location.search));
    }
  }, [status, router, connect]);

  const signedIn = status === "signed-in";
  return (
    <div className="flex h-dvh flex-col md:flex-row">
      <aside className="hidden w-56 shrink-0 flex-col gap-4 border-r bg-sidebar p-3 md:flex">
        <p className="px-3 pt-2 font-semibold text-primary">Stok Takip</p>
        <NavLinks />
        <div className="mt-auto">{signedIn && <Account />}</div>
      </aside>
      <header className="flex h-14 shrink-0 items-center gap-2 border-b bg-sidebar px-2 md:hidden">
        <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
          <SheetTrigger asChild>
            <Button variant="ghost" size="icon-lg" aria-label="Menüyü aç">
              <Menu aria-hidden />
            </Button>
          </SheetTrigger>
          <SheetContent side="left" className="w-72">
            <SheetHeader>
              <SheetTitle>Stok Takip</SheetTitle>
              <SheetDescription className="sr-only">Sayfalar ve hesap</SheetDescription>
            </SheetHeader>
            <div className="flex flex-1 flex-col px-3 pb-3">
              <NavLinks onNavigate={() => setMenuOpen(false)} />
              <div className="mt-auto">{signedIn && <Account />}</div>
            </div>
          </SheetContent>
        </Sheet>
        <p className="font-semibold text-primary">Stok Takip</p>
      </header>
      <main className="flex min-h-0 min-w-0 flex-1 flex-col">
        {error && (
          <div role="alert" className="grid flex-1 place-content-center justify-items-center gap-3">
            <p>{error}</p>
            <Button onClick={connect}>Yeniden dene</Button>
          </div>
        )}
        {!error && (signedIn ? children : fallback)}
      </main>
    </div>
  );
}
