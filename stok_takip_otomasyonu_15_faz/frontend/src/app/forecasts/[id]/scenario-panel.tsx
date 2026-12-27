"use client";

import { type ReactElement, type ReactNode, useMemo } from "react";
import { formatAmount } from "@/components/charts/chart-parts";
import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";
import { addDays, formatDay } from "@/lib/dates";
import { type Baseline, NO_CHANGE, type Outcome, type Scenario, simulate } from "@/lib/scenario";

const MAX_KNOWN_DAYS = 3650;

interface ScenarioPanelProps {
  baseline: Baseline;
  today: string;
  leadTimeIsDefault: boolean;
  unit: string;
  scenario: Scenario;
  onChange: (scenario: Scenario) => void;
}

const demandText = (change: number): string =>
  change === 0 ? "Değişmez" : `%${Math.abs(change)} ${change > 0 ? "artar" : "azalır"}`;
const delayText = (days: number): string => (days === 0 ? "Gecikme yok" : `${days} gün gecikir`);

function dateText(today: string, day: number | null, none: string): string {
  if (day === null) return none;
  if (day > MAX_KNOWN_DAYS) return "10 yıldan sonra";
  return day === 0 ? "Bugün" : formatDay(addDays(today, day));
}

interface ResultProps {
  label: string;
  value: string;
  children?: ReactNode;
  testId: string;
}

function Result({ label, value, children, testId }: ResultProps): ReactElement {
  return (
    <div className="border-t pt-3" data-testid={testId}>
      <dt className="text-muted-foreground text-sm">{label}</dt>
      <dd className="font-semibold text-lg tabular-nums">{value}</dd>
      {children && <dd className="text-muted-foreground text-sm">{children}</dd>}
    </div>
  );
}

function deliveryText(delivery: Outcome["delivery"]): string {
  if (!delivery) return "90 gün içinde sipariş gerekmiyor";
  return delivery.emptyDays === 0
    ? "Stoksuz gün olmaz"
    : `${delivery.emptyDays} gün stoksuz kalırsınız`;
}

export function ScenarioPanel(props: ScenarioPanelProps): ReactElement {
  const { baseline, today, leadTimeIsDefault, unit, scenario, onChange } = props;
  const outcome = useMemo(() => simulate(baseline, scenario, 0), [baseline, scenario]);
  const normal = useMemo(() => simulate(baseline, NO_CHANGE, 0), [baseline]);
  const changed = scenario.demandChange !== 0 || scenario.delayDays !== 0;
  const { order } = baseline;
  const forecastEnd = baseline.daily.length - baseline.elapsedDays;
  const none = "Tükenmesi beklenmiyor";
  const compare = (day: number | null, usual: number | null, text: string): string | undefined =>
    day === usual ? undefined : `Normalde: ${dateText(today, usual, text)}`;

  return (
    <section aria-labelledby="scenario" className="grid gap-4 rounded-xl border p-4">
      <div className="flex min-h-8 items-center justify-between gap-2">
        <h2 id="scenario" className="font-medium">
          Şöyle olsa ne olur?
        </h2>
        {changed && (
          <Button variant="outline" onClick={() => onChange(NO_CHANGE)}>
            Sıfırla
          </Button>
        )}
      </div>
      <div>
        <p className="flex justify-between text-sm">
          Talep <span className="font-medium">{demandText(scenario.demandChange)}</span>
        </p>
        <Slider
          labels={["Talep değişimi"]}
          valueText={demandText}
          min={-50}
          max={100}
          step={5}
          value={[scenario.demandChange]}
          onValueChange={([demandChange = 0]) => onChange({ ...scenario, demandChange })}
        />
        <p className="flex justify-between text-sm">
          Tedarik <span className="font-medium">{delayText(scenario.delayDays)}</span>
        </p>
        <Slider
          labels={["Tedarik gecikmesi"]}
          valueText={delayText}
          min={0}
          max={30}
          value={[scenario.delayDays]}
          onValueChange={([delayDays = 0]) => onChange({ ...scenario, delayDays })}
        />
      </div>
      <dl className="grid gap-3" aria-live="polite">
        <Result
          testId="stockout"
          label="Sipariş verilmezse stok biter"
          value={dateText(today, outcome.stockoutDay, none)}
        >
          {compare(outcome.stockoutDay, normal.stockoutDay, none)}
        </Result>
        <Result testId="delivery" label="Öneriye uyulursa" value={deliveryText(outcome.delivery)}>
          {order && outcome.delivery && (
            <>
              Sipariş: {dateText(today, order.inDays, "")}, {formatAmount(order.quantity)} {unit}.
              Mal gelişi: {dateText(today, outcome.delivery.arrivalDay, "")}.
            </>
          )}
        </Result>
        <Result
          testId="latest-order"
          label="En geç sipariş tarihi"
          value={dateText(today, outcome.latestOrderDay, "Gerekmiyor")}
        >
          {compare(outcome.latestOrderDay, normal.latestOrderDay, "gerekmiyor")}
        </Result>
      </dl>
      <p className="text-muted-foreground text-xs">
        Teslim süresi {baseline.leadTimeDays} gün{leadTimeIsDefault && " (firma varsayılanı)"},
        emniyet stoğu {formatAmount(baseline.safetyStock)} {unit}. Yoldaki siparişler hesaba
        katılmaz; grafik yalnızca ilk siparişi gösterir.
        {(outcome.stockoutDay ?? 0) >= forecastEnd &&
          " Tükenme tarihi tahmin süresini aştığı için ortalama satış hızıyla hesaplandı."}
      </p>
    </section>
  );
}
