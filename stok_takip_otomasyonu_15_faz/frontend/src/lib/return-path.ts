export const HOME_PATH = "/inventory";
/** Yeni kaydolan firma buradan başlar. */
export const START_PATH = "/baslangic";
const PARAMETER = "sonra";

export function loginPath(current: string): string {
  return `/giris?${new URLSearchParams({ [PARAMETER]: current })}`;
}

/** Girişten sonra dönülecek sayfa. Başka siteye yönlendiren adresler yok sayılır. */
export function returnPath(search: string, origin: string, home = HOME_PATH): string {
  const target = new URLSearchParams(search).get(PARAMETER);
  if (!target?.startsWith("/") || !URL.canParse(target, origin)) return home;
  const url = new URL(target, origin);
  return url.origin === origin ? url.pathname + url.search : home;
}
