import { expect, test } from "@playwright/test";
import { collectErrors, rows } from "./helpers";

test("yeni firma: kayıt, ürün ekleme, stok girişi, düzenleme, silme ve çıkış", async ({ page }) => {
  const errors = collectErrors(page);
  await page.goto("/inventory?a=1");
  await expect(page).toHaveURL(/\/giris\?sonra=/);
  await page.getByRole("link", { name: "Yeni firma kaydı" }).click();

  const name = `Şen Kırtasiye ${Date.now()}`;
  await page.getByLabel("Firma adı").fill(name);
  await expect(page.getByLabel("Firma kodu")).toHaveValue(/^sen-kirtasiye-\d+$/);
  await page.getByLabel("E-posta").fill("sahip@example.com");
  await page.getByLabel("Parola", { exact: true }).fill("dogru-parola-123");
  await page.getByRole("button", { name: "Firmayı kaydet" }).click();

  await page.getByRole("link", { name: "Şimdilik geç" }).click();
  await page.getByRole("button", { name: "İlk ürünü ekle" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  await expect(dialog.getByText("Bu alan zorunlu")).toHaveCount(2);
  await dialog.getByLabel("Ürün adı").fill("Mavi Kalem");
  await dialog.getByLabel("SKU").fill("KLM-1");
  await dialog.getByLabel("Kritik eşik").fill("12,5");
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  await expect(rows(page)).toHaveCount(1);
  await expect(rows(page)).toContainText("Kritik");

  await page.getByRole("button", { name: "Stok gir" }).click();
  await dialog.getByLabel(/Giren miktar/).fill("20");
  await expect(dialog.getByText("Yeni stok: 20 adet")).toBeVisible();
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  await expect(rows(page)).toContainText("20");
  await expect(rows(page)).not.toContainText("Kritik");

  await page.getByRole("button", { name: "Mavi Kalem: düzenle" }).click();
  await expect(dialog.getByRole("button", { name: "Sil" })).toBeDisabled();
  await dialog.getByLabel("Ürün adı").fill("Lacivert Kalem");
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  await expect(rows(page)).toContainText("Lacivert Kalem");

  await page.getByRole("button", { name: "Lacivert Kalem: stok hareketi" }).click();
  await dialog.getByText("Sayım").click();
  await dialog.getByLabel(/sayılan miktar/).fill("0");
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  await expect(rows(page)).toContainText("Kritik");
  await page.getByRole("button", { name: "Lacivert Kalem: düzenle" }).click();
  await dialog.getByRole("button", { name: "Sil" }).click();
  await page.getByRole("button", { name: "Ürünü sil" }).click();
  await expect(rows(page)).toHaveCount(0);

  await page.getByRole("button", { name: "Çıkış yap" }).click();
  await expect(page).toHaveURL(/\/giris/);
  await page.goBack();
  await expect(page).toHaveURL(/\/giris/);
  expect(errors).toEqual([]);
});

test("sıfırlama bağlantısındaki anahtar adres çubuğunda kalmaz", async ({ page }) => {
  await page.goto("/parola-sifirla#token=gizli");
  await expect(page).toHaveURL(/\/parola-sifirla$/);
  await page.getByLabel("Yeni parola", { exact: true }).fill("yeni-parola-1234");
  await page.getByLabel("Yeni parola (yeniden)").fill("yeni-parola-1234");
  await page.getByRole("button", { name: "Parolayı değiştir" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("geçersiz");
});
