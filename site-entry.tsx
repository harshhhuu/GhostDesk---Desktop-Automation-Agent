import type Lenis from "lenis";
import { createRoot } from "react-dom/client";
import { GlassIconReveal } from "./components/ui/liquid-glass-logo-reveal";

import ghostdeskMark from "./brand/ghostdesk.svg?raw";


export function showSiteEntry(scrolling: Lenis) {
  const dialog = document.querySelector<HTMLDialogElement>("#site-entry");
  const mount = dialog?.querySelector<HTMLElement>("#entry-glass");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  if (!dialog || !mount || location.hash || motion.matches || !dialog.showModal) return;

  try {
    if (sessionStorage.getItem("ghostdesk-glass-entry-v3")) return;
    sessionStorage.setItem("ghostdesk-glass-entry-v3", "1");
  } catch {
    // Browsers can disable storage for local files.
  }

  const root = createRoot(mount);
  const enter = () => dialog.close();
  let leaving = false;
  let settleTimer: number;
  let exitTimer: number;
  const fade = () => {
    if (leaving || !dialog.open) return;
    leaving = true;
    dialog.classList.add("entry-leaving");
    exitTimer = window.setTimeout(enter, 1100);
  };
  const settle = () => { settleTimer = window.setTimeout(fade, 420); };
  // Keep entry available on devices that lose their graphics context mid-reveal.
  const watchdog = window.setTimeout(fade, 8500);
  dialog.addEventListener("transitionend", event => {
    if (leaving && event.target === dialog && event.propertyName === "opacity") enter();
  });
  dialog.addEventListener("cancel", event => {
    event.preventDefault();
    fade();
  });
  dialog.addEventListener("close", () => {
    clearTimeout(watchdog);
    clearTimeout(settleTimer);
    clearTimeout(exitTimer);
    window.removeEventListener("pagehide", enter);
    window.removeEventListener("hashchange", enter);
    motion.removeEventListener("change", enter);
    root.unmount();
    scrolling.start();
  }, { once: true });
  motion.addEventListener("change", enter);
  window.addEventListener("pagehide", enter);
  window.addEventListener("hashchange", enter);
  dialog.showModal();
  document.documentElement.classList.remove("entry-pending");
  scrolling.stop();
  root.render(
    <GlassIconReveal className="entry-renderer" logo={ghostdeskMark} label="GhostDesk logo"
      look="light" logoColor="#153daf" logoScale={0.6} finalScale={0.8}
      loop={false} tuning={{ startZoom: 2.3 }} onRevealComplete={settle} />
  );
}
