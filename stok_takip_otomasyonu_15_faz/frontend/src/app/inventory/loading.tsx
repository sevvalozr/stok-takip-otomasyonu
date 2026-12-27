import type { ReactElement } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { ListSkeleton } from "./list-skeleton";

export default function Loading(): ReactElement {
  return (
    <>
      <div className="grid gap-3 border-b px-4 py-4 md:px-6">
        <Skeleton className="h-8 w-24" />
        <Skeleton className="h-9 w-full max-w-xl" />
      </div>
      <ListSkeleton />
    </>
  );
}
