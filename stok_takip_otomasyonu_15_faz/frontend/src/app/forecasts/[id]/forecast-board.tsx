"use client";

import { type ReactElement, useDeferredValue, useMemo, useState } from "react";
import { DemandChart } from "@/components/charts/demand-chart";
import { aroundToday, type Range, RangePicker } from "@/components/charts/range-picker";
import { StockChart, type StockPoint } from "@/components/charts/stock-chart";
import { addDays } from "@/lib/dates";
import {
  buildPoints,
  type Forecast,
  type ReorderInputs,
  type SalesDay,
  STOCK_DAYS,
  toBaseline,
} from "@/lib/forecasts";
import { NO_CHANGE, type Scenario, simulate } from "@/lib/scenario";
import { DataTable } from "./data-table";
import { ScenarioPanel } from "./scenario-panel";

interface ForecastBoardProps {
  history: readonly SalesDay[];
  forecast: Forecast | null;
  reorder: ReorderInputs | null;
  unit: string;
}

export function ForecastBoard(props: ForecastBoardProps): ReactElement {
  const { history, forecast, reorder, unit } = props;
  const today = reorder?.today ?? null;
  const points = useMemo(() => buildPoints(history, forecast, today), [history, forecast, today]);
  const baseline = useMemo(
    () => (forecast && reorder ? toBaseline(forecast, reorder) : null),
    [forecast, reorder],
  );
  const [scenario, setScenario] = useState<Scenario>(NO_CHANGE);
  // Sonuç metni hemen, grafik işlemci boşaldıkça güncellenir; sürgü takılmaz.
  const drawn = useDeferredValue(scenario);

  const last = points.length - 1;
  const found = points.findIndex((point) => point.day === today);
  const todayIndex = found < 0 ? last : found;
  const [chosen, setRange] = useState<Range | null>(null);
  const range = chosen && chosen[1] <= last ? chosen : aroundToday(todayIndex, 90, last);

  const visible = useMemo(() => points.slice(range[0], range[1] + 1), [points, range[0], range[1]]);
  const outcome = useMemo(
    () => (baseline ? simulate(baseline, drawn, STOCK_DAYS) : null),
    [baseline, drawn],
  );
  // Geçmiş günler alınmaz: sürgü oynarken yalnızca gelecek yeniden çizilir.
  const stockPoints = useMemo<StockPoint[]>(
    () =>
      points.slice(Math.max(range[0], todayIndex), range[1] + 1).map(({ day }, index) => {
        const offset = Math.max(range[0] - todayIndex, 0) + index;
        return {
          day,
          stock: outcome?.stock[offset],
          ordered: outcome?.delivery?.stock[offset],
        };
      }),
    [points, outcome, todayIndex, range[0], range[1]],
  );

  const days = useMemo(() => points.map((point) => point.day), [points]);
  const inView = (day: string | null): string | null =>
    day && day >= (visible[0]?.day ?? "") && day <= (visible.at(-1)?.day ?? "") ? day : null;
  const stockoutDate =
    today && outcome?.stockoutDay != null && outcome.stockoutDay < STOCK_DAYS
      ? addDays(today, outcome.stockoutDay)
      : null;

  return (
    <div className="grid items-start gap-6 p-4 md:p-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
      {baseline && reorder && (
        <div className="xl:order-last">
          <ScenarioPanel
            baseline={baseline}
            today={reorder.today}
            leadTimeIsDefault={reorder.lead_time_is_default}
            unit={unit}
            scenario={scenario}
            onChange={setScenario}
          />
        </div>
      )}
      <div className="grid min-w-0 gap-6">
        <RangePicker days={days} todayIndex={todayIndex} range={range} onChange={setRange} />
        <DemandChart
          points={visible}
          today={inView(today)}
          unit={unit}
          factor={1 + drawn.demandChange / 100}
        />
        {outcome && stockPoints.length > 1 && (
          <StockChart
            points={stockPoints}
            stockoutDate={inView(stockoutDate)}
            hasOrder={outcome.delivery !== null}
            unit={unit}
          />
        )}
        <DataTable points={visible} unit={unit} />
      </div>
    </div>
  );
}
