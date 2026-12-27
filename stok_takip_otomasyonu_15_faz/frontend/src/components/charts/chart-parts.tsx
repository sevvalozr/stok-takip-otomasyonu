import type { ReactElement, ReactNode } from "react";
import { formatDay } from "@/lib/dates";

export const AXIS = {
  tickLine: false,
  axisLine: false,
  tick: { fill: "var(--muted-foreground)", fontSize: 12 },
} as const;
export const MARGIN = { top: 20, right: 12, bottom: 0, left: 0 } as const;

const numbers = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 1 });
export const formatAmount = (value: number): string => numbers.format(value);

export interface Series {
  label: string;
  color: string;
  kind: "solid" | "dashed" | "band" | "alert";
}

function Swatch({ color, kind }: Series): ReactElement {
  return (
    <svg width="20" height="12" aria-hidden className="shrink-0">
      {kind === "band" && <rect width="20" height="12" rx="2" fill={color} opacity="0.2" />}
      {kind === "alert" && <AlertMark x={10} y={6} />}
      {(kind === "solid" || kind === "dashed") && (
        <line
          x2="20"
          y1="6"
          y2="6"
          stroke={color}
          strokeWidth="2"
          strokeDasharray={kind === "dashed" ? "5 3" : undefined}
        />
      )}
    </svg>
  );
}

/** Olağan dışı gün işareti: renkten bağımsız olarak biçimiyle de ayrılır. */
export function AlertMark({ x, y }: { x: number; y: number }): ReactElement {
  return (
    <g transform={`translate(${x} ${y})`} data-testid="anomaly">
      <path
        d="M0 -7 L7 6 L-7 6 Z"
        fill="var(--destructive)"
        stroke="var(--background)"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
      <path
        d="M0 -2.5 V1.5 M0 3.4 V3.6"
        stroke="var(--background)"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </g>
  );
}

export function Legend({ series }: { series: readonly Series[] }): ReactElement {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-muted-foreground text-xs">
      {series.map((item) => (
        <li key={item.label} className="flex items-center gap-1.5">
          <Swatch {...item} />
          {item.label}
        </li>
      ))}
    </ul>
  );
}

interface TooltipCardProps {
  day: string;
  rows: readonly (readonly [label: string, value: string])[];
  note?: string;
}

export function TooltipCard({ day, rows, note }: TooltipCardProps): ReactElement | null {
  if (rows.length === 0) return null;
  return (
    <div className="max-w-64 rounded-lg border bg-popover px-3 py-2 text-xs shadow-md">
      <p className="mb-1 font-medium">{formatDay(day)}</p>
      <dl className="grid grid-cols-[auto_auto] gap-x-4 gap-y-0.5">
        {rows.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="text-right font-medium tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      {note && <p className="mt-1.5 text-destructive">{note}</p>}
    </div>
  );
}

interface ChartFrameProps {
  title: string;
  series: readonly Series[];
  children: ReactNode;
}

export function ChartFrame({ title, series, children }: ChartFrameProps): ReactElement {
  return (
    <figure className="grid min-w-0 gap-2">
      <figcaption className="grid gap-1">
        <h2 className="font-medium">{title}</h2>
        <Legend series={series} />
      </figcaption>
      {children}
    </figure>
  );
}
