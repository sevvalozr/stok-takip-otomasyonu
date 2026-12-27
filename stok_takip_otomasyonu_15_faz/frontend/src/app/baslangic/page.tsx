import type { Metadata } from "next";
import type { ReactElement } from "react";
import { Wizard } from "@/components/onboarding/wizard";

export const metadata: Metadata = { title: "Başlangıç rehberi" };

export default function StartPage(): ReactElement {
  return <Wizard />;
}
