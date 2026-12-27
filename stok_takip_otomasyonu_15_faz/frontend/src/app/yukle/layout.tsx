import type { ReactElement, ReactNode } from "react";
import { AppShell } from "@/components/layout/app-shell";
import { PageFallback } from "@/components/onboarding/editor-page";

export default function UploadLayout({
  children,
}: Readonly<{ children: ReactNode }>): ReactElement {
  return <AppShell fallback={<PageFallback />}>{children}</AppShell>;
}
