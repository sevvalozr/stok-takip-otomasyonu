import type { ReactElement, ReactNode } from "react";
import { AppShell } from "@/components/layout/app-shell";
import Loading from "./loading";

export default function InventoryLayout({
  children,
}: Readonly<{ children: ReactNode }>): ReactElement {
  return <AppShell fallback={<Loading />}>{children}</AppShell>;
}
