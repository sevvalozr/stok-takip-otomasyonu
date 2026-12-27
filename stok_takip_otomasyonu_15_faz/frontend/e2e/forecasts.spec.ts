import { type BrowserContext, expect, type Page, test } from "@playwright/test";
import { addDays, formatDay } from "../src/lib/dates";
import { collectErrors, login } from "./helpers";

test.describe.configure({ mode: "serial" });

interface Inputs {
  today: string;
  forecast_start_date: string;
  current_stock: string;
  stockout_date: string;
}
interface Daily {
  daily: { expected_demand: string }[];
  accuracy_30: number;
}

let context: BrowserContext;
let page: Page;
let errors: string[];
let inputs: Inputs;
let forecast: Daily;

const slider = (name: string) => page.getByRole("slider", { name });
const result = (id: string) => page.getByTestId(id);

/** Beklenen gün, uygulamanın hesabından bağımsız olarak gün gün düşülerek bulunur. */
function stockoutAt(factor: number): string {
  let left = Number(inputs.current_stock);
  for (const [day, { expected_demand }] of forecast.daily.entries()) {
    left -= Number(expected_demand) * factor;
    if (left <= 0) return formatDay(addDays(inputs.today, day));
  }
  throw new Error("Stok tahmin süresinde bitmiyor");
}

test.beforeAll(async ({ browser }) => {
  context = await browser.newContext({
    baseURL: "http://localhost:3000",
    viewport: { width: 1280, height: 900 },
  });
  page = await context.newPage();
  errors = collectErrors(page);
  await login(page, "e2e-tahmin");
});

test.afterAll(async () => {
  await context.close();
});

test("listeden ürüne gidilir, grafik ve rozet görünür", async () => {
  await page.getByRole("link", { name: "Tahminler" }).click();
  await expect(page.getByTestId("urgent-list").getByRole("link").first()).toBeVisible();
  await page.screenshot({ path: "test-results/tahminler.png" });
  await page.getByLabel("Ürün ara").fill("Kurşun");
  const [first, second] = await Promise.all([
    page.waitForResponse(/\/products\/[^/]+\/reorder$/),
    page.waitForResponse(/\/products\/[^/]+\/forecast$/),
    page.getByRole("link", { name: /Kurşun Kalem/ }).click(),
  ]);
  inputs = (await first.json()) as Inputs;
  forecast = (await second.json()) as Daily;

  await expect(
    page.getByText(`30 günlük isabet: %${Math.round(forecast.accuracy_30 * 100)}`),
  ).toBeVisible();
  const chart = page.getByTestId("demand-chart");
  await expect(chart.locator(".recharts-line-curve")).toHaveCount(2);
  await expect(chart.locator('.recharts-line-curve[stroke-dasharray^="6"]')).toHaveCount(1);
  await expect(chart.locator(".recharts-area-area")).toHaveCount(1);
  await expect(chart.getByTestId("anomaly").first()).toBeVisible();
  await page.screenshot({ path: "test-results/tahmin.png", fullPage: true });
});

test("anomali günü açıklanır", async () => {
  const mark = page.getByTestId("demand-chart").getByTestId("anomaly").first();
  const box = await mark.boundingBox();
  if (!box) throw new Error("İşaret yok");
  await page.mouse.move(box.x + box.width / 2, box.y + 40);
  await expect(page.getByText(/Olağan dışı satış: önceki satışlara göre/)).toBeVisible();
  await page.mouse.move(0, 0);
});

