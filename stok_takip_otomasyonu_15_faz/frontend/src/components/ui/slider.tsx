"use client";

import { cn } from "cn";
import { Slider as SliderPrimitive } from "radix-ui";
import type { ReactElement } from "react";

interface SliderProps {
  /** Tutamaç başına bir ad; ekran okuyucu bunu okur */
  labels: readonly string[];
  value: number[];
  valueText?: (value: number) => string;
  onValueChange: (value: number[]) => void;
  min: number;
  max: number;
  step?: number;
  className?: string;
}

export function Slider({
  labels,
  value,
  valueText,
  className,
  ...props
}: SliderProps): ReactElement {
  return (
    <SliderPrimitive.Root
      data-slot="slider"
      value={value}
      className={cn("relative flex h-11 w-full touch-none select-none items-center", className)}
      {...props}
    >
      <SliderPrimitive.Track className="relative h-1.5 grow overflow-hidden rounded-full bg-input/50">
        <SliderPrimitive.Range className="absolute h-full bg-primary" />
      </SliderPrimitive.Track>
      {labels.map((label, index) => (
        <SliderPrimitive.Thumb
          key={label}
          data-slot="slider-thumb"
          aria-label={label}
          aria-valuetext={valueText?.(value[index] ?? 0)}
          className="relative block size-5 shrink-0 cursor-grab rounded-full border-2 border-primary bg-white ring-ring/50 after:absolute after:-inset-3 hover:ring-3 focus-visible:outline-hidden focus-visible:ring-3 active:cursor-grabbing active:ring-3"
        />
      ))}
    </SliderPrimitive.Root>
  );
}
