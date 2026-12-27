import { describe, expect, test } from "vitest";
import { expectedStock } from "@/lib/movements";
import { changedFields, parseDraft, toDraft } from "@/lib/product-form";
import { formatQuantity, parseNumber, toInput } from "@/lib/quantity";
import { returnPath } from "@/lib/return-path";
import { toSlug } from "@/lib/slug";

describe("miktarlar", () => {
  test.each([
    ["12,5", "12.5"],
    ["12.5", "12.5"],
    [" 0 ", "0"],
    ["1234", "1234"],
  ])("%s kabul edilir", (text, value) => expect(parseNumber(text, 3)).toEqual({ value }));

  test.each(["", "-1", "1.234", "1.234,5", "abc", "1e3", "0,0001", "123456789012"])(
    "%s reddedilir",
    (text) => expect(parseNumber(text, 3)).toHaveProperty("error"),
  );

  test("Türkçe biçim", () => {
    expect(formatQuantity("1234.500")).toBe("1.234,5");
    expect(toInput("12.500")).toBe("12,5");
  });

  test("beklenen stok, ondalık hatası olmadan hesaplanır", () => {
    expect(expectedStock("0.100", { movement_type: "GİRİŞ", quantity: "0.2" })).toBe("0.300");
    expect(expectedStock("5.000", { movement_type: "ÇIKIŞ", quantity: "2" })).toBe("3.000");
    expect(expectedStock("5.000", { movement_type: "ÇIKIŞ", quantity: "9" })).toBe("0.000");
    expect(expectedStock("5.000", { movement_type: "SAYIM_FARKI", counted_quantity: "7" })).toBe(
      "7",
    );
  });
});

describe("girişten sonra dönülecek sayfa", () => {
  const origin = "https://stok.example.com";
  test("uygulama içi adres korunur", () => {
    expect(returnPath("?sonra=%2Finventory%3Fa%3D1", origin)).toBe("/inventory?a=1");
  });
  test.each(["https://kotu.example", "//kotu.example", "/\\kotu.example", "javascript:alert(1)"])(
    "%s yok sayılır",
    (target) =>
      expect(returnPath(`?sonra=${encodeURIComponent(target)}`, origin)).toBe("/inventory"),
  );
});

test("firma kodu Türkçe addan üretilir", () => {
  expect(toSlug("Şen Kırtasiye & İNŞAAT A.Ş.")).toBe("sen-kirtasiye-insaat-a-s");
});

describe("ürün formu", () => {
  const draft = { ...toDraft(null), sku: " A1 ", name: "Kalem" };

  test("boş alanlar API biçimine çevrilir", () => {
    expect(parseDraft({ ...draft, unit_cost: "8,50", safety_stock: "" })).toEqual({
      body: {
        sku: "A1",
        name: "Kalem",
        unit: "adet",
        barcode: null,
        category: null,
        min_stock_threshold: "0",
        safety_stock: "0",
        lead_time_days: null,
        unit_cost: "8.50",
      },
    });
  });

  test("hatalı alanlar birlikte bildirilir", () => {
    const result = parseDraft({ ...draft, name: " ", lead_time_days: "366", unit_cost: "0" });
    expect(Object.keys("errors" in result ? result.errors : {}).sort()).toEqual([
      "lead_time_days",
      "name",
      "unit_cost",
    ]);
  });

  test("yalnızca değişen alanlar gönderilir", () => {
    const next = { ...draft, category: "Kırtasiye" };
    const result = parseDraft(next);
    expect("body" in result && changedFields(result.body, next, draft)).toEqual({
      category: "Kırtasiye",
    });
  });
});
