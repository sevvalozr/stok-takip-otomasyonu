/** Tarihler API'deki gibi "2026-01-14" metnidir; saat dilimi hesaba karışmaz. */
const DAY = 86_400_000;
const short = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "short", timeZone: "UTC" });
const long = new Intl.DateTimeFormat("tr-TR", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});

export function addDays(day: string, count: number): string {
  return new Date(Date.parse(day) + count * DAY).toISOString().slice(0, 10);
}

export function daysBetween(from: string, to: string): number {
  return Math.round((Date.parse(to) - Date.parse(from)) / DAY);
}

export function formatShortDay(day: string): string {
  return short.format(Date.parse(day));
}

export function formatDay(day: string): string {
  return long.format(Date.parse(day));
}
