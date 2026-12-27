import { QueryClient } from "@tanstack/react-query";
import { ApiError } from "./api/errors";

const MAX_RETRIES = 2;

function isTemporary(error: Error): boolean {
  return !(error instanceof ApiError) || error.status === 0 || error.status >= 500;
}

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        refetchOnWindowFocus: false,
        retry: (count, error) => count < MAX_RETRIES && isTemporary(error),
      },
      // Yanıtı gelmeyen kayıt işlenmiş olabilir; yinelenirse iki kez sayılır.
      mutations: { retry: false, networkMode: "always" },
    },
  });
}
