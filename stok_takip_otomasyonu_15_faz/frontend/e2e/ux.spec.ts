import { type BrowserContext, expect, type Page, test } from "@playwright/test";
import { addDays, today } from "../src/lib/dates";
import { COMPANY, collectErrors, readOrder } from "./helpers";

test.describe.configure({ mode: "serial" });

let context: BrowserContext;
let page: Page;
let errors: string[];
let started: number;

const csv = (name: string, lines: readonly string[]) => ({
  name,
  mimeType: "text/csv",
  buffer: Buffer.from(`\ufeff${lines.join("\r\n")}`),
});
const PRODUCTS = [
  "sku;ad;birim;kritik_esik;emniyet_stogu;birim_maliyet;baslangic_stogu",
  "KLM-1;Mavi Kalem;adet;20;5;8,50;100",
  "DFT-1;Çizgili Defter;adet;0;0;;900",
  "HATA-1;Bozuk Satır;adet;eksi;0;;1",
];
const bell = () => page.getByRole("button", { name: /^Bildirimler/ });
const step = () => page.locator("li[aria-current=step]");

/** Yoklama zamanını beklemeden ileri sarar. */
async function skipPollInterval(): Promise<void> {
  await page.clock.fastForward(31_000);
}

test.beforeAll(async ({ browser }) => {
  context = await browser.newContext({
    baseURL: "http://localhost:3000",
    viewport: { width: 1280, height: 900 },
    colorScheme: "light",
  });
  page = await context.newPage();
  errors = collectErrors(page);
  await page.clock.install();
  started = Date.now();
});

test.afterAll(async () => {
  await context.close();
});

test("yeni firma üç adımda ilk tahminine ulaşır", async () => {
  test.setTimeout(90_000);
  await page.goto("/kayit");
  await page.getByLabel("Firma adı").fill("Rehber Kırtasiye");
  await page.getByLabel("Firma kodu").fill(`rehber-${started}`);
  await page.getByLabel("E-posta").fill(COMPANY.email);
  await page.getByLabel("Parola").fill(COMPANY.password);
  await page.getByRole("button", { name: "Firmayı kaydet" }).click();
  await expect(page).toHaveURL(/\/baslangic$/);
  await expect(step()).toContainText("Ürünlerinizi ekleyin");

  const [template] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Excel", exact: true }).click(),
  ]);
  expect(template.suggestedFilename()).toBe("products-sablon.xlsx");

  await page.getByLabel(/^Ürünler dosyası/).setInputFiles(csv("urunler.csv", PRODUCTS));
  const problems = page.getByRole("list", { name: "Hatalı satırlar" });
  await expect(problems).toContainText("Satır 4 · kritik_esik");
  await page.screenshot({ path: "test-results/rehber.png" });
  // Önizleme hiçbir şey kaydetmez
  await page.reload();
  await expect(step()).toContainText("Ürünlerinizi ekleyin");
  await page.getByLabel(/^Ürünler dosyası/).setInputFiles(csv("urunler.csv", PRODUCTS));
  await page.getByRole("button", { name: "2 ürün kaydet" }).click();
  await expect(page.getByText("2 ürün eklendi, 1 hatalı satır atlandı")).toBeVisible();

  await expect(step()).toContainText("Geçmiş satışlarınızı yükleyin");
  const sales = Array.from({ length: 120 }, (_, index) => {
    const day = addDays(today(), index - 120);
    return [`KLM-1;${day};${4 + (index % 3)};12`, `DFT-1;${day};${2 + (index % 2)};30`];
  });
  await page
    .getByLabel(/^Geçmiş satışlar dosyası/)
    .setInputFiles(csv("satislar.csv", ["sku;satis_tarihi;miktar;birim_fiyat", ...sales.flat()]));
  await page.getByRole("button", { name: "240 satış kaydet" }).click();

  await expect(step()).toContainText("İlk tahmininizi görün");
  await page.getByRole("button", { name: "İlk tahmini başlat" }).click();
  await expect(page.getByRole("link", { name: "İlk tahmini gör" })).toBeVisible({
    timeout: 45_000,
  });
  await page.screenshot({ path: "test-results/rehber-bitti.png" });
  await page.getByRole("link", { name: "İlk tahmini gör" }).click();
  await expect(page.getByTestId("demand-chart")).toBeVisible();
});

