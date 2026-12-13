import { createRoot } from "react-dom/client";
import { EdgeBlurMarqueeHero } from "./components/ui/edge-blur-marquee-hero";
import notes from "../src/assets/chat-hero/writing-workspace.jpg?inline";
import desk from "./studio.jpg?inline";
import sheets from "../src/assets/chat-hero/spreadsheet-desk.jpg?inline";
import workspace from "./workspace.png?inline";

export function mountMarquee() {
  const mount = document.getElementById("marquee-art");
  if (!mount || new URLSearchParams(location.search).get("hero") === "orbit") return;
  mount.parentElement?.classList.add("marquee-trial");
  createRoot(mount).render(
    <EdgeBlurMarqueeHero
      images={[{ src: notes }, { src: workspace }, { src: sheets }, { src: desk }]}
      headline="" subheadline="" buttonText=""
      rows={3} speed={22} cardWidth={282} cardHeight={165} cardGap={18} rowGap={20}
      phoneCardWidth={165} phoneCardHeight={118} radius={4} background="#f5f3ec"
      curve={68} blur={10} smear={38} rainbow={22} wobble={8}
      backdrop={false} hoverPause={false} draggable={true}
    />
  );
}
