import LockIcon from "@hugeicons/core-free-icons/LockIcon";
import PowerIcon from "@hugeicons/core-free-icons/PowerIcon";

function drawIcon(target: SVGSVGElement, icon: typeof PowerIcon) {
  for (const [tag, attributes] of icon) {
    const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [name, value] of Object.entries(attributes)) {
      if (name === "key") continue;
      const attribute = name.replace(/[A-Z]/g, letter => "-" + letter.toLowerCase());
      element.setAttribute(attribute, String(value));
    }
    target.append(element);
  }
}

// Each marker in the sample article is a fixed prediction for one display mode.
// No article text is inspected or classified.
function rangesFor(articlePart: Element, selector: string): Highlight {
  const ranges = new Highlight();
  for (const span of articlePart.querySelectorAll(selector)) {
    ranges.add(new StaticRange({
      startContainer: span, startOffset: 0,
      endContainer: span, endOffset: span.childNodes.length,
    }));
  }
  return ranges;
}

const examples = ["claude", "gpt", "gemini", "unknown"].map(family => {
  const figure = document.querySelector('figure[data-family="' + family + '"]');
  const label = figure?.querySelector("figcaption");
  if (!figure || !label) throw new Error("Missing sample for " + family);
  return {
    name: "subtext-" + family,
    label,
    fine: rangesFor(figure, "[data-tokens]"),
    medium: rangesFor(figure, "[data-sentence]"),
    coarse: rangesFor(figure, "[data-paragraph]"),
  } as const;
});

const power = document.querySelector<HTMLButtonElement>("#power")!;
const modes = document.querySelector<HTMLFieldSetElement>(".modes")!;
const statusLine = document.querySelector(".status")!;

function render() {
  const enabled = power.getAttribute("aria-checked") === "true";
  const mode = modes.querySelector<HTMLInputElement>(":checked")?.value;
  if (mode !== "fine" && mode !== "medium" && mode !== "coarse") {
    throw new Error("Unknown analysis mode");
  }
  for (const example of examples) {
    const ranges = example[mode];
    example.label.hidden = !enabled || ranges.size === 0;
    if (example.label.hidden) CSS.highlights.delete(example.name);
    else CSS.highlights.set(example.name, ranges);
  }
  modes.disabled = !enabled;
  statusLine.textContent = enabled ? "Analysis is on" : "Analysis is off";
}

drawIcon(power.querySelector("svg")!, PowerIcon);
drawIcon(document.querySelector<SVGSVGElement>("#lock")!, LockIcon);
power.addEventListener("click", () => {
  power.setAttribute("aria-checked", String(power.getAttribute("aria-checked") !== "true"));
  render();
});
modes.addEventListener("change", render);
document.querySelector(".themes")!.addEventListener("change", ({ target }) => {
  if (!(target instanceof HTMLInputElement)) return;
  const theme = target.value;
  if (theme === "paper" || theme === "night" || theme === "ink") {
    document.documentElement.dataset.theme = theme;
  }
});
render();
