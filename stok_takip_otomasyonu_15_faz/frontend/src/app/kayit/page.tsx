import type { Metadata } from "next";
import Link from "next/link";
import type { ReactElement } from "react";
import { AuthCard } from "@/components/auth/auth-card";
import { RegisterForm } from "@/components/auth/register-form";

export const metadata: Metadata = { title: "Yeni firma" };

export default function RegisterPage(): ReactElement {
  return (
    <AuthCard
      title="Yeni firma"
      description="Firmanızı ve yönetici hesabınızı oluşturun."
      footer={
        <div className="flex justify-between gap-4 *:py-3 *:underline *:underline-offset-4">
          <Link href="/giris">Hesabım var</Link>
        </div>
      }
    >
      <RegisterForm />
    </AuthCard>
  );
}
