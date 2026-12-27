import type { Metadata } from "next";
import type { ReactElement } from "react";
import { ForecastsView } from "./forecasts-view";

export const metadata: Metadata = { title: "Tahminler" };

export default function ForecastsPage(): ReactElement {
  return <ForecastsView />;
}
