import type { Metadata } from "next";
import Link from "next/link";
import type { ReactElement } from "react";
import { AuthCard } from "@/components/auth/auth-card";
import { LoginForm } from "@/components/auth/login-form";

export const metadata: Metadata = { title: "Giriş yap" };

export default function LoginPage(): ReactElement {
  return (
    <AuthCard
      title="Giriş yap"
      description="Firma kodunuz ve hesabınızla girin."
      footer={
        <div className="flex justify-between gap-4 *:py-3 *:underline *:underline-offset-4">
          <Link href="/kayit">Yeni firma kaydı</Link>
          <Link href="/parola-unuttum">Parolamı unuttum</Link>
        </div>
      }
    >
      <LoginForm />
    </AuthCard>
  );
}
