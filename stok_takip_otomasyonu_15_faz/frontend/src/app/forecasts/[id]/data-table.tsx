"use client";

import { type ReactElement, useState } from "react";
import { formatAmount } from "@/components/charts/chart-parts";
import { formatDay } from "@/lib/dates";
import type { DemandPoint } from "@/lib/forecasts";

const HEADERS = ["Gün", "Satış", "Tahmin", "%95 aralık"];
const amount = (value: number | undefined): string =>
  value === undefined ? "" : formatAmount(value);

/** Grafiğin okunabilir karşılığı; satırlar yalnızca açılınca çizilir. */
export function DataTable(props: { points: readonly DemandPoint[]; unit: string }): ReactElement {
  const [open, setOpen] = useState(false);
  return (
    <details onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="flex min-h-11 cursor-pointer items-center text-sm underline underline-offset-4">
        Sayıları tablo olarak göster
      </summary>
      {open && (
        <div className="max-h-96 overflow-auto rounded-lg border">
          <table className="w-full text-sm tabular-nums">
            <caption className="sr-only">Günlük satış ve tahmin ({props.unit})</caption>
            <thead className="sticky top-0 bg-muted text-left">
              <tr>
                {HEADERS.map((header) => (
                  <th key={header} scope="col" className="px-3 py-2 font-medium">
                    {header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {props.points.map((point) => (
                <tr key={point.day} className="border-t">
                  <td className="px-3 py-1.5">{formatDay(point.day)}</td>
                  <td className="px-3 py-1.5">
                    {amount(point.actual)}
                    {point.usualLimit !== undefined && " (olağan dışı)"}
                  </td>
                  <td className="px-3 py-1.5">{amount(point.expected)}</td>
                  <td className="px-3 py-1.5">{point.interval?.map(formatAmount).join(" – ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </details>
  );
}
