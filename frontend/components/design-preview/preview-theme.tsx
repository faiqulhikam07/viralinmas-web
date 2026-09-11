"use client";

import { useEffect, useState } from "react";
import styles from "./preview-shell.module.css";

export type PreviewThemeMode = "system" | "light" | "dark";
export type PreviewResolvedTheme = "light" | "dark";

const THEME_KEY = "viralinmas-design-preview-theme";

function systemTheme(): PreviewResolvedTheme {
  if (typeof window === "undefined") {
    return "light";
  }

  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

export function usePreviewTheme() {
  const [mode, setMode] = useState<PreviewThemeMode>("system");
  const [resolvedTheme, setResolvedTheme] = useState<PreviewResolvedTheme>("light");

  useEffect(() => {
    const saved = window.localStorage.getItem(THEME_KEY);
    if (saved === "system" || saved === "light" || saved === "dark") {
      setMode(saved);
    }
  }, []);

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const updateTheme = () => {
      setResolvedTheme(mode === "system" ? (media.matches ? "dark" : "light") : mode);
    };

    updateTheme();
    media.addEventListener("change", updateTheme);
    return () => media.removeEventListener("change", updateTheme);
  }, [mode]);

  function selectMode(nextMode: PreviewThemeMode) {
    window.localStorage.setItem(THEME_KEY, nextMode);
    setMode(nextMode);
  }

  return { mode, resolvedTheme, setMode: selectMode, systemTheme };
}

export function PreviewThemeSwitcher({
  mode,
  setMode,
}: {
  mode: PreviewThemeMode;
  setMode: (mode: PreviewThemeMode) => void;
}) {
  return (
    <div className={styles.themeSwitcher} aria-label="Theme preview">
      {(["system", "light", "dark"] as PreviewThemeMode[]).map((option) => (
        <button
          className={mode === option ? styles.themeOptionActive : styles.themeOption}
          key={option}
          onClick={() => setMode(option)}
          type="button"
        >
          {option[0].toUpperCase() + option.slice(1)}
        </button>
      ))}
    </div>
  );
}
