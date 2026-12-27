"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { type ReactElement, useState } from "react";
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
import { api } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import { today } from "@/lib/dates";
import { download } from "@/lib/download";
import type { Recommendation } from "@/lib/forecasts";
import {
  initialDrafts,
  type OrderDraft,
  orderCandidatesQuery,
  parseOrderQuantity,
  type ReorderSettings,
  settingsQuery,
  URGENT_DAYS,
} from "@/lib/orders";
import { useMe } from "@/lib/use-session";
import { CurrencySelect } from "./currency-select";
import { OrderLines } from "./order-lines";

interface OrderFormProps {
  items: readonly Recommendation[];
  settings: ReorderSettings;
}

function OrderForm({ items, settings }: OrderFormProps): ReactElement {
  const { data: me } = useMe();
  const [drafts, setDrafts] = useState(() => initialDrafts(items, today()));
  const [supplier, setSupplier] = useState("");
  const [note, setNote] = useState("");

  const lines = items.flatMap(({ product_id }) => {
    const draft = drafts[product_id];
    if (!draft?.selected) return [];
    const parsed = parseOrderQuantity(draft.quantity);
    return [{ product_id, quantity: "value" in parsed ? parsed.value : null }];
  });
  const valid = lines.flatMap(({ product_id, quantity }) =>
    quantity === null ? [] : [{ product_id, quantity }],
  );
  const save = useMutation({
    mutationFn: (format: "pdf" | "xlsx") =>
      download(
        api.POST("/purchase-orders/export", {
          body: { format, lines: valid, supplier, note },
          parseAs: "blob",
        }),
        `siparis.${format}`,
      ),
    onSuccess: () => toast.success("Sipariş formu indirildi"),
    onError: (error) => toast.error(errorMessage(error)),
  });
  const change = (id: string, changes: Partial<OrderDraft>) =>
    setDrafts((current) => {
      const draft = current[id];
      return draft ? { ...current, [id]: { ...draft, ...changes } } : current;
    });

  const disabled = valid.length === 0 || valid.length !== lines.length || save.isPending;
  return (
    <>
      <div className="relative grid min-h-0 gap-4 overflow-y-auto p-1">
        <OrderLines items={items} drafts={drafts} onChange={change} />
        <div className="grid gap-4 sm:grid-cols-2">
          <Field
            label="Tedarikçi (isteğe bağlı)"
            maxLength={200}
            autoComplete="off"
            value={supplier}
            onChange={(event) => setSupplier(event.target.value)}
          />
          {me?.role === "Admin" && <CurrencySelect settings={settings} />}
          <div className="sm:col-span-2">
            <Field
              label="Not (isteğe bağlı)"
              maxLength={1000}
              autoComplete="off"
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
          </div>
        </div>
      </div>
      <DialogFooter className="sm:items-center">
        <p role="status" className="mr-auto text-muted-foreground text-sm">
          {lines.length} ürün seçili
        </p>
        <Button size="lg" variant="outline" disabled={disabled} onClick={() => save.mutate("xlsx")}>
          Excel indir
        </Button>
        <Button size="lg" disabled={disabled} onClick={() => save.mutate("pdf")}>
          PDF indir
        </Button>
      </DialogFooter>
    </>
  );
}

export function OrderDialog({ onClose }: { onClose: () => void }): ReactElement {
  const items = useQuery(orderCandidatesQuery);
  const settings = useQuery(settingsQuery);
  const error = items.error ?? settings.error;
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] grid-rows-[auto_minmax(0,1fr)_auto] sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Satın alma formu</DialogTitle>
          <DialogDescription>
            {URGENT_DAYS} gün içinde sipariş edilmesi gerekenler seçilidir. Form kaydedilmez;
            ürünler stok girişi yapılana kadar öneri listesinde kalır.
          </DialogDescription>
        </DialogHeader>
        {items.data && settings.data ? (
          items.data.length > 0 ? (
            <OrderForm items={items.data} settings={settings.data} />
          ) : (
            <p>Sipariş gerektiren ürün yok.</p>
          )
        ) : (
          <p role={error ? "alert" : "status"}>{error ? errorMessage(error) : "Yükleniyor…"}</p>
        )}
      </DialogContent>
    </Dialog>
  );
}
