"use client";

import { QueryClientProvider } from "@tanstack/react-query";
import { type ReactElement, type ReactNode, useEffect, useState } from "react";
import { Toaster } from "sonner";
import { getStatus, subscribe } from "@/lib/api/session";
import { createQueryClient } from "@/lib/query";
import { useTheme } from "@/lib/theme";

export function Providers({ children }: Readonly<{ children: ReactNode }>): ReactElement {
  const [client] = useState(createQueryClient);

  // Çıkıştan sonra önceki kullanıcının verileri bellekte kalmaz.
  useEffect(
    () =>
      subscribe(() => {
        if (getStatus() === "signed-out") client.clear();
      }),
    [client],
  );

  return (
    <QueryClientProvider client={client}>
      {children}
      <Toaster
        theme={useTheme()}
        position="top-center"
        richColors
        closeButton
        containerAriaLabel="Bildirimler"
      />
    </QueryClientProvider>
  );
}
