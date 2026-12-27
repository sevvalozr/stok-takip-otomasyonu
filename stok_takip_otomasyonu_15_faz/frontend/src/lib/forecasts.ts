"use client";

import { infiniteQueryOptions, queryOptions } from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "./api/client";
import { ApiError } from "./api/errors";
import { addDays, daysBetween } from "./dates";
import type { Baseline } from "./scenario";

export type Forecast = Schemas["ProductForecastResponse"];
export type SalesDay = Schemas["SalesDay"];
export type ReorderInputs = Schemas["ReorderInputsResponse"];
export type Recommendation = Schemas["RecommendationResponse"];
export type ForecastTask = Schemas["TaskResponse"];

const FORECASTS_KEY = ["forecasts"] as const;
const POLL_INTERVAL = 2500;
/** Kalan stok, tahmin eski olsa da bugünden itibaren bu kadar gün gösterilir. */
export const STOCK_DAYS = 90;

export const forecastsKey = FORECASTS_KEY;

export const recommendationsQuery = infiniteQueryOptions({
  queryKey: [...FORECASTS_KEY, "recommendations"],
  initialPageParam: null as string | null,
  queryFn: ({ pageParam, signal }) =>
    unwrap(
      api.GET("/recommendations", {
        signal,
        params: { query: { cursor: pageParam ?? undefined, limit: 50 } },
      }),
    ),
  getNextPageParam: (page) => page.next_cursor,
  staleTime: 0,
});

/** Tahmini olmayan ürün hata değildir: null döner. */
async function orNull<T>(request: Promise<T>): Promise<T | null> {
  return await request.catch((error: unknown) => {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  });
}

export function productForecastQuery(id: string) {
  const params = { path: { product_id: id } };
  return queryOptions({
    queryKey: [...FORECASTS_KEY, "product", id],
    // Dördü birlikte yenilenir: grafik, stok ve öneri aynı ana ait olmalı.
    queryFn: async ({ signal }) => {
      const [product, history, forecast, reorder] = await Promise.all([
        unwrap(api.GET("/products/{product_id}", { signal, params })),
        unwrap(api.GET("/products/{product_id}/sales-history", { signal, params })),
        orNull(unwrap(api.GET("/products/{product_id}/forecast", { signal, params }))),
        orNull(unwrap(api.GET("/products/{product_id}/reorder", { signal, params }))),
      ]);
      return { product, history: history.days, forecast, reorder };
    },
    staleTime: 0,
  });
}

export function taskQuery(id: string | null) {
  return queryOptions({
    queryKey: ["task", id],
    enabled: id !== null,
    queryFn: ({ signal }) =>
      unwrap(api.GET("/tasks/{task_id}", { signal, params: { path: { task_id: id ?? "" } } })),
    refetchInterval: ({ state }) => (isActive(state.data) ? POLL_INTERVAL : false),
    staleTime: 0,
  });
}

export function isActive(task: ForecastTask | undefined): boolean {
  return !task || task.status === "queued" || task.status === "running";
}

export interface DemandPoint {
  day: string;
  actual?: number;
  /** Yalnızca olağan dışı satışta */
  usualLimit?: number;
  expected?: number;
  interval?: [number, number];
}

/** Geçmiş ve tahmini tek takvimde birleştirir; aradaki her gün bir noktadır. */
export function buildPoints(
  history: readonly SalesDay[],
  forecast: Forecast | null,
  today: string | null,
): DemandPoint[] {
  const points = new Map<string, DemandPoint>();
  for (const { day, quantity, usual_limit } of history) {
    const point: DemandPoint = { day, actual: Number(quantity) };
    if (usual_limit !== null) point.usualLimit = Number(usual_limit);
    points.set(day, point);
  }
  for (const day of forecast?.daily ?? []) {
    points.set(day.forecast_date, {
      day: day.forecast_date,
      expected: Number(day.expected_demand),
      interval: [Number(day.lower_bound), Number(day.upper_bound)],
    });
  }
  const days = [...points.keys()];
  if (today) days.push(addDays(today, STOCK_DAYS - 1));
  days.sort();
  const [first, last] = [days[0], days.at(-1)];
  if (!first || !last) return [];
  return Array.from({ length: daysBetween(first, last) + 1 }, (_, offset) => {
    const day = addDays(first, offset);
    return points.get(day) ?? { day };
  });
}

export function toBaseline(forecast: Forecast, reorder: ReorderInputs): Baseline {
  return {
    stock: Number(reorder.current_stock),
    daily: forecast.daily.map((day) => Number(day.expected_demand)),
    elapsedDays: Math.max(0, daysBetween(reorder.forecast_start_date, reorder.today)),
    leadTimeDays: reorder.lead_time_days,
    safetyStock: reorder.safety_stock,
    order: reorder.order && {
      inDays: daysBetween(reorder.today, reorder.order.order_date),
      quantity: Number(reorder.order.quantity),
    },
  };
}
