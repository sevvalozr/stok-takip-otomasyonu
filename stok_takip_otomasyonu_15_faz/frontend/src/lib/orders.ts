"use client";

import { queryOptions } from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "./api/client";
import { addDays } from "./dates";
import { type Recommendation, recommendationsQuery } from "./forecasts";
import { type ParsedNumber, parseNumber, toInput } from "./quantity";

export type ReorderSettings = Schemas["ReorderSettingsBody-Output"];
export type Currency = Schemas["Currency"];

export const CURRENCIES: Record<Currency, string> = {
  TRY: "Türk lirası (TL)",
  USD: "ABD doları (USD)",
  EUR: "Euro (EUR)",
};
export const CURRENCY_CODES: Record<Currency, string> = { TRY: "TL", USD: "USD", EUR: "EUR" };
export const MAX_ORDER_LINES = 200;
const PAGE = 100;
/** Bu kadar gün içinde verilmesi gereken siparişler seçili gelir. */
export const URGENT_DAYS = 7;

export const settingsQuery = queryOptions({
  queryKey: ["reorder-settings"],
  queryFn: ({ signal }) => unwrap(api.GET("/recommendations/settings", { signal })),
});

/** En acil ürünler; forma sığacak kadarı. */
export const orderCandidatesQuery = queryOptions({
  queryKey: [...recommendationsQuery.queryKey, "order"],
  queryFn: async ({ signal }): Promise<Recommendation[]> => {
    const items: Recommendation[] = [];
    let cursor: string | undefined;
    do {
      const page = await unwrap(
        api.GET("/recommendations", { signal, params: { query: { cursor, limit: PAGE } } }),
      );
      items.push(...page.items);
      cursor = page.next_cursor ?? undefined;
    } while (cursor && items.length < MAX_ORDER_LINES);
    return items;
  },
  staleTime: 0,
  gcTime: 0,
});

export interface OrderDraft {
  selected: boolean;
  quantity: string;
}

export function initialDrafts(items: readonly Recommendation[], today: string) {
  const limit = addDays(today, URGENT_DAYS);
  return Object.fromEntries(
    items.map((item): [string, OrderDraft] => [
      item.product_id,
      { selected: item.order_date <= limit, quantity: toInput(item.quantity) },
    ]),
  );
}

export function parseOrderQuantity(text: string): ParsedNumber {
  const parsed = parseNumber(text, 3);
  return "value" in parsed && Number(parsed.value) === 0
    ? { error: "Sıfırdan büyük olmalı" }
    : parsed;
}
