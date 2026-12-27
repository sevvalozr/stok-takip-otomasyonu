"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check } from "lucide-react";
import Link from "next/link";
import { type ReactElement, type ReactNode, useState } from "react";
import { toast } from "sonner";
import { ProductDialog } from "@/components/products/product-dialog";
import { Button } from "@/components/ui/button";
import { errorMessage } from "@/lib/api/errors";
import { onboardingQuery, type Progress } from "@/lib/onboarding";
import { reloadProducts } from "@/lib/products";
import { useForecastRun } from "@/lib/use-forecast-run";
import { EditorPage, PageFallback } from "./editor-page";
import { UploadPanel } from "./upload-panel";

function ProductStep(): ReactElement {
  const client = useQueryClient();
  const [adding, setAdding] = useState(false);
  return (
    <>
      <UploadPanel kind="products" />
      <div className="border-t pt-4">
        <Button variant="outline" size="lg" onClick={() => setAdding(true)}>
          Tek ürün ekle
        </Button>
      </div>
      {adding && (
        <ProductDialog
          product={null}
          canDelete={false}
          onClose={() => setAdding(false)}
          onCreated={(product) => {
            toast.success(`${product.name} eklendi`);
            void reloadProducts(client);
            void client.invalidateQueries({ queryKey: onboardingQuery.queryKey });
          }}
        />
      )}
    </>
  );
}

function ForecastStep(): ReactElement {
  const { start, isBusy, progress } = useForecastRun();
  return (
    <div className="grid justify-items-start gap-3">
      <p className="text-muted-foreground text-sm">
        Satışlarınız incelenir, 90 günlük talep ve sipariş önerileri hesaplanır.
      </p>
      {progress && (
        <div className="grid w-full gap-1">
          <p role="status" className="text-sm">
            {progress.text}
          </p>
          <progress
            aria-label="Tahmin ilerlemesi"
            className="h-2 w-full accent-primary"
            max={100}
            value={progress.percent}
          />
        </div>
      )}
      <Button size="lg" disabled={isBusy} onClick={start}>
        İlk tahmini başlat
      </Button>
    </div>
  );
}

interface StepProps {
  number: number;
  title: string;
  state: "done" | "current" | "waiting";
  children: ReactNode;
}

function Step({ number, title, state, children }: StepProps): ReactElement {
  return (
    <li aria-current={state === "current" ? "step" : undefined} className="rounded-xl border p-4">
      <h2 className="flex items-center gap-3 font-medium">
        <span
          aria-hidden
          data-state={state}
          className="grid size-7 shrink-0 place-items-center rounded-full border text-sm data-[state=current]:border-primary data-[state=done]:bg-primary data-[state=done]:text-primary-foreground"
        >
          {state === "done" ? <Check className="size-4" /> : number}
        </span>
        {title}
        {state === "done" && <span className="sr-only">: tamamlandı</span>}
      </h2>
      {state === "current" && <div className="mt-4 grid gap-4">{children}</div>}
    </li>
  );
}

function Steps({ progress }: { progress: Progress }): ReactElement {
  const done = [progress.hasProducts, progress.hasSales, progress.forecastProductId !== null];
  const current = done.indexOf(false);
  const state = (index: number): StepProps["state"] => {
    if (done[index]) return "done";
    return index === current ? "current" : "waiting";
  };
  return (
    <>
      <ol className="grid gap-3">
        <Step number={1} title="Ürünlerinizi ekleyin" state={state(0)}>
          <ProductStep />
        </Step>
        <Step number={2} title="Geçmiş satışlarınızı yükleyin" state={state(1)}>
          <UploadPanel kind="sales" />
        </Step>
        <Step number={3} title="İlk tahmininizi görün" state={state(2)}>
          <ForecastStep />
        </Step>
      </ol>
      {progress.forecastProductId && (
        <div className="grid justify-items-start gap-3">
          <p role="status">Hazırsınız: tahminleriniz ve sipariş önerileriniz oluştu.</p>
          <div className="flex flex-wrap gap-2">
            <Button asChild size="lg">
              <Link href={`/forecasts/${progress.forecastProductId}`}>İlk tahmini gör</Link>
            </Button>
            <Button asChild size="lg" variant="outline">
              <Link href="/forecasts">Sipariş önerileri</Link>
            </Button>
          </div>
        </div>
      )}
      {progress.hasProducts && !progress.forecastProductId && (
        <p className="text-muted-foreground text-sm">
          Daha fazla dosya için{" "}
          <Link href="/yukle" className="underline underline-offset-4">
            Veri yükle
          </Link>{" "}
          sayfasını kullanabilirsiniz.
        </p>
      )}
    </>
  );
}

export function Wizard(): ReactElement {
  const { data, error } = useQuery(onboardingQuery);
  return (
    <EditorPage
      title="Başlangıç rehberi"
      action={
        !data?.forecastProductId && (
          <Button asChild variant="ghost" size="lg">
            <Link href="/inventory">Şimdilik geç</Link>
          </Button>
        )
      }
    >
      {data && <Steps progress={data} />}
      {!data && (error ? <p role="alert">{errorMessage(error)}</p> : <PageFallback />)}
    </EditorPage>
  );
}
