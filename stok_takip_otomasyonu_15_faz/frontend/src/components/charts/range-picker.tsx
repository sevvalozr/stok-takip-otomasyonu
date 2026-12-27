"use client";

import type { ReactElement } from "react";
import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";
import { formatDay, formatShortDay } from "@/lib/dates";

export type Range = readonly [from: number, to: number];

const PRESETS = [30, 90] as const;
// Daha dar aralıkta çizgi okunmaz
const MIN_DAYS = 7;

export function aroundToday(todayIndex: number, days: number, last: number): Range {
  return [Math.max(0, todayIndex - days), Math.min(last, todayIndex + days)];
}

interface RangePickerProps {
  days: readonly string[];
  todayIndex: number;
  range: Range;
  onChange: (range: Range) => void;
}

/** İki grafiğin ortak tarih aralığı */
export function RangePicker({ days, todayIndex, range, onChange }: RangePickerProps): ReactElement {
  const last = days.length - 1;
  const options: { label: string; value: Range }[] = [
    ...PRESETS.map((count) => ({
      label: `±${count} gün`,
      value: aroundToday(todayIndex, count, last),
    })),
    { label: "Tümü", value: [0, last] },
  ];
  const text = (index: number): string => formatDay(days[index] ?? "");

  return (
    <fieldset className="grid gap-1">
      <legend className="sr-only">Tarih aralığı</legend>
      <div className="flex flex-wrap items-center gap-2">
        {options.map(({ label, value }) => {
          const selected = value[0] === range[0] && value[1] === range[1];
          return (
            <Button
              key={label}
              variant={selected ? "default" : "outline"}
              aria-pressed={selected}
              onClick={() => onChange(value)}
            >
              {label}
            </Button>
          );
        })}
        <span className="ml-auto text-muted-foreground text-sm tabular-nums" data-testid="range">
          {formatShortDay(days[range[0]] ?? "")} – {formatShortDay(days[range[1]] ?? "")}
        </span>
      </div>
      <div className="px-3">
        <Slider
          labels={["Başlangıç tarihi", "Bitiş tarihi"]}
          valueText={text}
          min={0}
          max={last}
          value={[...range]}
          onValueChange={([from = 0, to = last]) => {
            if (to - from >= Math.min(MIN_DAYS, last)) onChange([from, to]);
          }}
        />
      </div>
    </fieldset>
  );
}
