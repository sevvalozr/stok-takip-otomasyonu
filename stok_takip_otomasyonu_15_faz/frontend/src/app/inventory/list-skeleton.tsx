import type { ReactElement } from "react";
import { Skeleton } from "@/components/ui/skeleton";

const ROWS = ["a", "b", "c", "d", "e", "f", "g", "h", "i", "j"];

export function ListSkeleton(): ReactElement {
  return (
    <div role="status" aria-label="Ürünler yükleniyor" className="flex-1 overflow-hidden">
      {ROWS.map((row) => (
        <div
          key={row}
          className="flex h-28 items-center gap-6 border-b px-4 md:h-14 md:px-6"
          aria-hidden
        >
          <div className="grid flex-1 gap-2">
            <Skeleton className="h-4 w-3/5" />
            <Skeleton className="h-3 w-2/5" />
          </div>
          <Skeleton className="h-6 w-20" />
        </div>
      ))}
    </div>
  );
}
