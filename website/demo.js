const workflows = {
  invoices: ["Extract these invoice totals.", "Three sample invoices are ready. Check the supplier, invoice number and amount fields.", "The sample export contains three rows, one per invoice.", "Preview export"],
  certificates: ["Prepare attendance certificates.", "Match the Name column in the attendance sheet to the recipient field in the certificate template.", "The sample batch contains personalized certificates for two attendees.", "Preview batch"],
  forms: ["Replay this registration form.", "Review the mapping from Name, Email and Department to the recorded form fields.", "Two example rows are mapped and ready for review before submission.", "Preview mapping"],
  reading: ["What does this paper conclude?", "Ask mode reads the attached paper. In this example, a study compares two methods of taking notes.", "The sample answer separates the finding from its limitation.", "Read sample answer"],
  mail: ["Draft invitations for the workshop.", "Match the recipient and first-name columns to the invitation template. Review the sample draft.", "The first invitation is personalized and ready for review.", "Preview invitation"],
  handoff: ["What needs a decision before launch?", "Ask mode reads the sample project brief and identifies owners, deadlines and unresolved decisions.", "The sample handoff highlights one decision for the project lead.", "Preview handoff"]
};
const samples = {
  invoices: "DEMO-003: printed total INR 999.00. Subtotal plus tax INR 236.00. Difference INR 763.00.",
  certificates: "Certificate of completion · Maya Shah · Data Workshop",
  forms: "Maya Shah → Name   /   MCA → Department",
  reading: "The handwritten group recalled more concepts after one week. The study covers one class, so the result may vary in other courses.",
  mail: "Hi Maya, we've reserved your place at Friday's data workshop. Please bring your laptop.",
  handoff: "Priya owns the release checklist. The support rota still needs an owner before Friday's handoff."
};
let selected = "invoices";
let complete = false;
const buttons = document.querySelectorAll("[data-flow]");
function render(animate = false) {
  const [prompt, review, result, action] = workflows[selected];
  document.querySelector("#prompt").textContent = prompt;
  document.querySelector("#detail").textContent = complete ? result : review;
  document.querySelector("#stage").textContent = complete ? "SAMPLE RESULT" : "REVIEW";
  document.querySelector("#next").textContent = complete ? "Replay demo" : action;
  const sample = document.querySelector("#sample");
  sample.hidden = !complete;
  sample.textContent = samples[selected];
  if (animate && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const updated = complete ? [sample] : [document.querySelector("#prompt"), document.querySelector("#detail")];
    updated.forEach((element, index) => {
      element.getAnimations().forEach(animation => animation.cancel());
      element.animate(
        [{ opacity: 0.35, transform: "translateY(7px)" }, { opacity: 1, transform: "none" }],
        { duration: 260, delay: index * 45, easing: "ease-out", fill: "backwards" }
      );
    });
  }
  buttons.forEach(button => button.setAttribute("aria-pressed", String(button.dataset.flow === selected)));
}
function selectWorkflow(flow) {
  selected = flow;
  complete = false;
  render(true);
  document.dispatchEvent(new Event("workflow-selected"));
}
buttons.forEach(button => button.addEventListener("click", () => selectWorkflow(button.dataset.flow)));
document.querySelector("#next").addEventListener("click", () => { complete = !complete; render(true); });
render();

// Play each paper or screenshot entrance once, when it can actually be seen.
if ("IntersectionObserver" in window) {
  const orbit = document.querySelector(".orbit-exhibit");
  if (orbit) {
    new IntersectionObserver(([entry]) => {
      orbit.classList.toggle("offscreen", !entry.isIntersecting);
    }).observe(orbit);
  }
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) {
        entry.target.classList.add("in-view");
        observer.unobserve(entry.target);
      }
    }
  }, { threshold: 0.18 });
  document.querySelectorAll(".invoice-sheet, .screen-grid figure").forEach(element => observer.observe(element));
}
