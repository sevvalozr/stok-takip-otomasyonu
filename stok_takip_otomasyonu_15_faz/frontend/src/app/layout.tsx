import type { Metadata, Viewport } from "next";
import { Geist } from "next/font/google";
import { connection } from "next/server";
import type { ReactElement, ReactNode } from "react";
import { Providers } from "@/components/providers";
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
  await connection();
  return (
    <html lang="tr" className={geist.variable}>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
