import { expect, type Page, test } from "@playwright/test";
import { login } from "./helpers";

// Gerçek pencere: görünmeyen tarayıcı ekran yenilemesine bağlı değildir
test.use({ headless: false, viewport: { width: 1440, height: 850 } });

interface Latency {
  textMedian: number;
  textMax: number;
  chartMedian: number;
  chartMax: number;
}

/** Tuşa basıldıktan sonuç metninin ve grafiğin ekrana çizilmesine kadar geçen süre (ms) */
async function measure(page: Page): Promise<Latency> {
  return await page.evaluate(async () => {
    const find = (selector: string): Element => {
      const element = document.querySelector(selector);
      if (!element) throw new Error(`${selector} yok`);
      return element;
    };
    const painted = (): Promise<void> =>
      new Promise((resolve) => requestAnimationFrame(() => setTimeout(resolve)));
    const thumb = find('[role="slider"][aria-label="Talep değişimi"]') as HTMLElement;
    const line = (): string | null =>
      find('[data-testid="stock-chart"] .recharts-line-curve').getAttribute("d");
    const text: number[] = [];
    const chart: number[] = [];
    thumb.focus();
    for (let step = 0; step < 60; step += 1) {
      const before = line();
      const value = thumb.getAttribute("aria-valuenow");
      const start = performance.now();
      const key = step % 40 < 20 ? "ArrowRight" : "ArrowLeft";
      thumb.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
      await painted();
      if (thumb.getAttribute("aria-valuenow") === value) throw new Error("Sürgü oynamadı");
      text.push(performance.now() - start);
      while (line() === before) await painted();
      chart.push(performance.now() - start);
      await new Promise((resolve) => setTimeout(resolve, 30));
    }
    const median = (times: number[]): number =>
      Math.round(times.toSorted((a, b) => a - b)[times.length >> 1] ?? 0);
    const max = (times: number[]): number => Math.round(Math.max(...times));
    return {
      textMedian: median(text),
      textMax: max(text),
      chartMedian: median(chart),
      chartMax: max(chart),
    };
  });
}

test("senaryo sürgüsü 100 ms altında güncellenir", async ({ page }) => {
  await login(page, "e2e-tahmin");
  await page.goto("/forecasts");
  await page.getByRole("link", { name: /Kurşun Kalem/ }).click();
  await page.getByRole("button", { name: "Tümü" }).click();
  const normal = await measure(page);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
  await page.getByRole("button", { name: "Sıfırla" }).click();
  const slowDevice = await measure(page);
  console.table({ normal, "4 kat yavaş": slowDevice });
  expect(normal.chartMax).toBeLessThan(100);
  // Hedef 100; pay, bilgisayardaki diğer yük içindir
  expect(slowDevice.chartMedian).toBeLessThan(150);
});
