import type { ReactElement } from "react";
import { Skeleton } from "@/components/ui/skeleton";

export function ForecastSkeleton(): ReactElement {
  return (
    <div role="status" aria-label="Yükleniyor" className="grid gap-4 p-4 md:p-6">
      <Skeleton className="h-8 w-48" />
      <Skeleton className="h-64 w-full" />
      <Skeleton className="h-40 w-full" />
    </div>
  );
}
