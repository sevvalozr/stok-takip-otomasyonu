/** Miktarlar API'de en fazla 3 ondalıklı metindir; hesaplar binde birlik tam sayılarla yapılır. */
const SCALE = 1000;
const INPUT = /^\d{1,11}(?:[.,]\d+)?$/;
const THOUSANDS = /^\d{1,3}(?:\.\d{3})+$/;
const formatter = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 3 });

export function toThousandths(value: string): number {
  return Math.round(Number(value) * SCALE);
}

export function fromThousandths(value: number): string {
  return (value / SCALE).toFixed(3);
}

export function formatQuantity(value: string): string {
  return formatter.format(Number(value));
}

/** API'den gelen "12.500" değerini giriş kutusunda "12,5" olarak gösterir. */
export function toInput(value: string | null): string {
  return value === null ? "" : String(Number(value)).replace(".", ",");
}

export type ParsedNumber = { value: string } | { error: string };

/** Kullanıcının yazdığı sayıyı API biçimine çevirir; ondalık ayırıcı virgül veya noktadır. */
export function parseNumber(text: string, places: number): ParsedNumber {
  const input = text.trim();
  if (THOUSANDS.test(input)) return { error: "Binlik ayırıcı kullanmayın" };
  if (!INPUT.test(input)) return { error: "Geçerli bir sayı yazın" };
  const value = input.replace(",", ".");
  if ((value.split(".")[1] ?? "").length > places) {
    return {
      error: places ? `En fazla ${places} ondalık basamak olabilir` : "Tam sayı yazın",
    };
  }
  return { value };
}
