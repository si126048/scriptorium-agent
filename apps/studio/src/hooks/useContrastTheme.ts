import { useCallback, useEffect, useState } from "react";

export type ContrastTheme = "gallery" | "obsidian";

const STORAGE_KEY = "scriptorium.contrastTheme";

function readInitialTheme(): ContrastTheme {
  if (typeof window === "undefined") return "gallery";
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    return saved === "obsidian" ? "obsidian" : "gallery";
  } catch {
    return "gallery";
  }
}

function prefersReducedMotion(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function playCurtainWipe(next: ContrastTheme) {
  if (typeof document === "undefined" || prefersReducedMotion()) return;
  const overlay = document.createElement("div");
  overlay.className = "ag-curtain-wipe";
  overlay.dataset.target = next;
  overlay.setAttribute("aria-hidden", "true");
  document.body.appendChild(overlay);
  window.setTimeout(() => overlay.remove(), 340);
}

/** Shared Gallery Light ⇄ Obsidian Ink theme hook with reduced-motion-safe curtain wipe. */
export function useContrastTheme() {
  const [theme, setTheme] = useState<ContrastTheme>(readInitialTheme);

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.dataset.theme = theme;
    }
    try {
      window.localStorage.setItem(STORAGE_KEY, theme);
    } catch {
      // Ignore storage errors in restricted environments.
    }
  }, [theme]);

  // Keep multiple mounted toggles synchronized across views.
  useEffect(() => {
    const onThemeEvent = (event: Event) => {
      const next = (event as CustomEvent<ContrastTheme>).detail;
      if (next === "gallery" || next === "obsidian") {
        setTheme(next);
      }
    };
    window.addEventListener("scriptorium:theme-change", onThemeEvent);
    return () => window.removeEventListener("scriptorium:theme-change", onThemeEvent);
  }, []);

  const toggle = useCallback(() => {
    const next: ContrastTheme = theme === "gallery" ? "obsidian" : "gallery";
    playCurtainWipe(next);
    // Flip theme slightly after wipe starts so the curtain masks the cut cleanly.
    const apply = () => {
      document.documentElement.dataset.theme = next;
      setTheme(next);
      window.dispatchEvent(new CustomEvent("scriptorium:theme-change", { detail: next }));
    };
    if (prefersReducedMotion()) {
      apply();
    } else {
      window.setTimeout(apply, 110);
    }
  }, [theme]);

  return { theme, toggle };
}