test("yalnızca klavyeyle ürün bulunur ve stok çıkışı yapılır", async () => {
  await page.keyboard.press("Control+k");
  await expect(page.getByRole("dialog", { name: "Komut paleti" })).toBeVisible();
  await page.keyboard.type("mavi");
  await expect(page.getByRole("option", { name: /Mavi Kalem/ })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await page.screenshot({ path: "test-results/palet.png" });
  await page.keyboard.press("Enter");
  await expect(page.getByRole("option", { name: "Stok hareketi gir" })).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Giren miktar (adet)")).toBeFocused();
  // Açık formun üstüne palet açılmaz
  await page.keyboard.press("Control+k");
  await expect(page.getByRole("dialog")).toHaveCount(1);
  await page.keyboard.press("Shift+Tab");
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("Tab");
  await page.keyboard.type("90");
  await page.keyboard.press("Enter");
  await expect(page.getByText("Mavi Kalem: yeni stok 10 adet")).toBeVisible();

  await page.keyboard.press("Control+k");
  await page.keyboard.type("STOK");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/inventory$/);
  await expect(page.getByTestId("product-row").first()).toContainText("10");
});

test("bildirimler kendiliğinden gelir ve okunur", async () => {
  await skipPollInterval();
  await expect(bell()).toHaveAccessibleName("Bildirimler, 2 okunmamış");
  await bell().click();
  const list = page.getByRole("list", { name: "Bildirim listesi" }).getByRole("link");
  await expect(list.nth(0)).toContainText("Mavi Kalem: stok kritik eşiğin altında");
  await expect(list.nth(0)).toContainText("Stok 10, kritik eşik 20");
  await expect(list.nth(1)).toContainText("Tahmin tamamlandı");
  await page.screenshot({ path: "test-results/bildirimler.png" });
  await list.nth(0).click();
  await expect(page).toHaveURL(/\/forecasts\/.+/);
  await expect(bell()).toHaveAccessibleName("Bildirimler, 1 okunmamış");
  await bell().click();
  await page.getByRole("button", { name: "Tümünü okundu işaretle" }).click();
  await expect(page.getByText("Okunmamış:")).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(bell()).toHaveAccessibleName("Bildirimler");
});

test("sipariş formu PDF ve Excel olarak iner", async () => {
  await page.getByRole("link", { name: "Tahminler", exact: true }).click();
  await page.getByRole("button", { name: "Sipariş formu" }).click();
  const dialog = page.getByRole("dialog", { name: "Satın alma formu" });
  const pen = dialog.getByRole("checkbox", { name: /Mavi Kalem/ });
  await expect(pen).toBeChecked();
  // 900 stoklu defter acil değildir
  await expect(dialog.getByText("1 ürün seçili")).toBeVisible();

  const amount = dialog.getByLabel("Mavi Kalem: miktar (adet)");
  await amount.fill("0");
  await expect(dialog.getByRole("button", { name: "PDF indir" })).toBeDisabled();
  await amount.fill("120");
  await dialog.getByLabel("Tedarikçi (isteğe bağlı)").fill("Yılmaz Kırtasiye");

  await dialog.getByLabel("Para birimi").click();
  await page.getByRole("option", { name: "Euro (EUR)" }).click();
  await expect(page.getByRole("alertdialog")).toContainText("Tutarlar çevrilmez");
  await page.getByRole("button", { name: "Değiştir" }).click();
  await expect(page.getByText("Para birimi: Euro (EUR)")).toBeVisible();
  await page.screenshot({ path: "test-results/siparis.png" });

  for (const [button, type] of [
    ["PDF indir", "pdf"],
    ["Excel indir", "xlsx"],
  ] as const) {
    const [file] = await Promise.all([
      page.waitForEvent("download"),
      dialog.getByRole("button", { name: button }).click(),
    ]);
    expect(file.suggestedFilename()).toMatch(new RegExp(`^SF-\\d{8}-\\d{6}\\.${type}$`));
    const text = await readOrder(await file.path(), type);
    for (const part of ["Rehber Kırtasiye", "Yılmaz Kırtasiye", "Mavi Kalem", "EUR"]) {
      expect(text).toContain(part);
    }
    // 120 x 8,50
    expect(text).toContain(type === "pdf" ? "1.020,00" : "1020");
    expect(text).not.toContain("Çizgili Defter");
  }
  await page.keyboard.press("Escape");
});

