"use client";

import { type ReactElement, type SubmitEvent, useState } from "react";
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
import { expectedStock, type MovementBody, useMovement } from "@/lib/movements";
import type { Product } from "@/lib/products";
import { formatQuantity, parseNumber } from "@/lib/quantity";

type Kind = MovementBody["movement_type"];
const KINDS: readonly { value: Kind; label: string; quantity: string }[] = [
  { value: "GİRİŞ", label: "Giriş", quantity: "Giren miktar" },
  { value: "ÇIKIŞ", label: "Çıkış", quantity: "Çıkan miktar" },
  { value: "İADE", label: "İade", quantity: "İade alınan miktar" },
  { value: "SAYIM_FARKI", label: "Sayım", quantity: "Rafta sayılan miktar" },
];

function toBody(kind: Kind, value: string, note: string): MovementBody {
  const shared = { note: note.trim() || null };
  return kind === "SAYIM_FARKI"
    ? { ...shared, movement_type: kind, counted_quantity: value }
    : { ...shared, movement_type: kind, quantity: value };
}

interface MovementDialogProps {
  product: Product;
  onClose: () => void;
  announce?: boolean;
}

export function MovementDialog({
  product,
  onClose,
  announce = false,
}: MovementDialogProps): ReactElement {
  const movement = useMovement(product, announce);
  const [kind, setKind] = useState<Kind>("GİRİŞ");
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [submitted, setSubmitted] = useState(false);

  const parsed = parseNumber(amount, 3);
  const zero = "value" in parsed && Number(parsed.value) === 0 && kind !== "SAYIM_FARKI";
  const error = zero ? "Sıfırdan büyük olmalı" : "error" in parsed ? parsed.error : undefined;
  const body = "value" in parsed && !error ? toBody(kind, parsed.value, note) : null;

  function submit(event: SubmitEvent<HTMLFormElement>): void {
    event.preventDefault();
    setSubmitted(true);
    if (!body) return;
    // Sonuç beklenmez: hata olursa stok geri döner ve nedeni bildirilir.
    movement.mutate(body);
    onClose();
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle className="pr-8 leading-snug">{product.name}</DialogTitle>
          <DialogDescription>
            Mevcut stok: {formatQuantity(product.current_stock)} {product.unit}
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="grid gap-4" noValidate>
          <fieldset className="grid grid-cols-4 gap-1 rounded-lg bg-muted p-1">
            <legend className="sr-only">Hareket türü</legend>
            {KINDS.map(({ value, label }) => (
              <label
                key={value}
                className="grid min-h-9 cursor-pointer place-items-center rounded-md text-sm has-checked:bg-background has-checked:font-medium has-checked:shadow-sm has-focus-visible:ring-3 has-focus-visible:ring-ring/50 max-md:min-h-11"
              >
                <input
                  type="radio"
                  name="kind"
                  className="sr-only"
                  checked={kind === value}
                  onChange={() => setKind(value)}
                />
                {label}
              </label>
            ))}
          </fieldset>
          <Field
            label={`${KINDS.find((item) => item.value === kind)?.quantity} (${product.unit})`}
            inputMode="decimal"
            autoComplete="off"
            autoFocus
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            error={submitted || amount ? error : undefined}
            hint={
              body
                ? `Yeni stok: ${formatQuantity(expectedStock(product.current_stock, body))} ${product.unit}`
                : undefined
            }
          />
          <Field
            label="Not (isteğe bağlı)"
            maxLength={500}
            autoComplete="off"
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
          <DialogFooter>
            <Button type="button" variant="outline" size="lg" onClick={onClose}>
              Vazgeç
            </Button>
            <Button type="submit" size="lg">
              Kaydet
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
