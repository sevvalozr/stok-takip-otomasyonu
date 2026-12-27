import type { Metadata } from "next";
import type { ReactElement } from "react";
import { EditorPage } from "@/components/onboarding/editor-page";
import { UploadPanel } from "@/components/onboarding/upload-panel";

export const metadata: Metadata = { title: "Veri yükle" };

export default function UploadPage(): ReactElement {
  return (
    <EditorPage title="Veri yükle">
      <section className="grid gap-3 rounded-xl border p-4">
        <h2 className="font-medium">Ürünler</h2>
        <UploadPanel kind="products" />
      </section>
      <section className="grid gap-3 rounded-xl border p-4">
        <h2 className="font-medium">Geçmiş satışlar</h2>
        <UploadPanel kind="sales" />
      </section>
    </EditorPage>
  );
}
