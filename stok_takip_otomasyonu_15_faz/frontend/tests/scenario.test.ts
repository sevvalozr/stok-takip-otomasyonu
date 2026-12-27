import { describe, expect, test } from "vitest";
import { addDays, daysBetween, formatDay } from "@/lib/dates";
import { type Baseline, simulate } from "@/lib/scenario";
import cases from "./scenario-cases.json";

// Günde 10 adet satılan, 7 günde gelen ürün; sipariş 21. gün verilir
const BASELINE: Baseline = {
  stock: 300,
  daily: Array.from({ length: 90 }, () => 10),
  elapsedDays: 0,
  leadTimeDays: 7,
  safetyStock: 20,
  order: { inDays: 21, quantity: 300 },
};
const run = (demandChange: number, delayDays: number, changes: Partial<Baseline> = {}) =>
  simulate({ ...BASELINE, ...changes }, { demandChange, delayDays }, 90);

test("backend ile aynı sonuç", () => {
  expect(cases.length).toBeGreaterThan(100);
  for (const item of cases) {
    const outcome = simulate(
      {
        stock: item.stock,
        daily: Array.from({ length: 90 }, (_, day) => item.week[day % 7] ?? 0),
        elapsedDays: item.elapsed_days,
        leadTimeDays: item.lead_time_days,
        safetyStock: item.safety_stock,
        order: null,
      },
      { demandChange: item.demand_change, delayDays: item.delay_days },
      1,
    );
    const latest = outcome.latestOrderDay;
    expect({
      stockout: outcome.stockoutDay,
      order: latest !== null && latest <= 90 ? latest : null,
    }).toEqual({ stockout: item.stockout_day, order: item.order_day });
  }
});

describe("elle hesaplanan örnekler", () => {
  test("değişiklik yokken mal emniyet stoğu bitmeden gelir", () => {
    const { stockoutDay, latestOrderDay, delivery, stock } = run(0, 0);
    expect([stockoutDay, latestOrderDay]).toEqual([29, 21]);
    expect([stock[0], stock[28], stock[29], stock[89]]).toEqual([290, 10, 0, 0]);
    expect([delivery?.arrivalDay, delivery?.emptyDays]).toEqual([28, 0]);
    // 28. gün başında 20 kalmıştı; 300 gelir, o gün 10 satılır
    expect([delivery?.stock[27], delivery?.stock[28]]).toEqual([20, 310]);
  });

  test("talep %25 artarsa", () => {
    // 300 / 12,5 = 24 gün; mal 28. gün gelir
    const { stockoutDay, latestOrderDay, delivery } = run(25, 0);
    expect([stockoutDay, latestOrderDay]).toEqual([23, 16]);
    expect([delivery?.emptyDays, delivery?.stock[27], delivery?.stock[28]]).toEqual([4, 0, 287.5]);
  });

  test("gecikme tükenme gününü değiştirmez, stoksuz gün doğurur", () => {
    const { stockoutDay, latestOrderDay, delivery } = run(0, 5);
    expect([stockoutDay, latestOrderDay]).toEqual([29, 16]);
    expect([delivery?.arrivalDay, delivery?.emptyDays]).toEqual([33, 3]);
  });

  test("stok yok, talep yok, tahmin sonrası", () => {
    expect(run(0, 0, { stock: 0 }).stockoutDay).toBe(0);
    const idle = run(50, 0, { daily: [0, 0] });
    expect([idle.stockoutDay, idle.latestOrderDay, idle.delivery?.emptyDays]).toEqual([
      null,
      null,
      0,
    ]);
    expect(run(0, 0, { stock: 2000 }).stockoutDay).toBe(199);
    // Tahminin tamamı geçmişte kalmış: stok ortalama hızla azalır
    const stale = run(0, 0, { elapsedDays: 120 });
    expect([stale.stock[0], stale.stock[9], stale.delivery?.stock[28]]).toEqual([290, 200, 310]);
  });
});

test("talep arttıkça tükenme tarihi ileri gitmez", () => {
  const days = Array.from({ length: 151 }, (_, step) => run(step - 50, 0).stockoutDay ?? 0);
  expect(days).toEqual(days.toSorted((a, b) => b - a));
});

test("tarihler", () => {
  expect(addDays("2026-12-30", 3)).toBe("2027-01-02");
  // Yaz saati değişen ülkelerde de gün kaymaz
  expect(daysBetween("2026-03-01", "2026-11-01")).toBe(245);
  expect(formatDay("2026-01-14")).toBe("14 Ocak 2026");
});
