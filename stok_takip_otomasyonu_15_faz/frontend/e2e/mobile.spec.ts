import { expect, test } from "@playwright/test";
import { login, rows } from "./helpers";

test.use({ viewport: { width: 375, height: 667 }, hasTouch: true, isMobile: true });

test("dar ekranda taşma yok, dokunma alanları yeterli", async ({ page }) => {
  await login(page);
  const small = async (): Promise<string[]> =>
    await page
      .locator("button:visible, a:visible, input:not([type=radio]):visible")
      .evaluateAll((elements) =>
        elements
          .filter((element) => !element.closest("[data-sonner-toaster]"))
          .filter((element) => {
            const { width, height } = element.getBoundingClientRect();
            return width < 44 || height < 44;
          })
          .map((element) => element.outerHTML.slice(0, 120)),
      );
  const overflow = async (): Promise<number> =>
    await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );

  expect(await overflow()).toBe(0);
  await expect.poll(small).toEqual([]);
  await expect(rows(page).first()).toContainText("SKU-00000");
  await page.screenshot({ path: "test-results/mobil-liste.png" });

  await page.getByRole("button", { name: "Örnek ürün 00001: stok hareketi" }).tap();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect.poll(small).toEqual([]);
  await page.screenshot({ path: "test-results/mobil-hareket.png" });
  await page.getByRole("button", { name: "Vazgeç" }).tap();
  await page.getByRole("button", { name: "Ürün ekle" }).tap();
  expect(await overflow()).toBe(0);
  await page.screenshot({ path: "test-results/mobil-form.png" });
  await page.getByRole("button", { name: "Vazgeç" }).tap();

  await page.getByRole("button", { name: "Menüyü aç" }).tap();
  await expect(page.getByRole("dialog").getByRole("link", { name: "Stok" })).toBeVisible();
  await expect(page.getByRole("dialog").getByText("Yönetici")).toBeVisible();
});
