"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type ReactElement, type SubmitEvent, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { api, unwrap } from "@/lib/api/client";
import { ApiError, errorMessage } from "@/lib/api/errors";
import { CURRENCY_CODES, settingsQuery } from "@/lib/orders";
import {
  changedFields,
  type DraftErrors,
  type ProductBody,
  type ProductField,
  parseDraft,
  toDraft,
} from "@/lib/product-form";
import { categoriesQuery, type Product, patchProduct } from "@/lib/products";
import { DeleteProduct } from "./delete-product";

interface FieldSpec {
  name: ProductField;
  label: string;
  hint?: string;
  maxLength?: number;
  inputMode?: "decimal" | "numeric";
  wide?: boolean;
}

const FIELDS: readonly FieldSpec[] = [
  { name: "name", label: "Ürün adı", maxLength: 255, wide: true },
  { name: "sku", label: "SKU (stok kodu)", maxLength: 64 },
  { name: "barcode", label: "Barkod", maxLength: 64 },
  { name: "category", label: "Kategori", maxLength: 120 },
  { name: "unit", label: "Birim", maxLength: 20, hint: "adet, kg, litre…" },
  {
    name: "min_stock_threshold",
    label: "Kritik eşik",
    inputMode: "decimal",
    hint: "Stok bunun altına inince uyarılır",
  },
  { name: "safety_stock", label: "Emniyet stoğu", inputMode: "decimal", hint: "0: hesaplanır" },
  {
    name: "lead_time_days",
    label: "Teslim süresi (gün)",
    inputMode: "numeric",
    hint: "Boşsa firma varsayılanı",
  },
  { name: "unit_cost", label: "Birim maliyet", inputMode: "decimal", hint: "Sipariş hesabı için" },
];

interface ProductDialogProps {
  /** Boşsa yeni ürün eklenir */
  product: Product | null;
  canDelete: boolean;
  onClose: () => void;
  onCreated: (product: Product) => void;
}

export function ProductDialog(props: ProductDialogProps): ReactElement {
  const { product, canDelete, onClose, onCreated } = props;
  const client = useQueryClient();
  const [initial] = useState(() => toDraft(product));
  const [draft, setDraft] = useState(initial);
  const [errors, setErrors] = useState<DraftErrors>({});

  const save = useMutation({
    mutationFn: async (body: ProductBody): Promise<Product> => {
      if (!product) return await unwrap(api.POST("/products", { body }));
      return await unwrap(
        api.PATCH("/products/{product_id}", {
          params: { path: { product_id: product.id } },
          body: changedFields(body, draft, initial),
        }),
      );
    },
    onSuccess: (saved) => {
      onClose();
      if (product) {
        patchProduct(client, saved.id, saved);
        void client.invalidateQueries({ queryKey: categoriesQuery.queryKey });
        toast.success(`${saved.name} kaydedildi`);
      } else {
        onCreated(saved);
      }
    },
    onError: (error) => {
      const fields = error instanceof ApiError ? error.fields : [];
      setErrors(Object.fromEntries(fields.map((field) => [field, "Bu alan geçersiz"])));
    },
  });

  const { data: settings } = useQuery(settingsQuery);
  const costLabel = `Birim maliyet${settings ? ` (${CURRENCY_CODES[settings.currency]})` : ""}`;

  function submit(event: SubmitEvent<HTMLFormElement>): void {
    event.preventDefault();
    const result = parseDraft(draft);
    setErrors("errors" in result ? result.errors : {});
    if ("body" in result) save.mutate(result.body);
  }

  return (
    <Dialog open onOpenChange={(open) => !open && !save.isPending && onClose()}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{product ? "Ürünü düzenle" : "Yeni ürün"}</DialogTitle>
          <DialogDescription>
            {product
              ? "Stok, stok hareketiyle değişir. Yalnızca stoğu sıfır olan ürün silinebilir."
              : "Ürünü ekledikten sonra stok girişi yapabilirsiniz."}
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="grid gap-4" noValidate>
          <div className="grid gap-4 sm:grid-cols-2">
            {FIELDS.map(({ name, wide, ...field }) => (
              <div key={name} className={wide ? "sm:col-span-2" : undefined}>
                <Field
                  {...field}
                  label={name === "unit_cost" ? costLabel : field.label}
                  name={name}
                  autoComplete="off"
                  value={draft[name]}
                  onChange={(event) => setDraft({ ...draft, [name]: event.target.value })}
                  error={errors[name]}
                />
              </div>
            ))}
          </div>
          {save.error && (
            <p role="alert" className="rounded-lg bg-destructive/10 px-3 py-2 text-destructive">
              {errorMessage(save.error)}
            </p>
          )}
          <DialogFooter>
            {product && canDelete && <DeleteProduct product={product} onDeleted={onClose} />}
            <Button type="button" variant="outline" size="lg" onClick={onClose}>
              Vazgeç
            </Button>
            <Button type="submit" size="lg" disabled={save.isPending}>
              {save.isPending ? "Kaydediliyor…" : "Kaydet"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
