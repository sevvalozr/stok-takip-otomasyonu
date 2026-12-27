import type { ReactElement } from "react";
import { Badge } from "@/components/ui/badge";
import type { Forecast } from "@/lib/forecasts";

function describe({ accuracy_30: accuracy, low_confidence }: Forecast): [string, string] {
  if (accuracy !== null) {
    return [
      `30 günlük isabet: %${Math.round(accuracy * 100)}`,
      "Modelin görmediği son dönemde, aylık toplam satış tahmininin gerçeğe yakınlığı.",
    ];
  }
  if (low_confidence) {
    return ["Yeterli geçmiş yok", "Bu tahmin henüz sınanamadı; dikkatli kullanın."];
  }
  return ["İsabet ölçülmedi", "Tahmini güncelleyince hesaplanır."];
}

export function AccuracyBadge({ forecast }: { forecast: Forecast }): ReactElement {
  const [label, description] = describe(forecast);
  return (
    <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-muted-foreground text-xs">
      <Badge variant={forecast.accuracy_30 === null ? "outline" : "secondary"}>{label}</Badge>
      {description}
    </p>
  );
}
