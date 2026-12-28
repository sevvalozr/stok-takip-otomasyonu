import { defineConfig } from "@playwright/test";

/**
 * Açık olan üretim kurulumunu HTTPS üzerinden dener; veriyi testler kendisi kaydeder:
 * npx playwright test -c playwright.prod.config.ts
 */
export default defineConfig({
  testDir: "e2e",
  testMatch: ["account.spec.ts", "ux.spec.ts"],
  workers: 1,
  timeout: 40_000,
  reporter: "list",
  use: {
    baseURL: process.env.PROD_URL ?? "https://stok.localhost:8443",
    // Denemede sertifika kendinden imzalıdır
    ignoreHTTPSErrors: true,
    channel: "chrome",
    locale: "tr-TR",
  },
});
