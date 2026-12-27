"use client";

import { memo, type ReactElement } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatShortDay } from "@/lib/dates";
import { AXIS, ChartFrame, formatAmount, MARGIN, type Series, TooltipCard } from "./chart-parts";

const STOCK = "var(--chart-3)";

export interface StockPoint {
  day: string;
  /** Sipariş verilmezse gün sonunda kalan */
  stock?: number;
  /** Öneriye uyulursa gün sonunda kalan */
  ordered?: number;
}

interface StockChartProps {
  points: StockPoint[];
  stockoutDate: string | null;
  hasOrder: boolean;
  unit: string;
}

export const StockChart = memo(function StockChart(props: StockChartProps): ReactElement {
  const { points, stockoutDate, hasOrder, unit } = props;
  const series: Series[] = [
    { label: "Sipariş verilmezse", color: STOCK, kind: hasOrder ? "dashed" : "solid" },
  ];
  if (hasOrder) series.unshift({ label: "Öneriye uyulursa", color: STOCK, kind: "solid" });

  const nearEnd = points.findIndex((point) => point.day === stockoutDate) > points.length * 0.75;

  function describe(point: StockPoint): ReactElement | null {
    const rows: [string, string][] = [];
    if (point.ordered !== undefined) {
      rows.push(["Öneriye uyulursa", `${formatAmount(point.ordered)} ${unit}`]);
    }
    if (point.stock !== undefined) {
      rows.push(["Sipariş verilmezse", `${formatAmount(point.stock)} ${unit}`]);
    }
    return <TooltipCard day={point.day} rows={rows} />;
  }

  return (
    <ChartFrame title={`Bugünden sonra kalan stok (${unit})`} series={series}>
      <div className="h-52 md:h-60" data-testid="stock-chart">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={MARGIN} syncId="forecast" syncMethod="value">
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="day" tickFormatter={formatShortDay} minTickGap={40} {...AXIS} />
            <YAxis width={44} tickFormatter={formatAmount} {...AXIS} />
            <Tooltip
              isAnimationActive={false}
              content={({ active, payload }) => {
                const point = payload[0]?.payload as StockPoint | undefined;
                return active && point ? describe(point) : null;
              }}
            />
            {hasOrder && (
              <Line
                dataKey="ordered"
                stroke={STOCK}
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
            )}
            <Line
              dataKey="stock"
              stroke={STOCK}
              strokeWidth={2}
              strokeDasharray={hasOrder ? "6 4" : undefined}
              dot={false}
              isAnimationActive={false}
            />
            {stockoutDate && (
              <ReferenceDot
                x={stockoutDate}
                y={0}
                r={5}
                fill="var(--destructive)"
                stroke="var(--background)"
                strokeWidth={2}
                label={{
                  value: `Tükenir: ${formatShortDay(stockoutDate)}`,
                  // İnen çizginin üstüne binmesin; sağ kenara yakınsa sığmaz
                  position: nearEnd ? "top" : "right",
                  dy: nearEnd ? 0 : -12,
                  fontSize: 12,
                  fill: "var(--foreground)",
                }}
              />
            )}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </ChartFrame>
  );
});
