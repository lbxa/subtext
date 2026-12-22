import { maxCharacters, watchPower } from "./settings";

const paragraphs = "p, li, blockquote, [role=paragraph]";
const excluded = [
  "input", "textarea", "select", "button", "form", "pre", "code", "nav", "script", "style",
  "[hidden]", "[inert]", "[aria-hidden=true]", "[contenteditable]", "[role=textbox]",
].join(",");
const mark = "subtext-likely-ai";

function readParagraph(block: Element): string | null {
  if (!(block instanceof HTMLElement) || !block.isConnected || block.isContentEditable) return null;
  if (block.closest(excluded) || block.querySelector(excluded + "," + paragraphs)) return null;
  const lang = block.closest("[lang]")?.getAttribute("lang");
  if (lang && !/^en(-|$)/i.test(lang)) return null;
  if (!block.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return null;
  const text = block.innerText.trim();
  if (text.length > maxCharacters || text.split(/\s+/, 50).length < 50) return null;
  return text;
}

function startAnalysis() {
  const sheet = new CSSStyleSheet();
  sheet.insertRule(`::highlight(${mark}) { text-decoration: dotted underline currentColor 2px }`);
  document.adoptedStyleSheets.push(sheet);
  const highlight = new Highlight();
  const ranges = new WeakMap<Element, StaticRange>();
  const pending = new Set<Element>();
  const visible = new Set<Element>();
  const inFlight = new WeakMap<Element, Promise<unknown>>();
  let active = true;
  let busy = false;
  let timer = 0;

  async function analyze(block: Element) {
    const text = readParagraph(block);
    if (!text) return;
    const request = chrome.runtime.sendMessage({ type: "paragraph", text });
    inFlight.set(block, request);
    const result: unknown = await request.catch(() => null);
    if (!active || inFlight.get(block) !== request) return;
    inFlight.delete(block);
    if (result !== true || text !== readParagraph(block)) return;
    const range = new StaticRange({
      startContainer: block, startOffset: 0,
      endContainer: block, endOffset: block.childNodes.length,
    });
    ranges.set(block, range);
    highlight.add(range);
    if (!CSS.highlights.has(mark)) CSS.highlights.set(mark, highlight);
  }

  // Wait for the first intersection report before dispatching offscreen work.
  function schedule() {
    if (!active || busy || !pending.size) return;
    busy = true;
    timer = window.setTimeout(async () => {
      const batch: Promise<void>[] = [];
      while (pending.size && batch.length < 8) {
        const block = visible.values().next().value ?? pending.values().next().value!;
        pending.delete(block);
        visible.delete(block);
        viewport.unobserve(block);
        batch.push(analyze(block));
      }
      await Promise.all(batch);
      busy = false;
      schedule();
    }, 0);
  }

  const viewport = new IntersectionObserver(entries => {
    for (const { target, isIntersecting } of entries) {
      if (!target.isConnected) continue;
      pending.add(target);
      if (isIntersecting) visible.add(target);
      else visible.delete(target);
    }
    schedule();
  });

  function refresh(block: Element) {
    inFlight.delete(block);
    pending.delete(block);
    visible.delete(block);
    viewport.unobserve(block);
    const range = ranges.get(block);
    if (range) {
      highlight.delete(range);
      ranges.delete(block);
      if (!highlight.size) CSS.highlights.delete(mark);
    }
    if (block.isConnected && block.matches(paragraphs)) viewport.observe(block);
  }

  const changes = new MutationObserver(records => {
    const dirty = new Set<Element>();
    for (const record of records) {
      const parent = record.target instanceof Element ? record.target : record.target.parentElement;
      const owner = parent?.closest(paragraphs);
      if (owner) dirty.add(owner);
      const roots = record.type === "attributes"
        ? [record.target] : [...record.addedNodes, ...record.removedNodes];
      for (const root of roots) {
        if (!(root instanceof Element)) continue;
        if (root.matches(paragraphs) || ranges.has(root) || inFlight.has(root)) dirty.add(root);
        for (const child of root.querySelectorAll(paragraphs)) dirty.add(child);
      }
    }
    dirty.forEach(refresh);
  });
  changes.observe(document, {
    subtree: true, childList: true, characterData: true,
    attributeFilter: ["class", "style", "hidden", "aria-hidden", "role", "contenteditable", "inert", "lang"],
  });
  for (const block of document.querySelectorAll(paragraphs)) viewport.observe(block);

  return () => {
    active = false;
    clearTimeout(timer);
    viewport.disconnect();
    changes.disconnect();
    pending.clear();
    visible.clear();
    highlight.clear();
    if (CSS.highlights.get(mark) === highlight) CSS.highlights.delete(mark);
    document.adoptedStyleSheets = document.adoptedStyleSheets.filter(other => other !== sheet);
  };
}

function connect() {
  let stop: (() => void) | undefined;
  const unsubscribe = watchPower(enabled => {
    if (enabled) stop ??= startAnalysis();
    else {
      stop?.();
      stop = undefined;
    }
  });
  window.addEventListener("pagehide", () => {
    unsubscribe();
    stop?.();
  }, { once: true });
}

chrome.runtime.onMessage.addListener((message, _sender, reply) => {
  if (message?.type === "status") reply(true);
});
window.addEventListener("pageshow", event => {
  if (event.persisted) connect();
});
connect();
