import assert from "node:assert/strict";
import { resolve } from "node:path";
import { chromium } from "playwright-core";

const extension = resolve(import.meta.dir, "../dist");
const fixture = resolve(import.meta.dir, "selection.html");
const url = "https://subtext.test/";
const context = await chromium.launchPersistentContext("", {
  channel: "chromium",
  headless: true,
  offline: true,
  args: [
    `--disable-extensions-except=${extension}`,
    `--load-extension=${extension}`,
  ],
});

try {
  context.setDefaultTimeout(5000);
  const requests: string[] = [];
  await context.route("**/*", route => {
    if (route.request().url() === url && route.request().isNavigationRequest()) {
      return route.fulfill({ path: fixture, contentType: "text/html; charset=utf-8" });
    }
    requests.push(route.request().url());
    return route.abort();
  });
  const worker = context.serviceWorkers()[0] ?? await context.waitForEvent("serviceworker");
  const page = context.pages()[0] ?? await context.newPage();
  await page.goto(url);
  const before = await page.locator("p").evaluate(p => {
    const selection = document.getSelection()!;
    selection.setBaseAndExtent(p.firstChild!, 7, p.lastChild!, p.lastChild!.textContent!.length - 7);
    return { text: selection.toString(), html: p.innerHTML };
  });

  // Trigger Chrome's toolbar action so activeTab is granted as it would be for a real click.
  const browser = context.browser()!;
  const cdp = await browser.newBrowserCDPSession();
  const { targetInfos } = await cdp.send("Target.getTargets", { filter: [{ type: "tab" }] });
  const tab = targetInfos.find(t => t.url === url);
  assert(tab);
  const click = () => cdp.send("Extensions.triggerAction", {
    targetId: tab.targetId,
    id: new URL(worker.url()).host,
  });
  await click();
  await page.waitForFunction(() => CSS.highlights.get("subtext-selection")?.size === 3);

  const highlighted = await page.evaluate(() => {
    const ranges = [...CSS.highlights.get("subtext-selection")!].map(span => {
      const range = new Range();
      range.setStart(span.startContainer, span.startOffset);
      range.setEnd(span.endContainer, span.endOffset);
      return range;
    });
    const boxes = ranges.flatMap(range => [...range.getClientRects()]);
    return { text: ranges.join(""), rectangles: boxes.filter(r => r.width && r.height).length };
  });
  assert.equal(highlighted.text, before.text);
  assert.equal(await page.locator("p").innerHTML(), before.html);
  assert(highlighted.rectangles > 3);

  const badge = await worker.evaluate(async () => {
    const [active] = await chrome.tabs.query({ active: true, currentWindow: true });
    const options = { tabId: active!.id };
    return {
      count: await chrome.action.getBadgeText(options),
      title: await chrome.action.getTitle(options),
    };
  });
  assert.equal(badge.count, String(highlighted.rectangles));
  assert(badge.title.includes(`${[...before.text].length} code points`));
  await page.evaluate(() => document.getSelection()!.removeAllRanges());
  await click();
  await page.waitForFunction(() => CSS.highlights.get("subtext-selection")?.size === 0);
  assert.deepEqual(requests, []);
  console.log(`Chrome ${browser.version()} passed. ${badge.title}. No page requests during scan.`);
} finally {
  await context.close();
}
