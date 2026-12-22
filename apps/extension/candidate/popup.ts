import LockIcon from "@hugeicons/core-free-icons/LockIcon";
import PowerIcon from "@hugeicons/core-free-icons/PowerIcon";
import { watchPower } from "./settings";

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

const power = document.querySelector<HTMLButtonElement>("#power")!;
const modes = document.querySelector("fieldset")!;
const statusLine = document.querySelector(".status")!;
drawIcon(power.querySelector("svg")!, PowerIcon);
drawIcon(document.querySelector<SVGSVGElement>("#lock")!, LockIcon);

async function pageStatus() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (tab?.id === undefined) return "No access to this page";
  const connected = await chrome.tabs.sendMessage(tab.id, { type: "status" }).catch(() => false);
  return connected ? "Analysis is on" : "No access to this page";
}

watchPower(async enabled => {
  power.disabled = false;
  power.setAttribute("aria-checked", String(enabled));
  modes.disabled = !enabled;
  const message = enabled ? await pageStatus() : "Analysis is off";
  if (power.getAttribute("aria-checked") === String(enabled)) statusLine.textContent = message;
});
let saving = false;
power.addEventListener("click", async () => {
  if (saving) return;
  saving = true;
  try {
    const enabled = power.getAttribute("aria-checked") !== "true";
    await chrome.storage.local.set({ enabled, mode: "coarse" });
  } catch {
    statusLine.textContent = "Could not save the power setting";
  } finally {
    saving = false;
  }
});
