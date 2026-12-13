// DOM adaptation of Kevin Girelli's Spotlight from the 21st.dev registry.
// https://21st.dev/@kevingirelli/components/spotlight
// MIT license included in spotlight.LICENSE.txt.
for (const card of document.querySelectorAll("[data-spotlight]")) {
  let frame = 0;
  card.addEventListener("pointermove", ({ pointerType, clientX, clientY }) => {
    if (pointerType === "touch" || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      const bounds = card.getBoundingClientRect();
      card.style.setProperty("--spotlight-x", (clientX - bounds.left) + "px");
      card.style.setProperty("--spotlight-y", (clientY - bounds.top) + "px");
    });
  });
}
