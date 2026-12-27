"use client";

import { useVirtualizer } from "@tanstack/react-virtual";
import { type ReactElement, useEffect, useRef } from "react";
import { Button } from "@/components/ui/button";
import type { Product } from "@/lib/products";
import { useMediaQuery } from "@/lib/use-media-query";
import { COLUMNS, ProductRow } from "./product-row";

const ROW_HEIGHT = 56;
const CARD_HEIGHT = 112;
// Listenin sonuna bu kadar satır kala sonraki sayfa istenir
// (kısa ilk sayfada yarısı: sayfa açılırken ikinci istek beklenmez)
const PREFETCH_ROWS = 150;
const HEADERS = ["Ürün", "SKU", "Kategori", "Stok", "Kritik eşik", "İşlemler"];

interface ProductListProps {
  products: readonly Product[];
  hasMore: boolean;
  isLoadingMore: boolean;
  /** Sonraki sayfa yüklenemediyse hata mesajı */
  loadMoreError: string | null;
  onLoadMore: () => void;
  onMove: ((id: string) => void) | null;
  onEdit: ((id: string) => void) | null;
}

export function ProductList(props: ProductListProps): ReactElement {
  "use no memo";
  const { products, hasMore, isLoadingMore, loadMoreError, onLoadMore, onMove, onEdit } = props;
  const scroller = useRef<HTMLDivElement>(null);
  const height = useMediaQuery("(min-width: 768px)") ? ROW_HEIGHT : CARD_HEIGHT;
  const virtualizer = useVirtualizer({
    count: products.length,
    getScrollElement: () => scroller.current,
    estimateSize: () => height,
    overscan: 8,
  });

  // biome-ignore lint/correctness/useExhaustiveDependencies: satır yüksekliği değişince ölçüler sıfırlanır
  useEffect(() => virtualizer.measure(), [height, virtualizer]);

  const rows = virtualizer.getVirtualItems();
  const lastVisible = rows.at(-1)?.index ?? 0;
  const nearEnd = lastVisible >= products.length - Math.min(PREFETCH_ROWS, products.length / 2);
  useEffect(() => {
    if (nearEnd && hasMore && !isLoadingMore && !loadMoreError) onLoadMore();
  }, [nearEnd, hasMore, isLoadingMore, loadMoreError, onLoadMore]);

  return (
    <div
      ref={scroller}
      data-testid="product-scroller"
      className="min-h-0 flex-1 overflow-y-auto overscroll-contain"
    >
      <div role="table" aria-label="Ürünler" aria-rowcount={hasMore ? -1 : products.length + 1}>
        <div role="rowgroup" className="sticky top-0 z-10 hidden border-b bg-background md:block">
          <div
            role="row"
            aria-rowindex={1}
            className={`h-10 px-6 text-muted-foreground text-xs ${COLUMNS}`}
          >
            {HEADERS.map((header, index) => (
              <div key={header} role="columnheader" className={index > 2 ? "text-right" : ""}>
                {header}
              </div>
            ))}
          </div>
        </div>
        <div role="rowgroup" className="relative" style={{ height: virtualizer.getTotalSize() }}>
          {rows.map((row) => {
            const product = products[row.index];
            return (
              product && (
                <ProductRow
                  key={product.id}
                  product={product}
                  index={row.index}
                  top={row.start}
                  height={height}
                  onMove={onMove}
                  onEdit={onEdit}
                />
              )
            );
          })}
        </div>
      </div>
      {loadMoreError ? (
        <div role="alert" className="flex items-center justify-center gap-3 p-4 text-sm">
          {loadMoreError}
          <Button variant="outline" onClick={onLoadMore}>
            Yeniden dene
          </Button>
        </div>
      ) : (
        hasMore && <p className="p-4 text-center text-muted-foreground text-sm">Yükleniyor…</p>
      )}
    </div>
  );
}
