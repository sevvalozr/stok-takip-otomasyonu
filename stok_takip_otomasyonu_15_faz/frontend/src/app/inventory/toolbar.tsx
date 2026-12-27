"use client";

import { useQuery } from "@tanstack/react-query";
import { Plus, RefreshCw, Search } from "lucide-react";
import type { ReactElement } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { categoriesQuery, type ProductFilters } from "@/lib/products";

const ALL = "*";

interface ToolbarProps {
  filters: ProductFilters;
  onChange: (changes: Partial<ProductFilters>) => void;
  onReload: () => void;
  isReloading: boolean;
  onAdd: (() => void) | null;
}

export function Toolbar(props: ToolbarProps): ReactElement {
  const { filters, onChange, onReload, isReloading, onAdd } = props;
  const { data } = useQuery(categoriesQuery);
  const categories = (data?.items ?? []).flatMap((item) => item.category ?? []);

  return (
    <div className="grid gap-3 border-b px-4 py-3 md:px-6 md:py-4">
      <div className="flex items-center justify-between gap-2">
        <h1 className="font-semibold text-xl tracking-tight">Stok</h1>
        <div className="flex gap-2">
          <Button
            variant="outline"
            size="icon-lg"
            aria-label="Listeyi yenile"
            onClick={onReload}
            disabled={isReloading}
          >
            <RefreshCw aria-hidden className={isReloading ? "animate-spin" : undefined} />
          </Button>
          {onAdd && (
            <Button size="lg" onClick={onAdd}>
              <Plus aria-hidden />
              Ürün ekle
            </Button>
          )}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-2 md:flex">
        <div className="relative col-span-2 md:w-80">
          <Search
            aria-hidden
            className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            type="search"
            aria-label="Ürün ara"
            placeholder="Ad, SKU veya barkod"
            className="h-9 pl-9"
            maxLength={100}
            value={filters.search}
            onChange={(event) => onChange({ search: event.target.value, lowStock: false })}
            // Barkod okuyucu Enter ile bitirir: sonraki okutma bir öncekinin yerine yazılır.
            onKeyDown={(event) => event.key === "Enter" && event.currentTarget.select()}
          />
        </div>
        <Select
          value={filters.category ?? ALL}
          onValueChange={(value) => onChange({ category: value === ALL ? null : value })}
        >
          <SelectTrigger aria-label="Kategori" className="w-full data-[size=default]:h-9 md:w-48">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>Tüm kategoriler</SelectItem>
            {categories.map((category) => (
              <SelectItem key={category} value={category}>
                {category}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Button
          variant={filters.lowStock ? "default" : "outline"}
          size="lg"
          aria-pressed={filters.lowStock}
          onClick={() => onChange({ lowStock: !filters.lowStock, search: "" })}
        >
          Kritik stok
        </Button>
      </div>
    </div>
  );
}
