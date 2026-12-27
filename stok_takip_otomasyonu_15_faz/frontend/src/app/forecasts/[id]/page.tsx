import type { Metadata } from "next";
import type { ReactElement } from "react";
import { ProductForecast } from "./product-forecast";

export const metadata: Metadata = { title: "Ürün tahmini" };

export default async function ProductForecastPage({
  params,
}: Readonly<{ params: Promise<{ id: string }> }>): Promise<ReactElement> {
  return <ProductForecast id={(await params).id} />;
}
