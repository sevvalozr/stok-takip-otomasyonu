import type { Schemas } from "./api/client";
import type { Product } from "./products";
import { parseNumber, toInput } from "./quantity";

export type ProductBody = Schemas["ProductCreateRequest"];
export type ProductField = keyof ProductBody;
export type ProductDraft = Record<ProductField, string>;
export type DraftErrors = Partial<Record<ProductField, string>>;

const EMPTY: ProductDraft = {
  sku: "",
  barcode: "",
  name: "",
  category: "",
  unit: "adet",
  min_stock_threshold: "0",
  safety_stock: "0",
  lead_time_days: "",
  unit_cost: "",
};
const REQUIRED = ["sku", "name", "unit"] as const;
const MAX_LEAD_TIME = 365;

export function toDraft(product: Product | null): ProductDraft {
  if (!product) return EMPTY;
  return {
    sku: product.sku,
    barcode: product.barcode ?? "",
    name: product.name,
    category: product.category ?? "",
    unit: product.unit,
    min_stock_threshold: toInput(product.min_stock_threshold),
    safety_stock: toInput(product.safety_stock),
    lead_time_days: product.lead_time_days === null ? "" : String(product.lead_time_days),
    unit_cost: toInput(product.unit_cost),
  };
}

/** Formu denetler ve API gövdesine çevirir. */
export function parseDraft(draft: ProductDraft): { body: ProductBody } | { errors: DraftErrors } {
  const errors: DraftErrors = {};
  for (const field of REQUIRED) {
    if (!draft[field].trim()) errors[field] = "Bu alan zorunlu";
  }

  function number(field: ProductField, places: number): string | null {
    if (!draft[field].trim()) return null;
    const result = parseNumber(draft[field], places);
    if ("value" in result) return result.value;
    errors[field] = result.error;
    return null;
  }

  const leadTime = number("lead_time_days", 0);
  if (Number(leadTime) > MAX_LEAD_TIME) errors.lead_time_days = `En fazla ${MAX_LEAD_TIME} gün`;
  const cost = number("unit_cost", 2);
  if (cost !== null && Number(cost) === 0) errors.unit_cost = "Sıfırdan büyük olmalı";
  const body: ProductBody = {
    sku: draft.sku.trim(),
    barcode: draft.barcode.trim() || null,
    name: draft.name.trim(),
    category: draft.category.trim() || null,
    unit: draft.unit.trim(),
    min_stock_threshold: number("min_stock_threshold", 3) ?? "0",
    safety_stock: number("safety_stock", 3) ?? "0",
    lead_time_days: leadTime === null ? null : Number(leadTime),
    unit_cost: cost,
  };
  return Object.keys(errors).length > 0 ? { errors } : { body };
}

/** Yalnızca kullanıcının değiştirdiği alanlar gönderilir; başkasının değişikliği ezilmez. */
export function changedFields(
  body: ProductBody,
  draft: ProductDraft,
  initial: ProductDraft,
): Partial<ProductBody> {
  return Object.fromEntries(
    Object.entries(body).filter(([key]) => {
      const field = key as ProductField;
      return draft[field].trim() !== initial[field].trim();
    }),
  );
}
