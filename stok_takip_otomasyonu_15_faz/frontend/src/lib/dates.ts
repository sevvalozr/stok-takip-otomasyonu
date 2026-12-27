/** Tarihler API'deki gibi "2026-01-14" metnidir; saat dilimi hesaba karışmaz. */
const DAY = 86_400_000;
const short = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "short", timeZone: "UTC" });
const long = new Intl.DateTimeFormat("tr-TR", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});

const moment = new Intl.DateTimeFormat("tr-TR", {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "Europe/Istanbul",
});
const isoDay = new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Istanbul" });

/** Sunucu da günü Türkiye takvimine göre belirler. */
export function today(): string {
  return isoDay.format(new Date());
}

export function formatMoment(timestamp: string): string {
  return moment.format(Date.parse(timestamp));
}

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
