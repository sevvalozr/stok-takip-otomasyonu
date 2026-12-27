interface ValidationIssue {
  loc: (string | number)[];
}

const GENERIC = "Beklenmeyen bir hata oluştu. Lütfen yeniden deneyin.";

/** `status` 0 ise sunucuya ulaşılamamıştır; isteğin işlenip işlenmediği bilinmez. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly fields: readonly string[] = [],
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function networkError(): ApiError {
  return new ApiError(0, "Sunucuya ulaşılamıyor. Bağlantınızı kontrol edin.");
}

function isIssue(value: unknown): value is ValidationIssue {
  return typeof value === "object" && value !== null && Array.isArray(Reflect.get(value, "loc"));
}

export function toApiError(status: number, body: unknown): ApiError {
  const detail: unknown =
    typeof body === "object" && body !== null ? Reflect.get(body, "detail") : undefined;
  if (typeof detail === "string") return new ApiError(status, detail);
  if (Array.isArray(detail)) {
    // Sunucunun alan mesajları İngilizcedir; yalnızca hangi alanın hatalı olduğu kullanılır.
    const fields = detail.filter(isIssue).map((issue) => String(issue.loc.at(-1)));
    return new ApiError(status, "Bazı alanlar geçersiz. Lütfen kontrol edin.", fields);
  }
  return new ApiError(status, GENERIC);
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC;
}
