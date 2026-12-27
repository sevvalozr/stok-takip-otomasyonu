import { expect, type Page, test } from "@playwright/test";
import { login, PRODUCT_COUNT, rows } from "./helpers";

// Gerçek pencere: görünmeyen tarayıcı ekran yenilemesine bağlı değildir
test.use({ headless: false, viewport: { width: 1440, height: 850 } });

interface Smoothness {
  fps: number;
  p95: number;
  longest: number;
  /** Bir ekran yenilemesinden uzun süren karelerin oranı (%) */
  late: number;
  maxRows: number;
}

/** Her karede `step` piksel kaydırır ve kareler arasındaki süreyi ölçer. */
async function scroll(page: Page, step: number, frames: number): Promise<Smoothness> {
  return await page.evaluate(
    async ([pixels, count]) => {
      const scroller = document.querySelector('[data-testid="product-scroller"]');
      if (!scroller || !pixels || !count) throw new Error("Liste yok");
      const times: number[] = [];
      let maxRows = 0;
      let last = await new Promise(requestAnimationFrame);
      for (let frame = 0; frame < count; frame += 1) {
        scroller.scrollTop += pixels;
        const now = await new Promise(requestAnimationFrame);
        times.push(now - last);
        last = now;
        maxRows = Math.max(maxRows, scroller.querySelectorAll('[role="row"]').length);
      }
      const sorted = times.toSorted((a, b) => a - b);
      const total = times.reduce((sum, time) => sum + time, 0);
      return {
        fps: Math.round((10_000 * times.length) / total) / 10,
        p95: Math.round((sorted[Math.floor(times.length * 0.95)] ?? 0) * 10) / 10,
        longest: Math.round((sorted.at(-1) ?? 0) * 10) / 10,
        late: Math.round((1000 * times.filter((time) => time > 25).length) / times.length) / 10,
        maxRows,
      };
    },
    [step, frames],
  );
}

test("10.000 satır 60 FPS kayar", async ({ page }) => {
  await login(page);
  const loading = await scroll(page, 100, 300);
  // Listenin tamamını yükle
  await expect
    .poll(
      async () => {
        await page.getByTestId("product-scroller").evaluate((element) => {
          element.scrollTop = element.scrollHeight;
        });
        return await rows(page).last().getAttribute("aria-rowindex");
      },
      { timeout: 25_000, intervals: [100] },
    )
    .toBe(String(PRODUCT_COUNT + 1));
  await expect(page.getByText("Yükleniyor…")).toHaveCount(0);

  const top = async (): Promise<void> => {
    await page.getByTestId("product-scroller").evaluate((element) => {
      element.scrollTop = 0;
    });
    await page.waitForTimeout(300);
  };
  await top();
  const normal = await scroll(page, 100, 300);
  await top();
  const fast = await scroll(page, 1500, 300);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
  await top();
  const slowDevice = await scroll(page, 100, 300);
  console.table({ yüklenirken: loading, normal, "çok hızlı": fast, "4 kat yavaş": slowDevice });

  for (const result of [loading, normal, fast, slowDevice]) {
    expect(result.maxRows).toBeLessThan(60);
  }
  expect(normal.fps).toBeGreaterThan(57);
});
