"use client";

import Link from "next/link";
import { type ReactElement, useEffect, useRef, useState } from "react";
import { Field } from "@/components/ui/field";
import { publicApi, unwrap } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { AuthForm, text } from "./auth-form";

export function ResetConfirmForm(): ReactElement {
  const token = useRef<string | null>(null);
  const [done, setDone] = useState(false);

  useEffect(() => {
    // Bağlantıdaki anahtar tarayıcı geçmişinde ve adres çubuğunda kalmaz.
    const value = new URLSearchParams(window.location.hash.slice(1)).get("token");
    if (!value) return;
    token.current = value;
    window.history.replaceState(null, "", window.location.pathname);
  }, []);

  async function confirm(data: FormData): Promise<void> {
    const password = text(data, "new_password");
    if (password !== text(data, "repeat")) throw new ApiError(422, "Parolalar aynı değil.");
    if (!token.current) {
      throw new ApiError(400, "Bağlantı eksik. E-postadaki bağlantıyı yeniden açın.");
    }
    const body = { token: token.current, new_password: password };
    await unwrap(publicApi.POST("/auth/password-reset/confirm", { body }));
    setDone(true);
  }

  if (done) {
    return (
      <p role="status">
        Parolanız değişti.{" "}
        <Link href="/giris" className="font-medium underline underline-offset-4">
          Giriş yapın
        </Link>
      </p>
    );
  }
  return (
    <AuthForm submitLabel="Parolayı değiştir" onSubmit={confirm}>
      {(invalid) => (
        <>
          <Field
            label="Yeni parola"
            name="new_password"
            type="password"
            required
            minLength={12}
            maxLength={128}
            hint="En az 12 karakter"
            autoComplete="new-password"
            error={invalid("new_password")}
          />
          <Field
            label="Yeni parola (yeniden)"
            name="repeat"
            type="password"
            required
            autoComplete="new-password"
          />
        </>
      )}
    </AuthForm>
  );
}
