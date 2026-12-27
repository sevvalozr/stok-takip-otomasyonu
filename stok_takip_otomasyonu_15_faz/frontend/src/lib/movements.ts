"use client";

import { type UseMutationResult, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, type Schemas, unwrap } from "./api/client";
import { ApiError, errorMessage } from "./api/errors";
import { fetchProduct, type Product, patchProduct } from "./products";
import { formatQuantity, fromThousandths, toThousandths } from "./quantity";

export type MovementBody = Schemas["MovementRequest"] | Schemas["CountRequest"];
type Result = Schemas["MovementResult"];

const UNCERTAIN =
  "Bağlantı kesildi; hareket kaydedilmiş olabilir. Yeniden girmeden önce stok miktarını kontrol edin.";

/** Hareketten sonra beklenen stok. Kesin değeri sunucu verir. */
export function expectedStock(current: string, body: MovementBody): string {
  if (body.movement_type === "SAYIM_FARKI") return String(body.counted_quantity);
  const change = toThousandths(String(body.quantity));
  const next = toThousandths(current) + (body.movement_type === "ÇIKIŞ" ? -change : change);
  return fromThousandths(Math.max(0, next));
}

/** Yeni stok ekranda hemen görünür; sunucu reddederse geri alınır. */
export function useMovement(
  product: Product,
  /** Ürün ekrandaki listede görünmeyebilir: sonuç ayrıca bildirilir */
  announce: boolean,
): UseMutationResult<Result, Error, MovementBody> {
  const client = useQueryClient();
  const { id } = product;
  const mutationKey = ["movement", id];
  return useMutation({
    mutationKey,
    // Aynı ürünün hareketleri sırayla gönderilir
    scope: { id: `movement-${id}` },
    mutationFn: (body: MovementBody) =>
      unwrap(
        api.POST("/products/{product_id}/movements", {
          params: { path: { product_id: id } },
          body,
        }),
      ),
    onMutate: (body) => {
      patchProduct(client, id, { current_stock: expectedStock(product.current_stock, body) });
      return { previous: product.current_stock };
    },
    onSuccess: ({ current_stock }) => {
      if (!announce) return;
      toast.success(`${product.name}: yeni stok ${formatQuantity(current_stock)} ${product.unit}`);
    },
    onError: (error) => {
      const uncertain = error instanceof ApiError && error.status === 0;
      toast.error(`${product.name}: ${uncertain ? UNCERTAIN : errorMessage(error)}`);
    },
    onSettled: async (result, error, _body, context) => {
      // Sırada başka hareket varsa son sözü o söyler.
      if (client.isMutating({ mutationKey }) > 1) return;
      if (result) {
        patchProduct(client, id, { current_stock: result.current_stock });
        return;
      }
      if (context) patchProduct(client, id, { current_stock: context.previous });
      if (error instanceof ApiError && error.status === 401) return;
      const actual = await fetchProduct(id).catch(() => null);
      if (actual) patchProduct(client, id, actual);
    },
  });
}
