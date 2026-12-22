import { utf16Boundaries } from "./offsets";

function measureSelection(highlight: Highlight) {
  const selection = document.getSelection();
  let rectangles = 0;
  let codePoints = 0;
  if (!selection || selection.isCollapsed || !selection.rangeCount) {
    return { rectangles, codePoints };
  }

  // A range that crosses elements can include their boxes. Measure each text run once.
  const selected = selection.getRangeAt(0);
  const root = selected.commonAncestorContainer;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const run = new Range();
  for (let node: Node | null = root; node; node = walker.nextNode()) {
    if (!(node instanceof Text) || !selected.intersectsNode(node)) continue;
    const from = node === selected.startContainer ? selected.startOffset : 0;
    const to = node === selected.endContainer ? selected.endOffset : node.length;
    if (from >= to) continue;

    const offsets = utf16Boundaries(node.data.slice(from, to), from);
    run.setStart(node, offsets[0]!);
    run.setEnd(node, offsets.at(-1)!);
    const previous = rectangles;
    for (const rect of run.getClientRects()) {
      if (rect.width > 0 && rect.height > 0) rectangles++;
    }
    if (previous === rectangles) continue;
    codePoints += offsets.length - 1;
    highlight.add(new StaticRange({
      startContainer: node, startOffset: run.startOffset,
      endContainer: node, endOffset: run.endOffset,
    }));
  }
  return { rectangles, codePoints };
}

const name = "subtext-selection";
const highlight = new Highlight();
const counts = measureSelection(highlight);
if (!CSS.highlights.has(name)) {
  const sheet = new CSSStyleSheet();
  sheet.insertRule(`::highlight(${name}) { background-color: #ffdc80; color: #212121; }`);
  document.adoptedStyleSheets.push(sheet);
}
CSS.highlights.set(name, highlight);
void chrome.runtime.sendMessage({ type: "subtext-layout", ...counts });
