"use client";

import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { type ReactElement, type ReactNode, useCallback, useMemo, useState } from "react";
import { toast } from "sonner";
import { MovementDialog } from "@/components/products/movement-dialog";
import { ProductDialog } from "@/components/products/product-dialog";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/lib/api/errors";
import {
  MIN_SEARCH_LENGTH,
  type Product,
  type ProductFilters,
  productsQuery,
  reloadProducts,
} from "@/lib/products";
import { START_PATH } from "@/lib/return-path";
import { useDebounced } from "@/lib/use-debounced";
import { canDeleteProducts, canEditStock, useMe } from "@/lib/use-session";
import { ListSkeleton } from "./list-skeleton";
import { ProductList } from "./product-list";
import { Toolbar } from "./toolbar";

const NO_FILTERS: ProductFilters = { search: "", category: null, lowStock: false };
type OpenDialog = { kind: "add" } | { kind: "move" | "edit"; product: Product };

function Message({ children }: { children: ReactNode }): ReactElement {
  return (
    <div className="grid flex-1 place-content-center justify-items-center gap-3 p-6 text-center">
      {children}
    </div>
  );
}

export function InventoryView(): ReactElement {
  const client = useQueryClient();
  const { data: me } = useMe();
  const [filters, setFilters] = useState(NO_FILTERS);
  const [dialog, setDialog] = useState<OpenDialog | null>(null);
  const search = useDebounced(filters.search, 250);
  const query = useInfiniteQuery(productsQuery({ ...filters, search }));
  const { data, error, fetchNextPage } = query;
  const products = useMemo(() => data?.pages.flatMap((page) => page.items) ?? [], [data]);

  const change = useCallback(
    (changes: Partial<ProductFilters>) => setFilters((current) => ({ ...current, ...changes })),
    [],
  );
  const reload = useCallback(() => void reloadProducts(client), [client]);
  const loadMore = useCallback(() => void fetchNextPage(), [fetchNextPage]);
  const openFor = useCallback(
    (kind: "move" | "edit") => (id: string) => {
      const product = products.find((item) => item.id === id);
      if (product) setDialog({ kind, product });
    },
    [products],
  );
  const onMove = useMemo(() => openFor("move"), [openFor]);
  const onEdit = useMemo(() => openFor("edit"), [openFor]);
  const close = useCallback(() => setDialog(null), []);

  function created(product: Product): void {
    reload();
    // Yeni ürün listenin sonundadır; SKU ile aranınca hemen görünür.
    setFilters({ ...NO_FILTERS, search: product.sku });
    toast.success(`${product.name} eklendi`, {
      action: { label: "Stok gir", onClick: () => setDialog({ kind: "move", product }) },
    });
  }

  const editable = canEditStock(me);
  const filtered =
    filters.category !== null || filters.lowStock || search.trim().length >= MIN_SEARCH_LENGTH;
  let content: ReactElement;
  if (products.length > 0) {
    content = (
      <ProductList
        // Filtre değişince liste baştan başlar
        key={JSON.stringify([search, filters.category, filters.lowStock])}
        products={products}
        hasMore={query.hasNextPage}
        isLoadingMore={query.isFetching}
        loadMoreError={query.isFetchNextPageError ? errorMessage(error) : null}
        onLoadMore={loadMore}
        onMove={editable ? onMove : null}
        onEdit={editable ? onEdit : null}
      />
    );
  } else if (error) {
    content = (
      <Message>
        <p role="alert">{errorMessage(error)}</p>
        <Button onClick={reload}>Yeniden dene</Button>
      </Message>
    );
  } else if (query.isPending) {
    content = <ListSkeleton />;
  } else if (filtered) {
    content = (
      <Message>
        <p role="status">Bu filtrelere uyan ürün yok.</p>
        <Button variant="outline" onClick={() => setFilters(NO_FILTERS)}>
          Filtreleri temizle
        </Button>
      </Message>
    );
  } else {
    content = (
      <Message>
        <p role="status">Henüz ürün yok.</p>
        {editable && (
          <div className="flex flex-wrap justify-center gap-2">
            <Button onClick={() => setDialog({ kind: "add" })}>İlk ürünü ekle</Button>
            <Button asChild variant="outline">
              <Link href={START_PATH}>Başlangıç rehberi</Link>
            </Button>
          </div>
        )}
      </Message>
    );
  }

  return (
    <>
      <Toolbar
        filters={filters}
        onChange={change}
        onReload={reload}
        isReloading={query.isFetching && !query.isFetchingNextPage}
        onAdd={editable ? () => setDialog({ kind: "add" }) : null}
      />
      {content}
      {dialog?.kind === "move" && (
        <MovementDialog
          // Pencere açıkken stok değişirse güncel değer gösterilir
          product={products.find((item) => item.id === dialog.product.id) ?? dialog.product}
          onClose={close}
        />
      )}
      {(dialog?.kind === "add" || dialog?.kind === "edit") && (
        <ProductDialog
          product={dialog.kind === "edit" ? dialog.product : null}
          canDelete={canDeleteProducts(me)}
          onClose={close}
          onCreated={created}
        />
      )}
    </>
  );
}
