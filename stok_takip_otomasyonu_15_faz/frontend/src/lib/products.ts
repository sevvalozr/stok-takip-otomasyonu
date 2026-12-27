"use client";

import {
  type InfiniteData,
  infiniteQueryOptions,
  type QueryClient,
  queryOptions,
} from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "./api/client";

export type Product = Schemas["ProductResponse"];
export type ProductPage = Schemas["Page_ProductResponse_"];

export interface ProductFilters {
  search: string;
  category: string | null;
  lowStock: boolean;
}

export const MIN_SEARCH_LENGTH = 2;
// İlk ekran çabuk gelir; kaydırırken istek sayısı az kalır.
const FIRST_PAGE_SIZE = 100;
const NEXT_PAGE_SIZE = 500;
const PRODUCTS_KEY = ["products"] as const;

export function productsQuery({ search, category, lowStock }: ProductFilters) {
  const q = search.trim();
  const query = {
    q: q.length >= MIN_SEARCH_LENGTH ? q : undefined,
    category: category ?? undefined,
    // Sunucu aramayla birlikte kabul etmez
    low_stock: (lowStock && q.length < MIN_SEARCH_LENGTH) || undefined,
  };
  return infiniteQueryOptions({
    queryKey: [...PRODUCTS_KEY, query],
    initialPageParam: null as string | null,
    queryFn: ({ pageParam, signal }) =>
      unwrap(
        api.GET("/products", {
          signal,
          params: {
            query: {
              ...query,
              cursor: pageParam ?? undefined,
              limit: pageParam ? NEXT_PAGE_SIZE : FIRST_PAGE_SIZE,
            },
          },
        }),
      ),
    getNextPageParam: (page) => page.next_cursor,
    // Yenileme yüklenmiş tüm sayfaları yeniden ister; bu yüzden yalnızca kullanıcı başlatır.
    staleTime: Number.POSITIVE_INFINITY,
  });
}

/** Komut paletinin araması; stok miktarı her seferinde yeniden okunur. */
export function quickSearchQuery(search: string) {
  return queryOptions({
    queryKey: ["quick-search", search],
    enabled: search.length >= MIN_SEARCH_LENGTH,
    queryFn: ({ signal }) =>
      unwrap(api.GET("/products", { signal, params: { query: { q: search, limit: 8 } } })),
    staleTime: 0,
    gcTime: 0,
  });
}

export const categoriesQuery = queryOptions({
  queryKey: ["categories"],
  queryFn: ({ signal }) => unwrap(api.GET("/dashboard/categories", { signal })),
});

type Data = InfiniteData<ProductPage, string | null>;

function updatePages(client: QueryClient, update: (items: Product[]) => Product[]): void {
  client.setQueriesData<Data>({ queryKey: PRODUCTS_KEY }, (data) => {
    if (!data) return data;
    let changed = false;
    const pages = data.pages.map((page) => {
      const items = update(page.items);
      changed ||= items !== page.items;
      return items === page.items ? page : { ...page, items };
    });
    return changed ? { ...data, pages } : data;
  });
}

/** Ürünü yüklenmiş tüm listelerde değiştirir; diğer satırlar yeniden çizilmez. */
export function patchProduct(client: QueryClient, id: string, changes: Partial<Product>): void {
  updatePages(client, (items) => {
    const index = items.findIndex((item) => item.id === id);
    const current = items[index];
    return current ? items.with(index, { ...current, ...changes }) : items;
  });
}

export function removeProduct(client: QueryClient, id: string): void {
  updatePages(client, (items) =>
    items.some((item) => item.id === id) ? items.filter((item) => item.id !== id) : items,
  );
}

/** Listeyi baştan yükler. */
export async function reloadProducts(client: QueryClient): Promise<void> {
  await Promise.all([
    client.resetQueries({ queryKey: PRODUCTS_KEY }),
    client.invalidateQueries({ queryKey: categoriesQuery.queryKey }),
  ]);
}

export async function fetchProduct(id: string): Promise<Product> {
  return await unwrap(api.GET("/products/{product_id}", { params: { path: { product_id: id } } }));
}

export function isLowStock(product: Product): boolean {
  return Number(product.current_stock) < Number(product.min_stock_threshold);
}
