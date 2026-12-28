import { type NextRequest, NextResponse } from "next/server";
import { API_URL, NONCE_HEADER } from "@/lib/config";

/** API aynı alan adındaysa (`/api`) ayrıca izin gerekmez. */
const API_ORIGIN = API_URL.startsWith("/") ? "" : new URL(API_URL).origin;

/** Yalnızca bu yanıta özel anahtarı taşıyan betikler çalışır; sayfaya sızan kod çalışmaz. */
export function proxy(request: NextRequest): NextResponse {
  const nonce = btoa(crypto.randomUUID());
  const isDevelopment = process.env.NODE_ENV === "development";
  const policy = [
    "default-src 'self'",
    // React geliştirme araçları eval kullanır.
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${isDevelopment ? " 'unsafe-eval'" : ""}`,
    // Bileşenler konum ve boyutu satır içi stille verir.
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    "font-src 'self'",
    `connect-src 'self' ${API_ORIGIN}${isDevelopment ? " ws:" : ""}`,
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");

  const headers = new Headers(request.headers);
  headers.set("Content-Security-Policy", policy);
  headers.set(NONCE_HEADER, nonce);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", policy);
  response.headers.set("X-Content-Type-Options", "nosniff");
  // Sıfırlama bağlantısı gibi adresler başka sitelere sızmaz.
  response.headers.set("Referrer-Policy", "no-referrer");
  return response;
}

export const config = {
  matcher: "/((?!_next/static|_next/image|favicon.ico).*)",
};
