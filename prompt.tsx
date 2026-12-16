import { showSiteEntry } from "./site-entry";
import { mountMarquee } from "./marquee";
import Lenis from "lenis";
import "lenis/dist/lenis.css";
import { createRoot } from "react-dom/client";
import GlyphMoundVoiceInput from "./components/ui/glyph-mound-voice-input";
import "./prompt.css";

const scrolling = new Lenis({
  autoRaf: true,
  lerp: 0.18,
  wheelMultiplier: 1.05,
  smoothWheel: true,
  respectReducedMotion: true,
});

// Keep a single scroll owner for in-page links. Native fragment navigation would
// jump to the destination before Lenis finishes its first animation frame.
document.addEventListener("click", event => {
  if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
  const link = event.target instanceof Element ? event.target.closest<HTMLAnchorElement>('a[href^="#"]') : null;
  const target = link && document.getElementById(link.hash.slice(1));
  if (!target || !link) return;
  event.preventDefault();
  scrolling.resize();
  if (location.hash !== link.hash) history.pushState(null, "", link.hash);
  const distance = Math.abs(target.getBoundingClientRect().top);
  scrolling.scrollTo(target, {
    duration: Math.min(1.05, 0.36 + distance / 4200),
    easing: t => t * t * (3 - 2 * t),
    onComplete: () => {
      if (!target.hasAttribute("tabindex")) target.tabIndex = -1;
      target.focus({ preventScroll: true });
    }
  });
});
window.addEventListener("popstate", () => {
  scrolling.stop();
  scrolling.start();
});

showSiteEntry(scrolling);
mountMarquee();

const mount = document.getElementById("prompt-animation");
if (mount) {
  const root = createRoot(mount);
  function showPrompt() {
    const phrase = document.getElementById("prompt")?.textContent;
    if (!phrase) return;
    root.render(
      <GlyphMoundVoiceInput key={phrase} phrase={phrase} height={150}
        placeholder="Play the sample prompt" listeningLabel="Playing sample..." />
    );
  }
  showPrompt();
  document.addEventListener("workflow-selected", showPrompt);
}
