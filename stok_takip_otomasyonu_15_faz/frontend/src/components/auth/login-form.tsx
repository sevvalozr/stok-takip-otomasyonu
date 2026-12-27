"use client";

import type { ReactElement } from "react";
import { Field } from "@/components/ui/field";
import { publicApi, unwrap } from "@/lib/api/client";
import { signIn } from "@/lib/api/session";
import { AuthForm, text } from "./auth-form";
import { useEnterApp } from "./use-enter-app";

async function login(data: FormData): Promise<void> {
  const body = {
    company_slug: text(data, "company_slug").trim().toLowerCase(),
    email: text(data, "email"),
    password: text(data, "password"),
  };
  signIn((await unwrap(publicApi.POST("/auth/login", { body }))).access_token);
}

export function LoginForm(): ReactElement {
  useEnterApp();
  return (
    <AuthForm submitLabel="Giriş yap" onSubmit={login}>
      {(invalid) => (
        <>
          <Field
            label="Firma kodu"
            name="company_slug"
            required
            autoComplete="organization"
            autoCapitalize="none"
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
            autoComplete="current-password"
          />
        </>
      )}
    </AuthForm>
  );
}
