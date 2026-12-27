export const STORAGE_KEY = "tema";

/** Sayfa çizilmeden önce satır içi betik olarak da çalışır; dışarıdan hiçbir şey kullanamaz. */
export function applyTheme(key: string): void {
  let stored: string | null = null;
  try {
    stored = localStorage.getItem(key);
  } catch {
    // Depolama kapalı
  }
  const dark =
    stored === "dark" || (stored !== "light" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
  document.documentElement.style.colorScheme = dark ? "dark" : "light";
}

export const THEME_SCRIPT = `(${applyTheme})(${JSON.stringify(STORAGE_KEY)})`;
