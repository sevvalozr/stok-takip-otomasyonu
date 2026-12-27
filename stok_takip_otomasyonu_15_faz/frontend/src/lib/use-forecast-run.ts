"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, unwrap } from "./api/client";
import { errorMessage } from "./api/errors";
import { type ForecastTask, forecastsKey, isActive, taskQuery } from "./forecasts";
import { notificationsKey } from "./notifications";

// Bu kadar bekleyen görev için işçinin kapalı olabileceği söylenir
const WAIT_LIMIT = 10_000;

function progressText(task: ForecastTask | undefined): string {
  if (!task || task.status === "queued") {
    const waited = task ? Date.parse(task.updated_at) + WAIT_LIMIT < Date.now() : false;
    return waited ? "Sırada bekliyor; arka plan işçisi kapalı olabilir" : "Sırada bekliyor";
  }
  return `Tahmin hesaplanıyor: %${task.progress}`;
}

interface ForecastRun {
  start: () => void;
  isBusy: boolean;
  /** Yalnızca tahmin sürerken */
  progress: { text: string; percent: number } | null;
}

/** Tahmini başlatır, izler; bitince sonucu bildirir ve tahminleri yeniler. */
export function useForecastRun(): ForecastRun {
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
    void client.invalidateQueries({ queryKey: notificationsKey });
    if (task?.status === "completed") {
      toast.success("Tahminler güncellendi");
      void client.invalidateQueries({ queryKey: forecastsKey });
    } else {
      toast.error(task?.error ?? (error ? errorMessage(error) : "Tahmin tamamlanamadı."));
    }
  }, [client, error, task, taskId]);

  return {
    start: () => start.mutate(),
    isBusy: running || start.isPending,
    progress: running ? { text: progressText(task), percent: task?.progress ?? 0 } : null,
  };
}
