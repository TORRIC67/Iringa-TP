// "Install the app" support. Browsers that can install the site (Chrome / Edge / Samsung Internet) announce it with
// a `beforeinstallprompt` event, which has to be caught early and kept until the person taps our button.
// iPhone has no such event: there the only way is Share -> "Add to Home Screen", so we just explain it.
import { useEffect, useState } from "react";

let deferred = null;
const listeners = new Set();
const notify = () => listeners.forEach((f) => f());

if (typeof window !== "undefined") {
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault(); // we show our own button instead of the browser's banner
    deferred = e;
    notify();
  });
  window.addEventListener("appinstalled", () => { deferred = null; notify(); });
}

export function isStandalone() {
  return typeof window !== "undefined" && (window.matchMedia?.("(display-mode: standalone)").matches || window.navigator.standalone === true);
}

export function isIOS() {
  if (typeof navigator === "undefined") return false;
  return /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
}

export function usePwaInstall() {
  const [, tick] = useState(0);
  useEffect(() => {
    const f = () => tick((n) => n + 1);
    listeners.add(f);
    return () => listeners.delete(f);
  }, []);

  return {
    standalone: isStandalone(), // already running as an installed app
    ios: isIOS(),
    canPrompt: !!deferred,
    async install() {
      if (!deferred) return false;
      deferred.prompt();
      const choice = await deferred.userChoice;
      deferred = null; // a prompt can only be used once
      notify();
      return choice.outcome === "accepted";
    },
  };
}
