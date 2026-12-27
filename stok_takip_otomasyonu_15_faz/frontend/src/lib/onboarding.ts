"use client";

import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "./api/client";

export interface Progress {
  hasProducts: boolean;
  hasSales: boolean;
  /** Tahmini olan bir ürün */
  forecastProductId: string | null;
}

/** Adımlar ayrıca kaydedilmez: gerçek veri varsa adım bitmiştir. */
export const onboardingQuery = queryOptions({
  queryKey: ["forecasts", "onboarding"],
  queryFn: async ({ signal }): Promise<Progress> => {
    const params = { query: { limit: 1 } };
    const [products, sales, forecasts] = await Promise.all([
      unwrap(api.GET("/products", { signal, params })),
      unwrap(api.GET("/sales", { signal, params })),
      unwrap(api.GET("/forecasts", { signal, params })),
    ]);
    return {
      hasProducts: products.items.length > 0,
      hasSales: sales.items.length > 0,
      forecastProductId: forecasts.items[0]?.product_id ?? null,
    };
  },
  staleTime: 0,
});
