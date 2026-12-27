import createClient from "openapi-fetch";
import { API_URL } from "@/lib/config";
import { ApiError, networkError, toApiError } from "./errors";
import type { components, paths } from "./schema";
import { getAccessToken, refreshSession } from "./session";

export type Schemas = components["schemas"];

async function send(request: Request, token: string | null): Promise<Response> {
  if (token) request.headers.set("Authorization", `Bearer ${token}`);
  try {
    return await fetch(request);
  } catch (error) {
    if (request.signal.aborted) throw error;
    throw networkError();
  }
}

/** Süresi dolan anahtarı yeniler ve isteği bir kez yineler. */
export async function authorizedFetch(request: Request): Promise<Response> {
  const token = getAccessToken() ?? (await refreshSession());
  if (!token) throw new ApiError(401, "Oturumunuz sona erdi. Lütfen yeniden giriş yapın.");
  const retry = request.clone();
  const response = await send(request, token);
  if (response.status !== 401) return response;
  // Beklerken başka bir istek anahtarı yenilemiş olabilir.
  const current = getAccessToken();
  const renewed = current && current !== token ? current : await refreshSession();
  return renewed ? send(retry, renewed) : response;
}

/** Oturum gerektiren uç noktalar */
export const api = createClient<paths>({ baseUrl: API_URL, fetch: authorizedFetch });

/** Giriş, kayıt ve parola sıfırlama; yenileme çerezini alabilmek için çerez kullanır. */
export const publicApi = createClient<paths>({
  baseUrl: API_URL,
  credentials: "include",
  fetch: (request) => send(request, null),
});

interface Result<T> {
  data?: T;
  error?: unknown;
  response: Response;
}

/** Başarılı yanıtın gövdesini döndürür, değilse ApiError fırlatır. */
export async function unwrap<T>(request: Promise<Result<T>>): Promise<T> {
  const { data, error, response } = await request;
  if (!response.ok) throw toApiError(response.status, error);
  return data as T;
}
