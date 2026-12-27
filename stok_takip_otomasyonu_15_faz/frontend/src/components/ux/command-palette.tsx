"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Command } from "cmdk";
import {
  type LucideIcon,
  Moon,
  Package,
  PackagePlus,
  Rocket,
  Sun,
  TrendingUp,
  Upload,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { type ReactElement, useState } from "react";
import { toast } from "sonner";
import { MovementDialog } from "@/components/products/movement-dialog";
import { ProductDialog } from "@/components/products/product-dialog";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { errorMessage } from "@/lib/api/errors";
import { type Product, quickSearchQuery, reloadProducts } from "@/lib/products";
import { formatQuantity } from "@/lib/quantity";
import { setTheme } from "@/lib/theme";
import { useDebounced } from "@/lib/use-debounced";
import { canEditStock, useMe } from "@/lib/use-session";

type View = { kind: "search" } | { kind: "product" | "move"; product: Product } | { kind: "add" };

interface Action {
  label: string;
  icon: LucideIcon;
  run: () => void;
  editorOnly?: boolean;
}

const ITEM =
  "flex min-h-11 cursor-pointer items-center gap-3 rounded-md px-3 text-sm data-[selected=true]:bg-accent";
const GROUP =
  "p-1 [&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-muted-foreground [&_[cmdk-group-heading]]:text-xs";

const fold = (text: string): string => text.toLocaleLowerCase("tr");

interface ActionGroupProps {
  heading: string;
  actions: readonly Action[];
}

function ActionGroup({ heading, actions }: ActionGroupProps): ReactElement | null {
  if (actions.length === 0) return null;
  return (
    <Command.Group heading={heading} className={GROUP}>
      {actions.map(({ label, icon: Icon, run }) => (
        <Command.Item key={label} value={label} onSelect={run} className={ITEM}>
          <Icon aria-hidden className="size-4 text-muted-foreground" />
          {label}
        </Command.Item>
      ))}
    </Command.Group>
  );
}

interface ProductGroupProps {
  text: string;
  onSelect: (product: Product) => void;
}

function ProductGroup({ text, onSelect }: ProductGroupProps): ReactElement | null {
  const search = useDebounced(text, 200);
  const { data, error, isEnabled } = useQuery(quickSearchQuery(search));
  // Yazılan ile aranan aynı değilse Enter eski sonucu seçerdi
  const settled = search === text;
  if (settled && !isEnabled) return null;
  if (error) return <p className="px-4 py-3 text-destructive text-sm">{errorMessage(error)}</p>;
  if (!settled || !data) return <p className="px-4 py-3 text-sm">Aranıyor…</p>;
  if (data.items.length === 0)
    return <p className="px-4 py-3 text-sm">Bu aramaya uyan ürün yok.</p>;
  return (
    <Command.Group heading="Ürünler" className={GROUP}>
      {data.items.map((product) => (
        <Command.Item
          key={product.id}
          value={product.id}
          onSelect={() => onSelect(product)}
          className={ITEM}
        >
          <span className="min-w-0 flex-1 py-1.5">
            <span className="block truncate">{product.name}</span>
            <span className="block truncate text-muted-foreground text-xs">{product.sku}</span>
          </span>
          <span className="shrink-0 text-muted-foreground text-xs">
            {formatQuantity(product.current_stock)} {product.unit}
          </span>
        </Command.Item>
      ))}
    </Command.Group>
  );
}

export function CommandPalette({ onClose }: { onClose: () => void }): ReactElement {
  const router = useRouter();
  const client = useQueryClient();
  const { data: me } = useMe();
  const [view, setView] = useState<View>({ kind: "search" });
  const [input, setInput] = useState("");
  const editable = canEditStock(me);
  const text = input.trim();

  if (view.kind === "move") {
    return <MovementDialog product={view.product} onClose={onClose} announce />;
  }
  if (view.kind === "add") {
    return (
      <ProductDialog
        product={null}
        canDelete={false}
        onClose={onClose}
        onCreated={(product) => {
          void reloadProducts(client);
          toast.success(`${product.name} eklendi`);
        }}
      />
    );
  }

  const show = (next: View) => {
    setInput("");
    setView(next);
  };
  const go = (href: string) => () => {
    onClose();
    router.push(href);
  };
  const theme = (value: "light" | "dark") => () => {
    setTheme(value);
    onClose();
  };
  const visible = (actions: readonly Action[]): Action[] =>
    actions.filter(
      (action) =>
        (editable || !action.editorOnly) &&
        (text === "" || fold(action.label).includes(fold(text))),
    );
  const pages = visible([
    { label: "Stok", icon: Package, run: go("/inventory") },
    { label: "Tahminler", icon: TrendingUp, run: go("/forecasts") },
    { label: "Veri yükle", icon: Upload, run: go("/yukle"), editorOnly: true },
    { label: "Başlangıç rehberi", icon: Rocket, run: go("/baslangic"), editorOnly: true },
  ]);
  const actions = visible([
    { label: "Ürün ekle", icon: PackagePlus, run: () => show({ kind: "add" }), editorOnly: true },
    { label: "Açık tema", icon: Sun, run: theme("light") },
    { label: "Koyu tema", icon: Moon, run: theme("dark") },
  ]);
  const product = view.kind === "product" ? view.product : null;

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent
        showCloseButton={false}
        className="top-4 max-h-[calc(100dvh-2rem)] translate-y-0 gap-0 overflow-hidden p-0 sm:top-[15vh] sm:max-w-lg"
      >
        <DialogTitle className="sr-only">Komut paleti</DialogTitle>
        <DialogDescription className="sr-only">
          Ürün arayın veya gitmek istediğiniz sayfayı yazın
        </DialogDescription>
        <Command shouldFilter={false} label="Komut paleti" loop>
          <Command.Input
            // Görünüm değişince odak kutuda kalır
            key={view.kind}
            autoFocus
            maxLength={100}
            value={input}
            onValueChange={setInput}
            placeholder={product ? `${product.name}: ne yapmak istersiniz?` : "Ürün veya sayfa ara"}
            onKeyDown={(event) => {
              if (product && event.key === "Backspace" && input === "") show({ kind: "search" });
            }}
            className="h-12 w-full border-b bg-transparent px-4 text-base outline-hidden placeholder:text-muted-foreground"
          />
          <Command.List className="max-h-[min(24rem,60dvh)] overflow-y-auto">
            {product ? (
              <ActionGroup
                heading={product.name}
                actions={visible([
                  {
                    label: "Stok hareketi gir",
                    icon: PackagePlus,
                    run: () => show({ kind: "move", product }),
                    editorOnly: true,
                  },
                  { label: "Tahmini gör", icon: TrendingUp, run: go(`/forecasts/${product.id}`) },
                ])}
              />
            ) : (
              <>
                <ActionGroup heading="Sayfalar" actions={pages} />
                <ActionGroup heading="İşlemler" actions={actions} />
                <ProductGroup
                  text={text}
                  onSelect={(selected) => show({ kind: "product", product: selected })}
                />
              </>
            )}
          </Command.List>
        </Command>
      </DialogContent>
    </Dialog>
  );
}
