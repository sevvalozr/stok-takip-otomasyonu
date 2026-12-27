"use client";

import { type ReactElement, useState } from "react";
import { Field } from "@/components/ui/field";
import { publicApi, unwrap } from "@/lib/api/client";
import { signIn } from "@/lib/api/session";
import { START_PATH } from "@/lib/return-path";
import { toSlug } from "@/lib/slug";
import { AuthForm, text } from "./auth-form";
import { useEnterApp } from "./use-enter-app";

async function register(data: FormData): Promise<void> {
  const body = {
    company_name: text(data, "company_name"),
    company_slug: text(data, "company_slug"),
    email: text(data, "email"),
    password: text(data, "password"),
  };
  signIn((await unwrap(publicApi.POST("/auth/register", { body }))).access_token);
}

export function RegisterForm(): ReactElement {
  useEnterApp(START_PATH);
  const [name, setName] = useState("");
  const [slug, setSlug] = useState<string | null>(null);
  return (
    <AuthForm submitLabel="Firmayı kaydet" onSubmit={register}>
      {(invalid) => (
        <>
          <Field
            label="Firma adı"
            name="company_name"
            required
            minLength={2}
            maxLength={200}
            autoComplete="organization"
            value={name}
            onChange={(event) => setName(event.target.value)}
            error={invalid("company_name")}
          />
          <Field
            label="Firma kodu"
            name="company_slug"
            required
            minLength={3}
            maxLength={63}
            pattern="[a-z0-9]+(-[a-z0-9]+)*"
            title="Küçük harf, rakam ve tire"
            hint="Giriş yaparken bu kodu yazacaksınız."
            autoCapitalize="none"
            value={slug ?? toSlug(name)}
            onChange={(event) => setSlug(event.target.value)}
            error={invalid("company_slug")}
          />
          <Field
            label="E-posta"
            name="email"
            type="email"
            required
            autoComplete="username"
            error={invalid("email")}
          />
          <Field
            label="Parola"
            name="password"
            type="password"
            required
            minLength={12}
            maxLength={128}
            hint="En az 12 karakter"
            autoComplete="new-password"
            error={invalid("password")}
          />
        </>
      )}
    </AuthForm>
  );
}
