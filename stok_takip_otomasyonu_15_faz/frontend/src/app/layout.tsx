import type { Metadata, Viewport } from "next";
import { Geist } from "next/font/google";
import { headers } from "next/headers";
import type { ReactElement, ReactNode } from "react";
import { Providers } from "@/components/providers";
import { NONCE_HEADER } from "@/lib/config";
import { THEME_SCRIPT } from "@/lib/theme-script";
import "./globals.css";

interface RootLayoutProps {
  children: ReactNode;
}

const geist = Geist({ subsets: ["latin", "latin-ext"], variable: "--font-geist" });

export const metadata: Metadata = {
  title: { default: "Stok Takip", template: "%s | Stok Takip" },
  description: "Stok takip ve talep tahmin otomasyonu",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default async function RootLayout({
  children,
}: Readonly<RootLayoutProps>): Promise<ReactElement> {
  // CSP anahtarı her istekte değişir; sayfa önceden üretilemez.
  const nonce = (await headers()).get(NONCE_HEADER) ?? undefined;
  return (
    // Tema betiği sınıfı sayfa çizilmeden değiştirir; sunucunun ürettiğinden farklı olması beklenir
    <html lang="tr" className={geist.variable} suppressHydrationWarning>
      <head>
        <script
          nonce={nonce}
          suppressHydrationWarning
          // biome-ignore lint/security/noDangerouslySetInnerHtml: sabit metin, kullanıcı verisi içermez
          dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }}
        />
      </head>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
