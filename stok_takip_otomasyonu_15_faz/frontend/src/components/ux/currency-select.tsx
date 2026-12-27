"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type ReactElement, useId, useState } from "react";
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
} from "@/components/ui/alert-dialog";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { api, unwrap } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import { CURRENCIES, type Currency, type ReorderSettings, settingsQuery } from "@/lib/orders";

const CODES = Object.keys(CURRENCIES) as Currency[];

/** Firmanın tüm maliyetlerinin birimi; değişiklik ayrıca onaylatılır. */
export function CurrencySelect({ settings }: { settings: ReorderSettings }): ReactElement {
  const id = useId();
  const client = useQueryClient();
  const [next, setNext] = useState<Currency | null>(null);
  const save = useMutation({
    mutationFn: (currency: Currency) =>
      unwrap(api.PUT("/recommendations/settings", { body: { ...settings, currency } })),
    onSuccess: (saved) => {
      client.setQueryData(settingsQuery.queryKey, saved);
      toast.success(`Para birimi: ${CURRENCIES[saved.currency]}`);
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  return (
    <div className="grid content-start gap-2">
      <Label htmlFor={id}>Para birimi</Label>
      <Select
        value={settings.currency}
        disabled={save.isPending}
        onValueChange={(value) => setNext(CODES.find((code) => code === value) ?? null)}
      >
        <SelectTrigger id={id} className="w-full">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {CODES.map((code) => (
            <SelectItem key={code} value={code}>
              {CURRENCIES[code]}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      <AlertDialog open={next !== null} onOpenChange={(open) => !open && setNext(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Para birimi değişsin mi?</AlertDialogTitle>
            <AlertDialogDescription>
              Firmadaki tüm ürünlerin maliyeti artık {next && CURRENCIES[next]} sayılır. Tutarlar
              çevrilmez: kayıtlı 100, yine 100 olarak kalır.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Vazgeç</AlertDialogCancel>
            <AlertDialogAction onClick={() => next && save.mutate(next)}>
              Değiştir
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
