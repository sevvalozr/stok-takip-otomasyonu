"use client";

import { infiniteQueryOptions, queryOptions } from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "./api/client";
import { formatQuantity } from "./quantity";

export type Notification = Schemas["NotificationResponse"];

const POLL_INTERVAL = 30_000;
const MAX_COUNT = 99;
export const notificationsKey = ["notifications"] as const;

/** Sekme arka plandayken sorulmaz, öne gelince hemen sorulur. */
export const unreadQuery = queryOptions({
  queryKey: [...notificationsKey, "unread"],
  queryFn: ({ signal }) =>
    unwrap(api.GET("/notifications", { signal, params: { query: { unread: true, limit: 100 } } })),
  refetchInterval: POLL_INTERVAL,
  refetchOnWindowFocus: "always",
});

export const notificationsQuery = infiniteQueryOptions({
  queryKey: [...notificationsKey, "all"],
  initialPageParam: null as string | null,
  queryFn: ({ pageParam, signal }) =>
    unwrap(
      api.GET("/notifications", {
        signal,
        params: { query: { cursor: pageParam ?? undefined, limit: 30 } },
      }),
    ),
  getNextPageParam: (page) => page.next_cursor,
  staleTime: 0,
});

export function countLabel(count: number): string {
  return count > MAX_COUNT ? `${MAX_COUNT}+` : String(count);
}

function text(data: Notification["data"], key: string): string {
  const value = data[key];
  return typeof value === "string" ? value : "";
}

export interface NotificationView {
  title: string;
  detail: string;
  href: string;
}

export function toView({ type, data, is_urgent, product_id }: Notification): NotificationView {
  switch (type) {
    case "low_stock":
      return {
        title: `${text(data, "name")}: ${is_urgent ? "stok çok azaldı" : "stok kritik eşiğin altında"}`,
        detail: `Stok ${formatQuantity(text(data, "current_stock"))}, kritik eşik ${formatQuantity(text(data, "min_stock_threshold"))}`,
        href: product_id ? `/forecasts/${product_id}` : "/inventory",
      };
    case "forecast_completed":
      return {
        title: "Tahmin tamamlandı",
        detail: "Sipariş önerileri güncellendi",
        href: "/forecasts",
      };
    case "forecast_failed":
      return {
        title: "Tahmin tamamlanamadı",
        detail: text(data, "error"),
        href: "/forecasts",
      };
  }
}
