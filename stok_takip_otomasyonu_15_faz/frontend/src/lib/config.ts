/** Tarayıcının bağlandığı API adresi; çerezler için arayüzle aynı alan adında olmalıdır. */
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
/** Yalnızca sunucu içinde kullanılır: tema betiğine o yanıtın güvenlik anahtarını taşır. */
export const NONCE_HEADER = "x-nonce";
