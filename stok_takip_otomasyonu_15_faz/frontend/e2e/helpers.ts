import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { expect, type Locator, type Page } from "@playwright/test";

export const COMPANY = {
  slug: "e2e-firma",
  email: "admin@example.com",
  password: "dogru-parola-123",
};
export const PRODUCT_COUNT = 10_000;

export async function login(page: Page, slug = COMPANY.slug): Promise<void> {
  await page.goto("/giris");
  await page.getByLabel("Firma kodu").fill(slug);
  await page.getByLabel("E-posta").fill(COMPANY.email);
  await page.getByLabel("Parola", { exact: true }).fill(COMPANY.password);
  await page.getByRole("button", { name: "Giriş yap" }).click();
  await expect(rows(page).first()).toBeVisible();
}

export function rows(page: Page): Locator {
  return page.getByTestId("product-row");
}

/** Sayfadaki hataları toplar: içerik güvenliği ihlalleri de konsola yazılır. */
export function collectErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    // Beklenen 4xx yanıtlarını tarayıcı kendisi yazar
    if (message.type() === "error" && !message.text().includes("Failed to load resource")) {
      errors.push(message.text());
    }
  });
  return errors;
}

const READERS = {
  pdf: "from pypdf import PdfReader; text = PdfReader(sys.argv[1]).pages[0].extract_text()",
  xlsx: "import openpyxl; text = str(list(openpyxl.load_workbook(open(sys.argv[1], 'rb')).active.values))",
};

/** İnen dosyayı, onu üreten koddan bağımsız olarak okur. */
export async function readOrder(path: string, type: keyof typeof READERS): Promise<string> {
  const python = process.platform === "win32" ? "Scripts/python" : "bin/python";
  const code = `import sys; sys.stdout.reconfigure(encoding="utf-8"); ${READERS[type]}; print(text)`;
  const run = promisify(execFile);
  return (await run(`../backend/.venv/${python}`, ["-c", code, path])).stdout;
}
