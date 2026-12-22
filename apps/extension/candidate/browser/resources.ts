import assert from "node:assert/strict";
import { cpus, release, totalmem } from "node:os";
import { join, resolve } from "node:path";
import { chromium, type CDPSession } from "playwright-core";

const extension = resolve(import.meta.dir, "../dist");
const fixture = "https://subtext.test/resources";
const people = "baker painter porter tailor farmer driver gardener teacher cook carpenter".split(" ");
const items = "boxes parcels bags baskets notebooks keys tickets crates bottles envelopes".split(" ");
const text = people.flatMap(person => items.map(item =>
  `The ${person} collected two ${item} beside the station at noon.`
)).join(" ");
assert.equal(text.split(/\s+/).length, 1000);

// Playwright exposes CDP sessions for pages, so attach to the worker through the browser.
async function workerHeap(cdp: CDPSession, sessionId: string, id: number) {
  const sample = new Promise<number>((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Worker heap probe timed out")), 5000);
    cdp.once("Target.receivedMessageFromTarget", event => {
      clearTimeout(timer);
      const response = JSON.parse(event.message);
      const bytes: unknown = response.result?.usedSize;
      if (event.sessionId !== sessionId || response.id !== id || typeof bytes !== "number") {
        reject(new Error("Invalid worker heap reading"));
      } else resolve(bytes);
    });
  });
  await cdp.send("Target.sendMessageToTarget", {
    sessionId, message: JSON.stringify({ id, method: "Runtime.getHeapUsage" }),
  });
  return sample;
}

const workerFile = await Bun.file(join(extension, "worker.js")).bytes();
const context = await chromium.launchPersistentContext("", {
  channel: "chromium", offline: true, headless: true,
  args: ["--disable-gpu", `--disable-extensions-except=${extension}`, `--load-extension=${extension}`],
});
try {
  context.setDefaultTimeout(10_000);
  let requests = 0;
  let errors = 0;
  context.on("weberror", () => errors++);
  await context.route(/^https?:/, route => {
    if (route.request().isNavigationRequest() && route.request().url() === fixture) {
      return route.fulfill({ contentType: "text/html", body: `<!doctype html><html lang="en"><p>${text}</p>` });
    }
    requests++;
    return route.abort();
  });
  await context.routeWebSocket(/^wss?:/, socket => { requests++; return socket.close(); });
  const worker = context.serviceWorkers()[0] ?? await context.waitForEvent("serviceworker");
  const browser = context.browser()!;
  const cdp = await browser.newBrowserCDPSession();
  const { targetInfos } = await cdp.send("Target.getTargets");
  const target = targetInfos.find(t => t.type === "service_worker" && t.url === worker.url());
  assert(target && target.url.startsWith("chrome-extension:") && target.url.endsWith("/worker.js"));
  const { sessionId } = await cdp.send("Target.attachToTarget", { targetId: target.targetId, flatten: false });

  const page = await context.newPage();
  await page.goto(fixture);
  const paragraph = await page.locator("p").innerText();
  assert.equal(paragraph, text);
  await page.waitForFunction(() => document.adoptedStyleSheets.length > 0);
  const popup = await context.newPage();
  await popup.goto(new URL("popup.html", worker.url()).href);
  await popup.locator("#power[aria-checked=true]").waitFor();

  // Time one in-flight message at a time inside Chrome. Heap probes run outside this clock.
  const measure = (count: number) => popup.evaluate(async ({ paragraph, count }) => {
    const ms: number[] = [];
    for (let i = 0; i < count; i++) {
      const start = performance.now();
      const verdict: unknown = await chrome.runtime.sendMessage({ type: "paragraph", text: paragraph });
      ms.push(performance.now() - start);
      if (typeof verdict !== "boolean") throw new Error("Missing worker verdict");
    }
    return ms;
  }, { paragraph, count });
  const warmup = await measure(5);
  const heap = [await workerHeap(cdp, sessionId, 1)];
  const samples: number[] = [];
  for (let i = 0; i < 5; i++) {
    samples.push(...await measure(10));
    heap.push(await workerHeap(cdp, sessionId, i + 2));
  }
  const ordered = [...samples].sort((a, b) => a - b);
  const percentile = (p: number) => ordered[Math.ceil(p * ordered.length) - 1];
  const ok = errors === 0 && requests === 0 && samples.length === 50;
  console.log(JSON.stringify({
    ok, chrome: browser.version(), bun: Bun.version, cpu: cpus()[0]?.model,
    os: process.platform, os_release: release(), arch: process.arch, ram_bytes: totalmem(),
    worker_bytes: workerFile.length,
    worker_sha256: new Bun.CryptoHasher("sha256").update(workerFile).digest("hex"),
    synthetic_words: 1000, text_sha256: new Bun.CryptoHasher("sha256").update(text).digest("hex"),
    scope: "Warm popup to lexical service worker round trip, CPU, including messaging. Excludes extraction and painting.",
    trials: samples.length, percentile_method: "nearest rank", gpu_disabled: true,
    warmup_ms: warmup, samples_ms: samples, p50_ms: percentile(0.5), p95_ms: percentile(0.95),
    heap_scope: "Service worker isolate used JS heap after warmup and every 10 trials. Excludes native and other processes. No peak measurement.",
    worker_js_heap_bytes: heap, external_requests: requests, browser_errors: errors,
  }));
  if (!ok) process.exitCode = 1;
} finally {
  await context.close();
}
