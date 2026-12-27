"use client";

import { type UseMutationResult, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, type Schemas, unwrap } from "./api/client";
import { download } from "./download";
import { onboardingQuery } from "./onboarding";
import { reloadProducts } from "./products";

export type ImportKind = Schemas["ImportKind"];
export type ImportReport = Schemas["ImportReportResponse"];

export const KINDS: Record<ImportKind, { title: string; noun: string; hint: string }> = {
  products: {
    title: "Ürünler",
    noun: "ürün",
    hint: "Aynı SKU varsa ürün güncellenir; boş hücreler değiştirilmez.",
  },
  sales: {
    title: "Geçmiş satışlar",
    noun: "satış",
    hint: "Stoğu değiştirmez, yalnızca tahmin için kullanılır. Ürünler önceden eklenmiş olmalı.",
  },
};

async function send(kind: ImportKind, file: File, dryRun: boolean): Promise<ImportReport> {
  return await unwrap(
    api.POST("/imports/{kind}", {
      params: { path: { kind }, query: { dry_run: dryRun } },
      // Şema dosyayı metin sayar; gövdeyi aşağıdaki işlev kurar
      body: { file: "" },
      bodySerializer: () => {
        const form = new FormData();
        form.append("file", file);
        return form;
      },
    }),
  );
}

/** Hiçbir şey kaydetmeden raporu getirir. */
export function usePreview(kind: ImportKind): UseMutationResult<ImportReport, Error, File> {
  return useMutation({ mutationFn: (file: File) => send(kind, file, true) });
}

export function useImport(kind: ImportKind): UseMutationResult<ImportReport, Error, File> {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => send(kind, file, false),
    onSuccess: (report) => {
      const parts = [
        `${report.created_count} ${KINDS[kind].noun} eklendi`,
        report.updated_count > 0 && `${report.updated_count} güncellendi`,
        report.error_count > 0 && `${report.error_count} hatalı satır atlandı`,
      ];
      toast.success(parts.filter(Boolean).join(", "));
    },
    onSettled: async () => {
      await Promise.all([
        reloadProducts(client),
        client.invalidateQueries({ queryKey: onboardingQuery.queryKey }),
      ]);
    },
  });
}

export async function downloadTemplate(kind: ImportKind, type: "xlsx" | "csv"): Promise<void> {
  const request = api.GET("/imports/templates/{kind}.{file_type}", {
    params: { path: { kind, file_type: type } },
    parseAs: "blob",
  });
  await download(request, `${kind}-sablon.${type}`);
}
