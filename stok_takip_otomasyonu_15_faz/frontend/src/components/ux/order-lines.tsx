import type { ReactElement } from "react";
import { Input } from "@/components/ui/input";
import { formatShortDay } from "@/lib/dates";
import type { Recommendation } from "@/lib/forecasts";
import { type OrderDraft, parseOrderQuantity } from "@/lib/orders";

interface OrderLinesProps {
  items: readonly Recommendation[];
  drafts: Readonly<Record<string, OrderDraft>>;
  onChange: (id: string, changes: Partial<OrderDraft>) => void;
}

export function OrderLines({ items, drafts, onChange }: OrderLinesProps): ReactElement {
  return (
    <ul aria-label="Sipariş ürünleri" className="rounded-lg border">
      {items.map(({ product_id: id, name, sku, unit, order_date }) => {
        const draft = drafts[id];
        if (!draft) return null;
        const parsed = parseOrderQuantity(draft.quantity);
        const error = draft.selected && "error" in parsed ? parsed.error : null;
        return (
          <li key={id} className="flex items-center gap-3 border-b px-3 py-1.5 last:border-0">
            <label className="flex min-h-11 min-w-0 flex-1 cursor-pointer items-center gap-3">
              <input
                type="checkbox"
                className="size-4 shrink-0 accent-primary"
                checked={draft.selected}
                onChange={(event) => onChange(id, { selected: event.target.checked })}
              />
              <span className="min-w-0">
                <span className="block truncate">{name}</span>
                <span className="block truncate text-muted-foreground text-xs">
                  {formatShortDay(order_date)} · {sku}
                </span>
              </span>
            </label>
            <span className="w-28 shrink-0">
              <span className="flex items-center gap-2">
                <Input
                  aria-label={`${name}: miktar (${unit})`}
                  aria-invalid={error !== null}
                  inputMode="decimal"
                  autoComplete="off"
                  className="text-right"
                  value={draft.quantity}
                  disabled={!draft.selected}
                  onChange={(event) => onChange(id, { quantity: event.target.value })}
                />
                <span className="w-8 shrink-0 truncate text-muted-foreground text-xs">{unit}</span>
              </span>
              {error && <span className="block text-destructive text-xs">{error}</span>}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
