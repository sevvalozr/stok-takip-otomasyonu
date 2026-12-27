import type { Metadata } from "next";
import type { ReactElement } from "react";
import { InventoryView } from "./inventory-view";

export const metadata: Metadata = { title: "Stok" };

export default function InventoryPage(): ReactElement {
  return <InventoryView />;
}
