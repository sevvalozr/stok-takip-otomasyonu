"use client";

import { type LucideIcon, Package, TrendingUp, Upload } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactElement } from "react";
import { canEditStock, useMe } from "@/lib/use-session";

interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  editorOnly?: boolean;
}

const ITEMS: readonly NavItem[] = [
  { href: "/inventory", label: "Stok", icon: Package },
  { href: "/forecasts", label: "Tahminler", icon: TrendingUp },
  { href: "/yukle", label: "Veri yükle", icon: Upload, editorOnly: true },
];

export function NavLinks({ onNavigate }: { onNavigate?: () => void }): ReactElement {
  const pathname = usePathname();
  const editable = canEditStock(useMe().data);
  return (
    <nav aria-label="Ana menü" className="grid gap-1">
      {ITEMS.filter((item) => editable || !item.editorOnly).map(({ href, label, icon: Icon }) => (
        <Link
          key={href}
          href={href}
          onClick={onNavigate}
          aria-current={pathname.startsWith(href) ? "page" : undefined}
          className="flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm hover:bg-sidebar-accent aria-[current=page]:bg-primary aria-[current=page]:font-medium aria-[current=page]:text-primary-foreground"
        >
          <Icon className="size-4" aria-hidden />
          {label}
        </Link>
      ))}
    </nav>
  );
}
