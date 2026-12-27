"use client";

import { type LucideIcon, Package, TrendingUp } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactElement } from "react";

interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
}

const ITEMS: readonly NavItem[] = [
  { href: "/inventory", label: "Stok", icon: Package },
  { href: "/forecasts", label: "Tahminler", icon: TrendingUp },
];

export function NavLinks({ onNavigate }: { onNavigate?: () => void }): ReactElement {
  const pathname = usePathname();
  return (
    <nav aria-label="Ana menü" className="grid gap-1">
      {ITEMS.map(({ href, label, icon: Icon }) => (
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
