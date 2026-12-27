import { unwrap } from "./api/client";

type FileRequest = Promise<{ data?: Blob; error?: unknown; response: Response }>;

/** Dosyayı oturum anahtarıyla ister ve tarayıcıya kaydettirir. */
export async function download(request: FileRequest, fallbackName: string): Promise<void> {
  const blob = await unwrap(request);
  const header = (await request).response.headers.get("Content-Disposition");
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = header?.match(/filename="([^"]+)"/)?.[1] ?? fallbackName;
  link.click();
  // Firefox ve Safari indirmeyi tıklamadan sonra başlatır
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
