import { API_URL } from "@/lib/config";
import { networkError, toApiError } from "./errors";

/**
 * Oturum. Erişim anahtarı yalnızca bu modülün belleğindedir; yenileme anahtarını
 * tarayıcı, sayfa kodunun okuyamadığı çerezde saklar.
 */
export type SessionStatus = "unknown" | "signed-in" | "signed-out";
type SessionMessage = "signed-in" | "signed-out";

const LOCK_NAME = "stok-takip-oturum";
let accessToken: string | null = null;
let status: SessionStatus = "unknown";
let refreshing: Promise<string | null> | null = null;
const listeners = new Set<() => void>();
const channel = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel(LOCK_NAME);

function update(token: string | null): void {
  accessToken = token;
  status = token ? "signed-in" : "signed-out";
  for (const listener of listeners) listener();
}

channel?.addEventListener("message", (event: MessageEvent<SessionMessage>) => {
  if (event.data === "signed-out") update(null);
  // Çerez artık başka bir oturumun olabilir: eski kullanıcının verileri ekranda kalmamalı.
  else window.location.reload();
});

export function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export const getStatus = (): SessionStatus => status;
export const getAccessToken = (): string | null => accessToken;

export function signIn(token: string): void {
  update(token);
  channel?.postMessage("signed-in" satisfies SessionMessage);
}

async function post(path: string): Promise<Response> {
  try {
    return await fetch(`${API_URL}${path}`, { method: "POST", credentials: "include" });
  } catch {
    throw networkError();
  }
}

/** Sekmeler sırayla yeniler: aynı çerez iki kez kullanılırsa sunucu oturumu iptal eder. */
async function exclusively<T>(work: () => Promise<T>): Promise<T> {
  // Web Locks yalnızca https ve localhost'ta vardır.
  if (typeof navigator === "undefined" || !navigator.locks) return work();
  return await navigator.locks.request(LOCK_NAME, work);
}

async function requestToken(): Promise<string | null> {
  const response = await exclusively(() => post("/auth/refresh"));
  if (response.status === 401) return null;
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) throw toApiError(response.status, body);
  return (body as { access_token: string }).access_token;
}

/**
 * Yeni erişim anahtarı alır; oturum bitmişse null döner. Sunucuya ulaşılamazsa hata verir,
 * oturumu kapatmaz. Aynı anda gelen çağrılar tek isteği paylaşır.
 */
export function refreshSession(): Promise<string | null> {
  refreshing ??= requestToken()
    .then((token) => {
      update(token);
      return token;
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

export async function signOut(): Promise<void> {
  const response = await exclusively(() => post("/auth/logout"));
  if (!response.ok) throw toApiError(response.status, null);
  update(null);
  channel?.postMessage("signed-out" satisfies SessionMessage);
}
