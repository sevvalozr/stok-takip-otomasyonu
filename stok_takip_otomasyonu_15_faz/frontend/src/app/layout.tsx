import type { Metadata } from "next";
import type { ReactElement, ReactNode } from "react";

interface RootLayoutProps {
  children: ReactNode;
}

export const metadata: Metadata = {
  title: "Stok Takip Otomasyonu",
  description: "Stok takip ve talep tahmin otomasyonu",
};

export default function RootLayout({ children }: Readonly<RootLayoutProps>): ReactElement {
  return (
    <html lang="tr">
      <body>{children}</body>
    </html>
  );
}
