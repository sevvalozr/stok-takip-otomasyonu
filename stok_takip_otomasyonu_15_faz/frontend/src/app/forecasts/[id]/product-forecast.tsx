"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import type { ReactElement } from "react";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/lib/api/errors";
import { formatDay } from "@/lib/dates";
import { productForecastQuery } from "@/lib/forecasts";
import { formatQuantity } from "@/lib/quantity";
import { ForecastSkeleton } from "../forecast-skeleton";
import { AccuracyBadge } from "./accuracy-badge";

// Grafik kodu yalnızca bu sayfada indirilir
const ForecastBoard = dynamic(async () => (await import("./forecast-board")).ForecastBoard, {
  ssr: false,
  loading: ForecastSkeleton,
});

function BackLink(): ReactElement {
  return (
    <Button asChild variant="ghost" size="icon-lg">
      <Link href="/forecasts" aria-label="Tahminlere dön">
        <ArrowLeft aria-hidden />
      </Link>
    </Button>
  );
}

export function ProductForecast({ id }: { id: string }): ReactElement {
  const query = useQuery(productForecastQuery(id));
  if (query.isPending) return <ForecastSkeleton />;
  if (!query.data) {
    return (
      <div className="grid justify-items-start gap-3 p-4 md:p-6">
        <BackLink />
        <p role="alert">{errorMessage(query.error)}</p>
        <Button onClick={() => void query.refetch()}>Yeniden dene</Button>
      </div>
    );
  }
  const { product, history, forecast, reorder } = query.data;
  return (
    <div className="relative min-h-0 flex-1 overflow-y-auto">
      <header className="flex items-start gap-2 border-b px-2 py-3 md:px-4">
        <BackLink />
        <div className="grid min-w-0 gap-1">
          <h1 className="truncate font-semibold text-xl tracking-tight">{product.name}</h1>
          <p className="text-muted-foreground text-sm">
            {product.sku} · Stok {formatQuantity(product.current_stock)} {product.unit}
          </p>
          {forecast && <AccuracyBadge forecast={forecast} />}
        </div>
      </header>
      {reorder?.forecast_is_stale && (
        <p role="status" className="border-b bg-muted px-4 py-3 text-sm md:px-6">
          Bu tahmin {formatDay(reorder.forecast_start_date)} tarihinden başlıyor. Güncel satışları
          yükleyip tahmini yenileyin; tarihler o zamana kadar yanıltıcı olabilir.
        </p>
      )}
      {!forecast && (
        <p role="status" className="px-4 pt-4 text-muted-foreground md:px-6">
          Bu ürün için henüz tahmin yok.
          {history.length === 0 && " Satış geçmişi de bulunmuyor."}
        </p>
      )}
      {(forecast || history.length > 0) && (
        <ForecastBoard
          history={history}
          forecast={forecast}
          reorder={reorder}
          unit={product.unit}
        />
      )}
    </div>
  );
}
