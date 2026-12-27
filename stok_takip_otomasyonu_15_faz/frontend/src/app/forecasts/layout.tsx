import type { ReactElement, ReactNode } from "react";
import { AppShell } from "@/components/layout/app-shell";
import { ForecastSkeleton } from "./forecast-skeleton";

export default function ForecastsLayout({
  children,
}: Readonly<{ children: ReactNode }>): ReactElement {
  return <AppShell fallback={<ForecastSkeleton />}>{children}</AppShell>;
}
