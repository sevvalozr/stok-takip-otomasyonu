export const HOME_PATH = "/inventory";
const PARAMETER = "sonra";

export function loginPath(current: string): string {
  return `/giris?${new URLSearchParams({ [PARAMETER]: current })}`;
}

/** Girişten sonra dönülecek sayfa. Başka siteye yönlendiren adresler yok sayılır. */
export function returnPath(search: string, origin: string): string {
  const target = new URLSearchParams(search).get(PARAMETER);
  if (!target?.startsWith("/") || !URL.canParse(target, origin)) return HOME_PATH;
  const url = new URL(target, origin);
  return url.origin === origin ? url.pathname + url.search : HOME_PATH;
}
