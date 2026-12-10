// Light / dark mode for the customer screens. Light is the DEFAULT for new sessions;
// a manual choice is remembered on this device (localStorage) across reloads.
import { useCallback, useEffect, useState } from "react";

const KEY = "cx-theme";

export function useTheme() {
  const [theme, setThemeState] = useState(() => {
    try { return localStorage.getItem(KEY) === "dark" ? "dark" : "light"; } catch { return "light"; }
  });
  useEffect(() => {
    try { localStorage.setItem(KEY, theme); } catch { /* storage blocked: the choice just won't be remembered */ }
  }, [theme]);
  const setTheme = useCallback((v) => setThemeState(v === "light" ? "light" : "dark"), []);
  const toggle = useCallback(() => setThemeState((t) => (t === "dark" ? "light" : "dark")), []);
  return { theme, setTheme, toggle };
}

// The page behind the full-screen themed area must match it, or overscroll flashes the old colour.
// `override` lets a single screen force an exact background colour (e.g. the customer login).
export function useBodyBackground(theme, override) {
  useEffect(() => {
    const color = override || (theme === "dark" ? "#020617" : "#EEF3F9");
    const prev = document.body.style.background;
    document.body.style.background = color;
    // the browser / installed-app status bar colour
    let meta = document.querySelector("meta[name='theme-color']");
    if (!meta) {
      meta = document.createElement("meta");
      meta.name = "theme-color";
      document.head.appendChild(meta);
    }
    const prevMeta = meta.getAttribute("content");
    meta.setAttribute("content", color);
    return () => {
      document.body.style.background = prev;
      if (prevMeta) meta.setAttribute("content", prevMeta);
    };
  }, [theme, override]);
}
