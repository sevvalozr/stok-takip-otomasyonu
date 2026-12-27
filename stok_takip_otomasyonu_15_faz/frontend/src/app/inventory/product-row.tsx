"use client";

import { Pencil } from "lucide-react";
import { memo, type ReactElement } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { isLowStock, type Product } from "@/lib/products";
import { formatQuantity } from "@/lib/quantity";

export const COLUMNS =
  "md:grid md:grid-cols-[minmax(0,3fr)_minmax(0,1.4fr)_minmax(0,1.4fr)_9rem_7rem_11rem] md:items-center md:gap-4";

interface ProductRowProps {
  product: Product;
  index: number;
  top: number;
  height: number;
  onMove: ((id: string) => void) | null;
  onEdit: ((id: string) => void) | null;
}

/** Dar ekranda kart, geniş ekranda tablo satırı */
export const ProductRow = memo(function ProductRow(props: ProductRowProps): ReactElement {
  const { product, index, top, height, onMove, onEdit } = props;
  const low = isLowStock(product);
  return (
    <div
      role="row"
      // Başlık satırı 1. satırdır
      aria-rowindex={index + 2}
      data-testid="product-row"
      className={`absolute inset-x-0 top-0 grid grid-cols-[1fr_auto] content-center gap-x-3 gap-y-1 border-b px-4 md:content-normal md:px-6 ${COLUMNS}`}
      style={{ height, transform: `translateY(${top}px)` }}
    >
      <div role="cell" className="min-w-0">
        <p className="truncate font-medium" title={product.name}>
          {product.name}
        </p>
        <p className="truncate text-muted-foreground text-xs md:hidden">
          {product.sku}
          {product.category && ` · ${product.category}`}
        </p>
      </div>
      <div role="cell" className="hidden truncate font-mono text-sm md:block" title={product.sku}>
        {product.sku}
      </div>
      <div role="cell" className="hidden truncate text-sm md:block">
        {product.category ?? "—"}
      </div>
      <div role="cell" className="flex items-center justify-end gap-2 tabular-nums">
        {low && <Badge variant="destructive">Kritik</Badge>}
        <span className="font-semibold">{formatQuantity(product.current_stock)}</span>
        <span className="text-muted-foreground text-xs">{product.unit}</span>
      </div>
      <div
        role="cell"
        className="hidden text-right text-muted-foreground text-sm tabular-nums md:block"
      >
        {formatQuantity(product.min_stock_threshold)}
      </div>
      <div role="cell" className="col-span-2 flex justify-end gap-2 md:col-span-1">
        {onMove && (
          <Button
            variant="outline"
            aria-label={`${product.name}: stok hareketi`}
            onClick={() => onMove(product.id)}
          >
            Stok hareketi
          </Button>
        )}
        {onEdit && (
          <Button
            variant="ghost"
            size="icon"
            aria-label={`${product.name}: düzenle`}
            onClick={() => onEdit(product.id)}
          >
            <Pencil aria-hidden />
          </Button>
        )}
      </div>
    </div>
  );
});