test("sürgüler tükenme tarihini anında ve doğru günceller", async () => {
  const normal = formatDay(inputs.stockout_date);
  await expect(result("stockout")).toContainText(normal);
  expect(stockoutAt(1)).toBe(normal);

  const requests: string[] = [];
  const track = (request: { url: () => string }): void => {
    requests.push(request.url());
  };
  page.on("request", track);
  await slider("Talep değişimi").focus();
  for (let change = 5; change <= 100; change += 5) {
    await page.keyboard.press("ArrowRight");
    await expect(result("stockout").locator("dd").first()).toHaveText(stockoutAt(1 + change / 100));
  }
  await page.keyboard.press("Home");
  await expect(result("stockout").locator("dd").first()).toHaveText(stockoutAt(0.5));
  await expect(result("stockout")).toContainText(`Normalde: ${normal}`);
  await expect(
    page.getByTestId("demand-chart").locator('[stroke="var(--chart-2)"]').first(),
  ).toBeVisible();

  await page.getByRole("button", { name: "Sıfırla" }).click();
  await slider("Tedarik gecikmesi").focus();
  await page.keyboard.press("End");
  await expect(page.getByText("30 gün gecikir")).toBeVisible();
  // Gecikme, siparişsiz tükenme tarihini değiştirmez
  await expect(result("stockout").locator("dd").first()).toHaveText(normal);
  await expect(result("delivery")).toContainText(/\d+ gün stoksuz kalırsınız/);
  await page.screenshot({ path: "test-results/senaryo.png", fullPage: true });
  await page.getByRole("button", { name: "Sıfırla" }).click();
  page.off("request", track);
  expect(requests).toEqual([]);
});

test("tarih aralığı iki grafikte birlikte değişir, tablo açılır", async () => {
  await page.getByRole("button", { name: "±30 gün" }).click();
  await page.getByText("Sayıları tablo olarak göster").click();
  await expect(page.getByRole("table").getByRole("row")).toHaveCount(62);
  const before = await page.getByTestId("range").textContent();
  await slider("Bitiş tarihi").focus();
  await page.keyboard.press("ArrowLeft");
  await expect(page.getByTestId("range")).not.toHaveText(before ?? "");
  await expect(page.getByRole("table").getByRole("row")).toHaveCount(61);
  await page.getByRole("button", { name: "Tümü" }).click();
  await expect(page.getByTestId("stock-chart")).toBeVisible();
});

test("tahmin başlatılır, ilerleme gösterilir", async () => {
  await page.getByRole("link", { name: "Tahminlere dön" }).click();
  let polls = 0;
  await page.route("**/tasks/*", async (route) => {
    polls += 1;
    const response = await route.fetch();
    const progress = polls === 1 ? {} : { status: "running", progress: 40 };
    const body = polls > 2 ? { status: "completed", progress: 100 } : progress;
    await route.fulfill({ response, json: { ...(await response.json()), ...body } });
  });
  await page.getByRole("button", { name: "Tahmini güncelle" }).click();
  await expect(page.getByText("Sırada bekliyor")).toBeVisible();
  await expect(page.getByText("Tahmin hesaplanıyor: %40")).toBeVisible();
  await expect(page.getByText("Tahminler güncellendi")).toBeVisible();
  await expect(page.getByRole("button", { name: "Tahmini güncelle" })).toBeEnabled();
  await page.unroute("**/tasks/*");
});

test("tahmini olmayan ürün ve Analist görünümü", async () => {
  await page.route("**/auth/me", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), role: "Analist" } });
  });
  await page.reload();
  await page.getByLabel("Ürün ara").fill("BOS-1");
  await expect(page.getByRole("button", { name: "Tahmini güncelle" })).toHaveCount(0);
  await page.getByRole("link", { name: /Yeni ürün/ }).click();
  await expect(page.getByText(/henüz tahmin yok/)).toBeVisible();
  await expect(page.getByText("Şöyle olsa ne olur?")).toHaveCount(0);
  await page.unroute("**/auth/me");
  expect(errors).toEqual([]);
});

test("dar ekranda taşma yok, dokunma alanları yeterli", async () => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto("/forecasts");
  await page.getByRole("link", { name: /Kurşun Kalem/ }).click();
  await expect(page.getByTestId("stock-chart")).toBeVisible();
  const problems = await page.evaluate(() => {
    const small = [...document.querySelectorAll("button, a, summary, [data-slot=slider]")]
      .filter((element) => element.checkVisibility())
      .filter((element) => {
        const { width, height } = element.getBoundingClientRect();
        return width < 44 || height < 44;
      })
      .map((element) => element.outerHTML.slice(0, 120));
    const page = document.documentElement;
    return {
      small,
      overflow: page.scrollWidth - page.clientWidth,
      // Yalnızca içerik kayar; sayfanın kendisi ikinci bir kaydırma çubuğu göstermez
      secondScrollbar: page.scrollHeight - page.clientHeight,
    };
  });
  expect(problems).toEqual({ small: [], overflow: 0, secondScrollbar: 0 });
  await page.screenshot({ path: "test-results/mobil-tahmin.png" });
});
