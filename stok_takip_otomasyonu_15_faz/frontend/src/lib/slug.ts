const LETTERS: Record<string, string> = { ı: "i", ş: "s", ğ: "g", ü: "u", ö: "o", ç: "c" };

/** "Şen Kırtasiye A.Ş." → "sen-kirtasiye-a-s" */
export function toSlug(name: string): string {
  return name
    .toLocaleLowerCase("tr")
    .replace(/[ışğüöç]/g, (letter) => LETTERS[letter] ?? letter)
    .replace(/[^a-z0-9]+/g, "-")
    .slice(0, 63)
    .replace(/^-+|-+$/g, "");
}
