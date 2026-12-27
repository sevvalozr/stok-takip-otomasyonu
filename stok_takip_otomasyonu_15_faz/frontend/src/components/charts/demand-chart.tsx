"use client";

import { memo, type ReactElement } from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatShortDay } from "@/lib/dates";
import type { DemandPoint } from "@/lib/forecasts";
import {
  AlertMark,
  AXIS,
  ChartFrame,
  formatAmount,
  MARGIN,
  type Series,
  TooltipCard,
} from "./chart-parts";

const DEMAND = "var(--chart-1)";
const SCENARIO = "var(--chart-2)";

interface DemandChartProps {
  /** Aynı dizi verildikçe grafik geçmişi yeniden hesaplamaz */
  points: DemandPoint[];
  today: string | null;
  unit: string;
  /** Senaryodaki talep çarpanı; 1 ise ayrı çizgi çizilmez */
  factor: number;
}

function describe(point: DemandPoint, unit: string, factor: number): ReactElement | null {
  const rows: [string, string][] = [];
  const add = (label: string, value: number): void => {
    rows.push([label, `${formatAmount(value)} ${unit}`]);
  };
  if (point.actual !== undefined) add("Satış", point.actual);
  if (point.expected !== undefined) add("Tahmin", point.expected);
  if (point.expected !== undefined && factor !== 1) add("Senaryo", point.expected * factor);
  if (point.interval) {
    rows.push(["%95 aralık", point.interval.map(formatAmount).join(" – ")]);
  }
  const note =
    point.usualLimit === undefined
      ? undefined
      : `Olağan dışı satış: önceki satışlara göre olağan üst sınır ${formatAmount(point.usualLimit)} ${unit}.`;
  return <TooltipCard day={point.day} rows={rows} note={note} />;
}

export const DemandChart = memo(function DemandChart(props: DemandChartProps): ReactElement {
  const { points, today, unit, factor } = props;
  const hasForecast = points.some((point) => point.expected !== undefined);
  const series: Series[] = [{ label: "Geçmiş satış", color: DEMAND, kind: "solid" }];
  if (hasForecast) {
    series.push(
      { label: "Tahmin", color: DEMAND, kind: "dashed" },
      { label: "%95 aralık", color: DEMAND, kind: "band" },
    );
    if (factor !== 1) series.push({ label: "Senaryo", color: SCENARIO, kind: "dashed" });
  }
  const marked = points.filter((point) => point.usualLimit !== undefined);
  if (marked.length > 0) {
    series.push({ label: "Olağan dışı gün", color: "", kind: "alert" });
  }

  return (
    <ChartFrame title={`Günlük satış (${unit})`} series={series}>
      <div className="h-64 md:h-72" data-testid="demand-chart">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={points} margin={MARGIN} syncId="forecast" syncMethod="value">
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="day" tickFormatter={formatShortDay} minTickGap={40} {...AXIS} />
            <YAxis width={44} tickFormatter={formatAmount} {...AXIS} />
            <Tooltip
              isAnimationActive={false}
              content={({ active, payload }) => {
                const point = payload[0]?.payload as DemandPoint | undefined;
                return active && point ? describe(point, unit, factor) : null;
              }}
            />
            <Area
              dataKey="interval"
              stroke="none"
              fill={DEMAND}
              fillOpacity={0.18}
              activeDot={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="actual"
              stroke={DEMAND}
              strokeWidth={2}
              isAnimationActive={false}
              dot={false}
            />
            <Line
              dataKey="expected"
              stroke={DEMAND}
              strokeWidth={2}
              strokeDasharray="6 4"
              dot={false}
              isAnimationActive={false}
            />
            {factor !== 1 && (
              <Line
                dataKey={({ expected }: DemandPoint) =>
                  expected === undefined ? undefined : expected * factor
                }
                stroke={SCENARIO}
                strokeWidth={2}
                strokeDasharray="6 4"
                dot={false}
                isAnimationActive={false}
              />
            )}
            {marked.map((point) => (
              <ReferenceDot
                key={point.day}
                x={point.day}
                y={point.actual}
                shape={({ cx = 0, cy = 0 }) => <AlertMark x={cx} y={cy - 9} />}
              />
            ))}
            {today && (
              <ReferenceLine
                x={today}
                stroke="var(--muted-foreground)"
                label={{ value: "Bugün", position: "top", fontSize: 12, fill: "var(--foreground)" }}
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </ChartFrame>
  );
});
