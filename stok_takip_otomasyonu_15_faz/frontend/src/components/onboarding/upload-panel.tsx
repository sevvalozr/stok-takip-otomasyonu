"use client";

import { useMutation } from "@tanstack/react-query";
import { type ReactElement, useId, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { errorMessage } from "@/lib/api/errors";
import { downloadTemplate, type ImportKind, KINDS, useImport, usePreview } from "@/lib/imports";
import { ImportReport } from "./import-report";

/** Dosya seçilince önizleme gelir; kullanıcı onaylamadan hiçbir şey kaydedilmez. */
export function UploadPanel({ kind }: { kind: ImportKind }): ReactElement {
  const id = useId();
  const { title, hint, noun } = KINDS[kind];
  const [file, setFile] = useState<File | null>(null);
  const [round, setRound] = useState(0);
  const preview = usePreview(kind);
  const save = useImport(kind);
  const template = useMutation({
    mutationFn: (type: "xlsx" | "csv") => downloadTemplate(kind, type),
    onError: (error) => toast.error(errorMessage(error)),
  });

  function choose(next: File | null): void {
    setFile(next);
    preview.reset();
    save.reset();
    if (next) preview.mutate(next);
  }
  function clear(): void {
    choose(null);
    setRound(round + 1);
  }

  const report = preview.data;
  const count = report ? report.created_count + report.updated_count : 0;
  const error = save.error ?? preview.error;
  return (
    <div className="grid gap-4">
      <p className="text-muted-foreground text-sm">{hint}</p>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span>Boş şablon:</span>
        <Button variant="outline" onClick={() => template.mutate("xlsx")}>
          Excel
        </Button>
        <Button variant="outline" onClick={() => template.mutate("csv")}>
          CSV
        </Button>
      </div>
      <div className="grid gap-2">
        <Label htmlFor={id}>{title} dosyası (Excel veya CSV, en fazla 50 MB)</Label>
        <Input
          // Kaydettikten sonra aynı dosya yeniden seçilebilsin
          key={round}
          id={id}
          type="file"
          accept=".xlsx,.csv"
          className="h-auto cursor-pointer py-2 file:mr-3 file:cursor-pointer"
          disabled={preview.isPending || save.isPending}
          onChange={(event) => choose(event.target.files?.[0] ?? null)}
        />
      </div>
      {preview.isPending && <p role="status">Dosya inceleniyor, henüz bir şey kaydedilmiyor…</p>}
      {report && <ImportReport report={report} />}
      {error && (
        <p role="alert" className="rounded-lg bg-destructive/10 px-3 py-2 text-destructive text-sm">
          {errorMessage(error)}
        </p>
      )}
      {file && report && count === 0 && (
        <p role="status" className="text-sm">
          Kaydedilecek yeni satır yok. Dosyayı düzeltip yeniden seçin.
        </p>
      )}
      {file && report && count > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="lg"
            disabled={save.isPending}
            onClick={() => save.mutate(file, { onSuccess: clear })}
          >
            {save.isPending ? "Kaydediliyor…" : `${count.toLocaleString("tr-TR")} ${noun} kaydet`}
          </Button>
          <Button variant="outline" size="lg" disabled={save.isPending} onClick={clear}>
            Vazgeç
          </Button>
          {report.error_count > 0 && (
            <p className="text-muted-foreground text-sm">Hatalı satırlar atlanır.</p>
          )}
        </div>
      )}
    </div>
  );
}
