"use client";

import type { ReactElement } from "react";
import { Button } from "@/components/ui/button";
import { useForecastRun } from "@/lib/use-forecast-run";

export function RunForecast(): ReactElement {
  const { start, isBusy, progress } = useForecastRun();
  return (
    <div className="flex flex-wrap items-center gap-3">
      {progress && (
        <p role="status" className="text-muted-foreground text-sm">
          {progress.text}
        </p>
      )}
      <Button size="lg" disabled={isBusy} onClick={start}>
        Tahmini güncelle
      </Button>
    </div>
  );
}
