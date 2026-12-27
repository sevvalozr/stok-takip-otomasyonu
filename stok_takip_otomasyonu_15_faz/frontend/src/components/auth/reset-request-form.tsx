"use client";

import { type ReactElement, useState } from "react";
import { Field } from "@/components/ui/field";
import { publicApi, unwrap } from "@/lib/api/client";
import { AuthForm, text } from "./auth-form";

export function ResetRequestForm(): ReactElement {
  const [message, setMessage] = useState<string | null>(null);

  async function request(data: FormData): Promise<void> {
    const body = {
      company_slug: text(data, "company_slug").trim().toLowerCase(),
      email: text(data, "email"),
    };
    setMessage((await unwrap(publicApi.POST("/auth/password-reset/request", { body }))).message);
  }

  if (message) return <p role="status">{message}</p>;
  return (
    <AuthForm submitLabel="Bağlantı gönder" onSubmit={request}>
      {(invalid) => (
        <>
          <Field label="Firma kodu" name="company_slug" required autoCapitalize="none" />
          <Field
            label="E-posta"
            name="email"
            type="email"
            required
            autoComplete="username"
            error={invalid("email")}
          />
        </>
      )}
    </AuthForm>
  );
}
