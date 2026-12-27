"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { toast } from "sonner";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { api, unwrap } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import { type Product, removeProduct } from "@/lib/products";

interface DeleteProductProps {
  product: Product;
  onDeleted: () => void;
}

export function DeleteProduct({ product, onDeleted }: DeleteProductProps): ReactElement {
  const client = useQueryClient();
  const remove = useMutation({
    mutationFn: () =>
      unwrap(
        api.DELETE("/products/{product_id}", { params: { path: { product_id: product.id } } }),
      ),
    onSuccess: () => {
      removeProduct(client, product.id);
      toast.success(`${product.name} silindi`);
      onDeleted();
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  const hasStock = Number(product.current_stock) !== 0;

  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button
          type="button"
          variant="destructive"
          size="lg"
          className="sm:mr-auto"
          disabled={hasStock || remove.isPending}
          title={hasStock ? "Yalnızca stoğu sıfır olan ürün silinebilir" : undefined}
        >
          Sil
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{product.name} silinsin mi?</AlertDialogTitle>
          <AlertDialogDescription>
            Ürün listeden kalkar ve geri getirilemez. Geçmiş hareket kayıtları saklanır.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Vazgeç</AlertDialogCancel>
          <AlertDialogAction variant="destructive" onClick={() => remove.mutate()}>
            Ürünü sil
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
