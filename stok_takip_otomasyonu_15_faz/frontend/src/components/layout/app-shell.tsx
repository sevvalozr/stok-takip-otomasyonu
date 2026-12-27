"use client";

import { Menu, Search } from "lucide-react";
import dynamic from "next/dynamic";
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
import { NotificationButton } from "@/components/ux/notification-button";
import { errorMessage } from "@/lib/api/errors";
import { refreshSession } from "@/lib/api/session";
import { loginPath } from "@/lib/return-path";
import { useSessionStatus } from "@/lib/use-session";
import { Account } from "./account";
import { NavLinks } from "./nav-links";

// İlk açılışı yavaşlatmamak için açılınca indirilirler
const CommandPalette = dynamic(() =>
  import("@/components/ux/command-palette").then((module) => module.CommandPalette),
);
const NotificationDrawer = dynamic(() =>
  import("@/components/ux/notification-drawer").then((module) => module.NotificationDrawer),
);

interface AppShellProps {
  children: ReactNode;
  /** Oturum doğrulanırken içeriğin yerinde gösterilir. */
  fallback: ReactNode;
}

type Panel = "menu" | "palette" | "notifications";

/** Menü ve oturum denetimi. Veriyi asıl koruyan sunucudur; burası yalnızca yönlendirir. */
export function AppShell({ children, fallback }: AppShellProps): ReactElement {
  const router = useRouter();
  const status = useSessionStatus();
  const [error, setError] = useState<string | null>(null);
  const [panel, setPanel] = useState<Panel | null>(null);
  const close = useCallback(() => setPanel(null), []);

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
  useEffect(() => {
    if (!signedIn) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey) return;
      if (event.key.toLowerCase() !== "k") return;
      // Tarayıcı bu kısayolla adres çubuğuna gider
      event.preventDefault();
      // Yarım kalan bir formun üstüne açılmaz
      if (document.querySelector('[role="dialog"], [role="alertdialog"]')) return;
      setPanel("palette");
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [signedIn]);

  const bell = signedIn && <NotificationButton onClick={() => setPanel("notifications")} />;
  return (
    <div className="flex h-dvh flex-col md:flex-row">
      <aside className="hidden w-56 shrink-0 flex-col gap-4 border-r bg-sidebar p-3 md:flex">
        <div className="flex min-h-9 items-center justify-between pl-3">
          <p className="font-semibold text-primary">Stok Takip</p>
          {bell}
        </div>
        <Button
          variant="outline"
          size="lg"
          disabled={!signedIn}
          aria-keyshortcuts="Control+K Meta+K"
          className="justify-start gap-3 px-3 font-normal text-muted-foreground"
          onClick={() => setPanel("palette")}
        >
          <Search aria-hidden />
          Ara
          <kbd className="ml-auto font-sans text-xs">Ctrl K</kbd>
        </Button>
        <NavLinks />
        <div className="mt-auto">{signedIn && <Account />}</div>
      </aside>
      <header className="flex h-14 shrink-0 items-center gap-2 border-b bg-sidebar px-2 md:hidden">
        <Sheet open={panel === "menu"} onOpenChange={(open) => setPanel(open ? "menu" : null)}>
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
              <NavLinks onNavigate={close} />
              <div className="mt-auto">{signedIn && <Account />}</div>
            </div>
          </SheetContent>
        </Sheet>
        <p className="mr-auto font-semibold text-primary">Stok Takip</p>
        <Button
          variant="ghost"
          size="icon-lg"
          aria-label="Ara"
          disabled={!signedIn}
          onClick={() => setPanel("palette")}
        >
          <Search aria-hidden />
        </Button>
        {bell}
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
      {signedIn && panel === "palette" && <CommandPalette onClose={close} />}
      {signedIn && panel === "notifications" && <NotificationDrawer onClose={close} />}
    </div>
  );
}