test("tema seçimi hemen uygulanır ve yenilenince korunur", async () => {
  const background = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  const light = await background();
  await page.getByRole("radio", { name: "Koyu tema" }).check({ force: true });
  await expect(page.locator("html")).toHaveClass(/dark/);
  const dark = await background();
  expect(dark).not.toBe(light);
  // Sayfanın ilk çizimi de koyudur: sınıf gövdeden önce eklenir
  await page.addInitScript(() => {
    new MutationObserver((_, observer) => {
      if (!document.body) return;
      Reflect.set(window, "darkAtFirst", document.documentElement.classList.contains("dark"));
      observer.disconnect();
    }).observe(document, { childList: true, subtree: true });
  });
  await page.reload();
  expect(await page.evaluate(() => Reflect.get(window, "darkAtFirst"))).toBe(true);
  await page.goto("/inventory");
  await page.getByRole("button", { name: "Ürün ekle" }).click();
  await expect(page.getByLabel("Birim maliyet (EUR)")).toBeVisible();
  await page.screenshot({ path: "test-results/koyu-form.png" });
  await page.keyboard.press("Escape");
  await page.goto("/forecasts");
  await page.getByRole("link", { name: /Mavi Kalem/ }).click();
  await expect(page.getByTestId("stock-chart")).toBeVisible();
  await page.screenshot({ path: "test-results/koyu-tahmin.png", fullPage: true });

  await page.getByRole("radio", { name: "Sistemle aynı tema" }).check({ force: true });
  await expect(page.locator("html")).not.toHaveClass(/dark/);
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.emulateMedia({ colorScheme: "light" });
  await expect(page.locator("html")).not.toHaveClass(/dark/);
});

test("dar ekranda taşma yok, dokunma alanları yeterli", async () => {
  await page.setViewportSize({ width: 375, height: 667 });
  const problems = () =>
    page.evaluate(() => {
      const root = document.documentElement;
      const small = [
        ...document.querySelectorAll("button, a, summary, [cmdk-item], input:not([type=radio])"),
      ]
        .filter((element) => element.checkVisibility() && !element.closest("[data-sonner-toaster]"))
        .map((element) => element.closest("label") ?? element)
        .filter((element) => {
          const { width, height } = element.getBoundingClientRect();
          return width < 44 || height < 44;
        })
        .map((element) => element.outerHTML.slice(0, 120));
      return {
        small,
        overflow: root.scrollWidth - root.clientWidth,
        secondScrollbar: root.scrollHeight - root.clientHeight,
      };
    });
  const clean = { small: [], overflow: 0, secondScrollbar: 0 };

  await page.goto("/yukle");
  await page.getByLabel(/^Ürünler dosyası/).setInputFiles(csv("urunler.csv", PRODUCTS));
  await expect(page.getByRole("list", { name: "Hatalı satırlar" })).toBeVisible();
  await expect.poll(problems).toEqual(clean);
  await page.screenshot({ path: "test-results/mobil-yukle.png" });

  await page.goto("/forecasts");
  await page.getByRole("button", { name: "Ara", exact: true }).click();
  await expect(page.getByRole("option", { name: "Veri yükle" })).toBeVisible();
  await expect.poll(problems).toEqual(clean);
  await page.screenshot({ path: "test-results/mobil-palet.png" });
  await page.keyboard.press("Escape");

  await bell().click();
  await expect(page.getByRole("dialog", { name: "Bildirimler" })).toBeVisible();
  await expect.poll(problems).toEqual(clean);
  await page.keyboard.press("Escape");

  await page.getByRole("button", { name: "Sipariş formu" }).click();
  await expect(page.getByText("1 ürün seçili")).toBeVisible();
  await expect.poll(problems).toEqual(clean);
  await page.screenshot({ path: "test-results/mobil-siparis.png" });
  await page.keyboard.press("Escape");
  await page.setViewportSize({ width: 1280, height: 900 });
});

test("Analist yetkisi olmayan işleri görmez", async () => {
  await page.route("**/auth/me", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), role: "Analist" } });
  });
  await page.goto("/yukle");
  await expect(page.getByText("Bu sayfa için yetkiniz yok.")).toBeVisible();
  await expect(page.getByLabel(/dosyası/)).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Veri yükle" })).toHaveCount(0);
  await page.goto("/forecasts");
  await expect(page.getByTestId("urgent-list")).toBeVisible();
  await expect(page.getByRole("button", { name: "Sipariş formu" })).toHaveCount(0);

  await page.keyboard.press("Control+k");
  await expect(page.getByRole("option", { name: "Stok", exact: true })).toBeVisible();
  for (const name of ["Veri yükle", "Başlangıç rehberi", "Ürün ekle"]) {
    await expect(page.getByRole("option", { name })).toHaveCount(0);
  }
  await page.keyboard.type("mavi");
  await page.getByRole("option", { name: /Mavi Kalem/ }).click();
  await expect(page.getByRole("option", { name: "Tahmini gör" })).toBeVisible();
  await expect(page.getByRole("option", { name: "Stok hareketi gir" })).toHaveCount(0);
  await page.keyboard.press("Escape");

  await bell().click();
  await expect(page.getByRole("list", { name: "Bildirim listesi" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Tümünü okundu işaretle" })).toHaveCount(0);
  await page.unroute("**/auth/me");
  expect(errors).toEqual([]);
});
