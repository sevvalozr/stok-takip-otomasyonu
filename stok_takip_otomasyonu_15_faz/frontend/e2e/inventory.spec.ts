import { type BrowserContext, expect, type Page, test } from "@playwright/test";
import { collectErrors, login, rows } from "./helpers";

test.describe.configure({ mode: "serial" });

let context: BrowserContext;
let page: Page;
let errors: string[];

test.beforeAll(async ({ browser }) => {
  context = await browser.newContext({ baseURL: "http://localhost:3000" });
  page = await context.newPage();
  errors = collectErrors(page);
  await login(page);
});

test.afterAll(async () => {
  await context.close();
});

test("barkod okutma, kategori ve kritik stok filtresi", async () => {
  const search = page.getByLabel("Ürün ara");
  await search.pressSequentially("8690000004321");
  await search.press("Enter");
  await expect(rows(page)).toHaveCount(1);
  await expect(rows(page)).toContainText("SKU-04321");
  // İkinci okutma ilkinin yerine yazılır
  await search.pressSequentially("8690000000007");
  await expect(rows(page)).toContainText("SKU-00007");
  await expect(rows(page)).toHaveCount(1);
  await search.fill("bulunmayanurun");
  await page.getByRole("button", { name: "Filtreleri temizle" }).click();

  await page.getByRole("button", { name: "Kritik stok" }).click();
  await expect(rows(page).first()).toContainText("Kritik");
  await page.getByRole("button", { name: "Kritik stok" }).click();
  await page.getByLabel("Kategori").click();
  await page.getByRole("option", { name: "Kategori 3" }).click();
  await expect(rows(page).first()).toContainText("SKU-00003");
  await page.getByLabel("Kategori").click();
  await page.getByRole("option", { name: "Tüm kategoriler" }).click();
  await expect(rows(page).first()).toContainText("SKU-00000");
});

test("stok hemen değişir, sunucu reddederse geri döner", async () => {
  const row = rows(page).filter({ hasText: "SKU-00005" });
  const move = page.getByRole("button", { name: "Örnek ürün 00005: stok hareketi" });
  const dialog = page.getByRole("dialog");
  let release: () => void = () => undefined;
  await page.route("**/movements", async (route) => {
    await new Promise<void>((resolve) => {
      release = resolve;
    });
    await route.continue();
  });

  await move.click();
  await dialog.getByLabel(/Giren miktar/).fill("1000");
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  // Yanıt henüz gelmedi
  await expect(row).toContainText("1.005");
  const saved = page.waitForResponse("**/movements");
  release();
  expect((await saved).status()).toBe(201);
  await expect(row).toContainText("1.005");

  await move.click();
  await dialog.getByText("Çıkış").click();
  await dialog.getByLabel(/Çıkan miktar/).fill("2000");
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  await expect(row).not.toContainText("1.005");
  release();
  await expect(row).toContainText("1.005");
  await expect(page.getByText(/Örnek ürün 00005: /).last()).toBeVisible();
  await page.unroute("**/movements");
});

test("bağlantı kesilince belirsizlik bildirilir", async () => {
  await page.route("**/movements", (route) => route.abort());
  await page.getByRole("button", { name: "Örnek ürün 00006: stok hareketi" }).click();
  await page
    .getByRole("dialog")
    .getByLabel(/Giren miktar/)
    .fill("1");
  await page.getByRole("dialog").getByRole("button", { name: "Kaydet" }).click();
  await expect(page.getByText(/hareket kaydedilmiş olabilir/)).toBeVisible();
  await expect(rows(page).filter({ hasText: "SKU-00006" })).toContainText("6adet");
  await page.unroute("**/movements");
});

test("süresi dolan anahtar fark edilmeden yenilenir", async () => {
  let rejected = 0;
  await page.route("**/products?**", async (route) => {
    rejected += 1;
    if (rejected > 1) return await route.fallback();
    await route.fulfill({
      status: 401,
      json: { detail: "x" },
      headers: { "Access-Control-Allow-Origin": "http://localhost:3000" },
    });
  });
  await page.getByRole("button", { name: "Listeyi yenile" }).click();
  await expect.poll(() => rejected).toBeGreaterThan(1);
  await expect(rows(page).first()).toContainText("SKU-00000");
  await page.unroute("**/products?**");
});

test("Analist listeyi görür, değiştirme düğmelerini görmez", async () => {
  await page.route("**/auth/me", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), role: "Analist" } });
  });
  await page.reload();
  await expect(rows(page).first()).toBeVisible();
  await expect(page.getByText("Analist")).toBeVisible();
  await expect(page.getByRole("button", { name: /stok hareketi|düzenle|Ürün ekle/ })).toHaveCount(
    0,
  );
  await page.unroute("**/auth/me");
});

test("sekmeler aynı anda yenilenince oturum kapanmaz, çıkış hepsini kapatır", async () => {
  const others = await Promise.all([context.newPage(), context.newPage()]);
  const tabs = [page, ...others];
  await Promise.all(tabs.map((tab) => tab.goto("/inventory")));
  await Promise.all(tabs.map((tab) => tab.reload()));
  for (const tab of tabs) await expect(rows(tab).first()).toBeVisible();

  // Yenileme isteği yoldayken üst üste F5
  const refused: number[] = [];
  page.on("response", (response) => {
    if (response.url().endsWith("/auth/refresh") && !response.ok()) refused.push(response.status());
  });
  for (let count = 0; count < 12; count += 1) {
    const sent = page.waitForRequest("**/auth/refresh");
    page.reload().catch(() => undefined);
    await sent;
    await page.waitForTimeout(count * 3);
  }
  await page.waitForLoadState("load");
  await page.waitForTimeout(500);
  expect(refused).toEqual([]);
  await expect(rows(page).first()).toBeVisible();

  await page.getByRole("button", { name: "Çıkış yap" }).click();
  for (const tab of tabs) await expect(tab).toHaveURL(/\/giris/);
  expect(errors).toEqual([]);
});
