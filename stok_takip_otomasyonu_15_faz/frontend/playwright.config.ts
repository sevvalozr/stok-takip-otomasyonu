import { defineConfig } from "@playwright/test";

const python = process.platform === "win32" ? ".venv\\Scripts\\python" : ".venv/bin/python";

/** Kurulu Chrome'u kullanır. Önce `npm run build`; API test veritabanıyla açılır. */
export default defineConfig({
  testDir: "e2e",
  workers: 1,
  timeout: 40_000,
  reporter: "list",
  use: { baseURL: "http://localhost:3000", channel: "chrome", locale: "tr-TR" },
  webServer: [
    {
      command: `${python} -m tests.e2e_server`,
      cwd: "../backend",
      url: "http://localhost:8000/health",
      timeout: 60_000,
      gracefulShutdown: { signal: "SIGTERM", timeout: 2000 },
    },
    { command: "npm run start", url: "http://localhost:3000/giris", timeout: 30_000 },
  ],
});
