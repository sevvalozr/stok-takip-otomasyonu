"use client";

import { type LucideIcon, Monitor, Moon, Sun } from "lucide-react";
import type { ReactElement } from "react";
import { setTheme, type Theme, useTheme } from "@/lib/theme";

const THEMES: readonly { value: Theme; label: string; icon: LucideIcon }[] = [
  { value: "light", label: "Açık tema", icon: Sun },
  { value: "dark", label: "Koyu tema", icon: Moon },
  { value: "system", label: "Sistemle aynı tema", icon: Monitor },
];

export function ThemeSwitch({ name }: { name: string }): ReactElement {
  const theme = useTheme();
  return (
    <fieldset className="grid grid-cols-3 gap-1 rounded-lg bg-sidebar-accent p-1">
      <legend className="sr-only">Tema</legend>
      {THEMES.map(({ value, label, icon: Icon }) => (
        <label
          key={value}
          title={label}
          className="relative grid min-h-8 cursor-pointer place-items-center rounded-md has-checked:bg-background has-checked:shadow-sm has-focus-visible:ring-3 has-focus-visible:ring-ring/50 max-md:min-h-11"
        >
          <input
            type="radio"
            name={name}
            aria-label={label}
            className="sr-only"
            checked={theme === value}
            onChange={() => setTheme(value)}
          />
          <Icon aria-hidden className="size-4" />
        </label>
      ))}
    </fieldset>
  );
}
