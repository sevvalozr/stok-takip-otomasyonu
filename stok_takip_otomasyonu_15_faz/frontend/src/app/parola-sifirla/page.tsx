import type { Metadata } from "next";
import Link from "next/link";
import type { ReactElement } from "react";
import { AuthCard } from "@/components/auth/auth-card";
import { ResetConfirmForm } from "@/components/auth/reset-confirm-form";

export const metadata: Metadata = { title: "Yeni parola" };

export default function ResetPasswordPage(): ReactElement {
  return (
    <AuthCard
      title="Yeni parola"
      description="Hesabınız için yeni bir parola belirleyin."
      footer={
        <div className="flex justify-between gap-4 *:py-3 *:underline *:underline-offset-4">
          <Link href="/giris">Girişe dön</Link>
        </div>
      }
    >
      <ResetConfirmForm />
    </AuthCard>
  );
}
