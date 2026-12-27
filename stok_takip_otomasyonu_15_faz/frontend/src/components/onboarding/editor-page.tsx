"use client";

import type { ReactElement, ReactNode } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { errorMessage } from "@/lib/api/errors";
import { canEditStock, useMe } from "@/lib/use-session";

export function PageFallback(): ReactElement {
  return (
    <div role="status" aria-label="Yükleniyor" className="grid gap-4 p-4 md:p-6">
      <Skeleton className="h-7 w-48" />
      <Skeleton className="h-40 max-w-2xl" />
    </div>
  );
}

interface EditorPageProps {
  title: string;
  action?: ReactNode;
  children: ReactNode;
}

/** Yalnızca stok yetkisi olanların sayfası. Veriyi asıl koruyan sunucudur. */
export function EditorPage({ title, action, children }: EditorPageProps): ReactElement {
  const { data: me, error } = useMe();
  if (!me) {
    return error ? (
      <p role="alert" className="p-6">
        {errorMessage(error)}
      </p>
    ) : (
      <PageFallback />
    );
  }
  return (
    <div className="relative min-h-0 flex-1 overflow-y-auto p-4 md:p-6">
      <div className="grid max-w-2xl gap-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="font-semibold text-xl tracking-tight">{title}</h1>
          {canEditStock(me) && action}
        </div>
        {canEditStock(me) ? children : <p role="alert">Bu sayfa için yetkiniz yok.</p>}
      </div>
    </div>
  );
}
