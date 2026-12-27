/**
 * "Şöyle olsa ne olur?" hesabı. Kuralları backend'deki `services/reorder.py` ile aynıdır;
 * `tests/scenario-cases.json` iki tarafta da sınanır. Günler bugünden itibaren sayılır (0: bugün).
 */

export interface Baseline {
  stock: number;
  /** Günlük beklenen talep; tahminin tamamı */
  daily: readonly number[];
  /** Tahminin bugüne kadar geçmiş gün sayısı */
  elapsedDays: number;
  leadTimeDays: number;
  safetyStock: number;
  /** Önerilen sipariş; 90 gün içinde gerekmiyorsa yoktur */
  order: { inDays: number; quantity: number } | null;
}

export interface Scenario {
  /** Talep değişimi, yüzde */
  demandChange: number;
  delayDays: number;
}

export interface Outcome {
  /** Sipariş verilmezse stoğun biteceği gün; talep yoksa boştur */
  stockoutDay: number | null;
  /** Emniyet stoğuna dokunmadan sipariş verilebilecek son gün */
  latestOrderDay: number | null;
  delivery: {
    arrivalDay: number;
    /** Mal gelene kadar stoğun tamamen boş kaldığı gün sayısı */
    emptyDays: number;
    /** Gün sonlarındaki stok */
    stock: number[];
  } | null;
  /** Sipariş verilmezse gün sonlarındaki stok */
  stock: number[];
}

export const NO_CHANGE: Scenario = { demandChange: 0, delayDays: 0 };

/** Bugünden itibaren birikimli talep; tahmin bitince ortalama hızla sürer. */
class Demand {
  private readonly rate: number;
  private readonly total: number[] = [0];

  constructor(daily: readonly number[], elapsedDays: number) {
    this.rate = daily.length ? daily.reduce((sum, amount) => sum + amount, 0) / daily.length : 0;
    let sum = 0;
    for (const amount of daily.slice(elapsedDays)) {
      sum += amount;
      this.total.push(sum);
    }
  }

  private get known(): number {
    return this.total.length - 1;
  }

  until(days: number): number {
    const extra = Math.max(0, days - this.known) * this.rate;
    return (this.total[Math.min(days, this.known)] ?? 0) + extra;
  }

  /** Birikimli talebin `amount` değerine ulaştığı ilk gün sayısı */
  daysToReach(amount: number): number | null {
    if (amount <= 0) return 0;
    const day = this.total.findIndex((total) => total >= amount);
    if (day >= 0) return day;
    if (this.rate <= 0) return null;
    return this.known + Math.ceil((amount - this.until(this.known)) / this.rate);
  }
}

export function simulate(baseline: Baseline, scenario: Scenario, horizon: number): Outcome {
  const factor = 1 + scenario.demandChange / 100;
  const demand = new Demand(
    baseline.daily.map((amount) => amount * factor),
    baseline.elapsedDays,
  );
  const lead = baseline.leadTimeDays + scenario.delayDays;
  const days = Array.from({ length: horizon }, (_, day) => day);
  const left = (day: number): number => Math.max(0, baseline.stock - demand.until(day + 1));

  const reach = demand.daysToReach(baseline.stock);
  const orderReach = demand.daysToReach(baseline.stock - baseline.safetyStock);
  const stockoutDay = reach === null ? null : Math.max(0, reach - 1);

  let delivery: Outcome["delivery"] = null;
  if (baseline.order) {
    // Sipariş normal plandaki gün ve miktarda verilir; senaryo planın dayanıklılığını gösterir.
    const { inDays, quantity } = baseline.order;
    const arrivalDay = inDays + lead;
    // Stoksuz günlerin talebi karşılanmaz; gelen maldan düşülmez.
    const atArrival = Math.max(0, baseline.stock - demand.until(arrivalDay)) + quantity;
    delivery = {
      arrivalDay,
      emptyDays: reach === null ? 0 : Math.max(0, arrivalDay - reach),
      stock: days.map((day) =>
        day < arrivalDay
          ? left(day)
          : Math.max(0, atArrival - (demand.until(day + 1) - demand.until(arrivalDay))),
      ),
    };
  }
  return {
    stockoutDay,
    latestOrderDay: orderReach === null ? null : Math.max(0, orderReach - lead),
    delivery,
    stock: days.map(left),
  };
}
