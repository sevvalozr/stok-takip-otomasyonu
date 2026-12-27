"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type ReactElement, useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { api, unwrap } from "@/lib/api/client";
import { errorMessage } from "@/lib/api/errors";
import { type ForecastTask, forecastsKey, isActive, taskQuery } from "@/lib/forecasts";

// Bu kadar bekleyen görev için işçinin kapalı olabileceği söylenir
const WAIT_LIMIT = 10_000;

function progressText(task: ForecastTask | undefined): string {
  if (!task || task.status === "queued") {
    const waited = task ? Date.parse(task.updated_at) + WAIT_LIMIT < Date.now() : false;
    return waited ? "Sırada bekliyor; arka plan işçisi kapalı olabilir" : "Sırada bekliyor";
  }
  return `Tahmin hesaplanıyor: %${task.progress}`;
}

export function RunForecast(): ReactElement {
  const client = useQueryClient();
  const [taskId, setTaskId] = useState<string | null>(null);
  const start = useMutation({
    // Süren bir tahmin varsa sunucu yenisini başlatmaz, onu döndürür.
    mutationFn: () => unwrap(api.POST("/forecasts/run")),
    onSuccess: (task) => setTaskId(task.task_id),
    onError: (error) => toast.error(errorMessage(error)),
  });
  const { data: task, error } = useQuery(taskQuery(taskId));
  const running = taskId !== null && isActive(task) && !error;

  useEffect(() => {
    if (!taskId || (isActive(task) && !error)) return;
    setTaskId(null);
    if (task?.status === "completed") {
      toast.success("Tahminler güncellendi");
      void client.invalidateQueries({ queryKey: forecastsKey });
    } else {
      toast.error(task?.error ?? (error ? errorMessage(error) : "Tahmin tamamlanamadı."));
    }
  }, [client, error, task, taskId]);

  return (
    <div className="flex flex-wrap items-center gap-3">
      {running && (
        <p role="status" className="text-muted-foreground text-sm">
          {progressText(task)}
        </p>
      )}
      <Button size="lg" disabled={running || start.isPending} onClick={() => start.mutate()}>
        Tahmini güncelle
      </Button>
    </div>
  );
}
