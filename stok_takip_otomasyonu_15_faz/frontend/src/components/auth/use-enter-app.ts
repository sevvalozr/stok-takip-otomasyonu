"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { refreshSession } from "@/lib/api/session";
import { returnPath } from "@/lib/return-path";
import { useSessionStatus } from "@/lib/use-session";

/** Giriş ve kayıt sayfalarında: oturum açıksa veya açılınca uygulamaya geçer. */
export function useEnterApp(): void {
  const router = useRouter();
  const status = useSessionStatus();

  useEffect(() => {
    // Hata önemsizdir: kullanıcı formla giriş yapabilir.
    if (status === "unknown") refreshSession().catch(() => undefined);
    if (status === "signed-in") {
      router.replace(returnPath(window.location.search, window.location.origin));
    }
  }, [status, router]);
}
