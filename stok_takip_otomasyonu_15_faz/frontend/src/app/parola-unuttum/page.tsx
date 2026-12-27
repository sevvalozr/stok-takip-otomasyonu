import type { Metadata } from "next";
import Link from "next/link";
import type { ReactElement } from "react";
import { AuthCard } from "@/components/auth/auth-card";
import { ResetRequestForm } from "@/components/auth/reset-request-form";

export const metadata: Metadata = { title: "Parola sıfırlama" };

export default function ForgotPasswordPage(): ReactElement {
  return (
    <AuthCard
      title="Parola sıfırlama"
      description="Size bir sıfırlama bağlantısı gönderelim."
      footer={
        <div className="flex justify-between gap-4 *:py-3 *:underline *:underline-offset-4">
          <Link href="/giris">Girişe dön</Link>
        </div>
      }
    >
      <ResetRequestForm />
    </AuthCard>
  );
}
