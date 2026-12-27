"use client";

import { useSyncExternalStore } from "react";
import { applyTheme, STORAGE_KEY } from "./theme-script";

export type Theme = "system" | "light" | "dark";

const listeners = new Set<() => void>();

function read(): Theme {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored === "light" || stored === "dark" ? stored : "system";
  } catch {
    return "system";
  }
}

function refresh(): void {
  applyTheme(STORAGE_KEY);
  for (const listener of listeners) listener();
}

export function setTheme(theme: Theme): void {
  try {
    if (theme === "system") localStorage.removeItem(STORAGE_KEY);
    else localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // Depolama kapalıysa sistem teması kullanılır
  }
  refresh();
}

/** Sistem teması veya başka sekmedeki seçim değişince sayfa da değişir. */
function subscribe(listener: () => void): () => void {
  const media = matchMedia("(prefers-color-scheme: dark)");
  if (listeners.size === 0) {
    media.addEventListener("change", refresh);
    window.addEventListener("storage", refresh);
  }
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0) {
      media.removeEventListener("change", refresh);
      window.removeEventListener("storage", refresh);
    }
  };
}

export function useTheme(): Theme {
  return useSyncExternalStore(subscribe, read, () => "system");
}
