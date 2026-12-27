"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { type ReactElement, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { errorMessage } from "@/lib/api/errors";
import { formatShortDay } from "@/lib/dates";
import { type Recommendation, recommendationsQuery } from "@/lib/forecasts";
import { MIN_SEARCH_LENGTH, productsQuery } from "@/lib/products";
import { formatQuantity } from "@/lib/quantity";
import { useDebounced } from "@/lib/use-debounced";
import { canEditStock, useMe } from "@/lib/use-session";
import { ForecastSkeleton } from "./forecast-skeleton";
import { RunForecast } from "./run-forecast";

const OrderDialog = dynamic(() =>
  import("@/components/ux/order-dialog").then((module) => module.OrderDialog),
);

const ROW =
  "flex min-h-14 items-center justify-between gap-4 border-b px-4 py-2 hover:bg-muted focus-visible:bg-muted md:px-6";

function ProductName({ name, sku }: { name: string; sku: string }): ReactElement {
  return (
    <span className="min-w-0">
      <span className="block truncate font-medium">{name}</span>
      <span className="block truncate text-muted-foreground text-xs">{sku}</span>
    </span>
  );
}

function UrgentRow({ item }: { item: Recommendation }): ReactElement {
  return (
    <li>
      <Link href={`/forecasts/${item.product_id}`} className={ROW}>
        <ProductName name={item.name} sku={item.sku} />
        <span className="shrink-0 text-right text-sm">
          <span className="block font-medium">
            {formatShortDay(item.order_date)}: {formatQuantity(item.quantity)} {item.unit}
          </span>
          <span className="block text-muted-foreground text-xs">
            Stok {formatQuantity(item.current_stock)}
            {item.stockout_date && `, ${formatShortDay(item.stockout_date)} biter`}
          </span>
        </span>
      </Link>
    </li>
  );
}

function UrgentList(): ReactElement {
  const query = useInfiniteQuery(recommendationsQuery);
  const items = query.data?.pages.flatMap((page) => page.items);
  if (!items) {
    return query.error ? (
      <p role="alert" className="p-6">
        {errorMessage(query.error)}
      </p>
    ) : (
      <ForecastSkeleton />
    );
  }
  if (items.length === 0) {
    return (
      <p className="p-6 text-muted-foreground">
        90 gün içinde sipariş gerektiren ürün yok veya henüz tahmin yapılmadı.
      </p>
    );
  }
  return (
    <section aria-labelledby="urgent">
      <h2 id="urgent" className="px-4 pt-4 pb-2 text-muted-foreground text-sm md:px-6">
        Önerilen siparişler, en acil olan önce
      </h2>
      <ul data-testid="urgent-list">
        {items.map((item) => (
          <UrgentRow key={item.product_id} item={item} />
        ))}
      </ul>
      {query.hasNextPage && (
        <div className="p-4 text-center">
          <Button
            variant="outline"
            disabled={query.isFetchingNextPage}
            onClick={() => void query.fetchNextPage()}
          >
            Daha fazla göster
          </Button>
        </div>
      )}
    </section>
  );
}

function SearchResults({ search }: { search: string }): ReactElement {
  const query = useInfiniteQuery(productsQuery({ search, category: null, lowStock: false }));
  const items = query.data?.pages[0]?.items;
  if (!items) {
    return <p className="p-6">{query.error ? errorMessage(query.error) : "Aranıyor…"}</p>;
  }
  if (items.length === 0) return <p className="p-6">Bu aramaya uyan ürün yok.</p>;
  return (
    <ul aria-label="Arama sonuçları">
      {items.map((item) => (
        <li key={item.id}>
          <Link href={`/forecasts/${item.id}`} className={ROW}>
            <ProductName name={item.name} sku={item.sku} />
            <span className="shrink-0 text-sm">
              {formatQuantity(item.current_stock)} {item.unit}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function ForecastsView(): ReactElement {
  const { data: me } = useMe();
  const [text, setText] = useState("");
  const [ordering, setOrdering] = useState(false);
  const search = useDebounced(text.trim(), 250);
  return (
    <>
      <div className="grid gap-3 border-b px-4 py-3 md:px-6 md:py-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="font-semibold text-xl tracking-tight">Tahminler</h1>
          {canEditStock(me) && (
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="outline" size="lg" onClick={() => setOrdering(true)}>
                Sipariş formu
              </Button>
              <RunForecast />
            </div>
          )}
        </div>
        <div className="relative md:w-80">
          <Search
            aria-hidden
            className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            type="search"
            aria-label="Ürün ara"
            placeholder="Ad, SKU veya barkod"
            className="h-9 pl-9"
            maxLength={100}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
        </div>
      </div>
      <div className="relative min-h-0 flex-1 overflow-y-auto">
        {search.length >= MIN_SEARCH_LENGTH ? <SearchResults search={search} /> : <UrgentList />}
      </div>
      {ordering && <OrderDialog onClose={() => setOrdering(false)} />}
    </>
  );
}
