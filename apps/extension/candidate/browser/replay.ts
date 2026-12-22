// Local document-level parity only. No pages, labels, or benchmark text enter the report.
import { cpus } from "node:os";
import { join, resolve } from "node:path";
import { chromium, type Page } from "playwright-core";
import { maxCharacters } from "../settings";

const root = resolve(import.meta.dir, "../../../..");
const extension = resolve(import.meta.dir, "../dist");
const pin = "0b879a39d7a1c1147636f87e8f6a626a46c8e5cdf83a85d0c00a636c1c08e97e";
const batchSize = 16;
const decoder = new TextDecoder("utf-8", { fatal: true });
const sha256 = (bytes: Uint8Array) => new Bun.CryptoHasher("sha256").update(bytes).digest("hex");

function parse(bytes: Uint8Array, location: string): Record<string, unknown> {
  try {
    const row: unknown = JSON.parse(decoder.decode(bytes));
    if (row && typeof row === "object" && !Array.isArray(row)) return { ...row };
  } catch {
    // Decoder and JSON exceptions can contain source text.
  }
  throw new Error(`Invalid JSON object in ${location}`);
}

function* lines(bytes: Uint8Array, source: string) {
  let start = 0;
  for (let line = 1; start < bytes.length; line++) {
    const next = bytes.indexOf(10, start);
    const end = next === -1 ? bytes.length : next;
    yield { line, row: parse(bytes.subarray(start, end), `${source} line ${line}`) };
    start = end + 1;
  }
}

async function inputs() {
  const freezeBytes = await Bun.file(join(root, "artifacts/freeze.json")).bytes();
  const freeze = parse(freezeBytes, "freeze");
  const threshold = freeze.threshold;
  const model = await Bun.file(join(root, "artifacts/lexical.model")).bytes();
  const modelHash = sha256(model);
  if (typeof threshold !== "number" || !Number.isFinite(threshold) ||
      freeze.external_sha256 !== pin || freeze.model_sha256 !== modelHash ||
      parse(model, "model").threshold !== threshold) throw new Error("Frozen model mismatch");

  const test = await Bun.file(join(root, "data/research/test.jsonl")).bytes();
  if (sha256(test) !== pin) throw new Error("LLMTrace snapshot mismatch");
  const predictions = await Bun.file(join(root, "runs/lexical.jsonl")).bytes();
  const scoresHash = sha256(predictions);
  const reportFile = Bun.file(join(root, "runs/lexical-report.json"));
  if (await reportFile.exists()) {
    const report = parse(await reportFile.bytes(), "Python report");
    if (report.test_sha256 !== pin || report.model_sha256 !== modelHash ||
        report.scores_sha256 !== scoresHash) throw new Error("Python report mismatch");
  }

  const scores = new Map<string, number>();
  for (const { line, row } of lines(predictions, "predictions")) {
    const { document_id: id, score } = row;
    if (typeof id !== "string" || scores.has(id) || typeof score !== "number" || !Number.isFinite(score)) {
      throw new Error(`Invalid or duplicate prediction at line ${line}`);
    }
    scores.set(id, score);
  }
  const blocks: Readonly<{ line: number; text: string; expected: boolean }>[] = [];
  const counts = { english: 0, non_english: 0, skipped_short: 0, skipped_long: 0 };
  for (const { line, row } of lines(test, "test")) {
    if (row.lang === "ru") { counts.non_english++; continue; }
    const id = `llmtrace:${pin}:${line}`;
    const score = scores.get(id);
    const { text } = row;
    if (row.lang !== "eng" || typeof text !== "string" || !text.trim() || score === undefined) {
      throw new Error(`Invalid row or missing prediction at test line ${line}`);
    }
    scores.delete(id);
    counts.english++;
    if (text.length > maxCharacters) counts.skipped_long++;
    else if (text.trim().split(/\s+/, 50).length < 50) counts.skipped_short++;
    else blocks.push({ line, text, expected: score >= threshold });
  }
  if (scores.size || !blocks.length) throw new Error("Unexpected predictions or no eligible rows");
  return {
    blocks, counts, threshold, test_sha256: pin, model_sha256: modelHash,
    scores_sha256: scoresHash, freeze_sha256: sha256(freezeBytes),
  };
}

async function classify(popup: Page, texts: string[]) {
  return popup.evaluate(values => Promise.all(values.map(async text => {
    let timer = 0;
    try {
      const result: unknown = await Promise.race([
        chrome.runtime.sendMessage({ type: "paragraph", text }),
        new Promise<null>(resolve => { timer = window.setTimeout(() => resolve(null), 15_000); }),
      ]);
      return typeof result === "boolean" ? result : null;
    } catch {
      return null;
    } finally {
      clearTimeout(timer);
    }
  })), texts);
}

const { blocks, counts, ...metadata } = await inputs();
const workerFile = Bun.file(join(extension, "worker.js"));
const workerHash = sha256(await workerFile.bytes());
const context = await chromium.launchPersistentContext("", {
  channel: "chromium", headless: true, offline: true,
  args: ["--disable-gpu", `--disable-extensions-except=${extension}`, `--load-extension=${extension}`],
});
try {
  context.setDefaultTimeout(10_000);
  let requests = 0;
  let errors = 0;
  context.on("weberror", () => errors++);
  await context.route(/^https?:/, route => { requests++; return route.abort(); });
  await context.routeWebSocket(/^wss?:/, socket => { requests++; return socket.close(); });
  const worker = context.serviceWorkers()[0] ?? await context.waitForEvent("serviceworker");
  const location = new URL(worker.url());
  if (location.protocol !== "chrome-extension:" || location.pathname !== "/worker.js") {
    throw new Error("Unexpected service worker");
  }
  const popup = await context.newPage();
  await popup.goto(new URL("popup.html", location).href);
  await popup.locator("#power[aria-checked=true]").waitFor();

  const expectedHash = new Bun.CryptoHasher("sha256");
  const actualHash = new Bun.CryptoHasher("sha256");
  const results = { matches: 0, mismatches: 0, no_replies: 0, python_positive: 0, chrome_positive: 0 };
  const start = performance.now();
  for (let i = 0; i < blocks.length; i += batchSize) {
    const batch = blocks.slice(i, i + batchSize);
    const replies = await classify(popup, batch.map(row => row.text)).catch(() => []);
    for (const [j, { line, expected }] of batch.entries()) {
      const actual = replies[j] ?? null;
      expectedHash.update(`${line} ${expected}\n`);
      actualHash.update(`${line} ${actual}\n`);
      if (expected) results.python_positive++;
      if (actual) results.chrome_positive++;
      if (actual === null) results.no_replies++;
      else if (expected !== actual) results.mismatches++;
      else results.matches++;
    }
  }
  const elapsed = performance.now() - start;
  const reference = expectedHash.digest("hex");
  const observed = actualHash.digest("hex");
  const unchanged = workerHash === sha256(await workerFile.bytes());
  const ok = unchanged && results.matches === blocks.length && reference === observed && !requests && !errors;
  console.log(JSON.stringify({
    ok, ...metadata, ...counts, eligible: blocks.length, ...results,
    worker_sha256: workerHash, worker_unchanged: unchanged,
    python_verdicts_sha256: reference, chrome_verdicts_sha256: observed,
    chrome: context.browser()!.version(), bun: Bun.version, cpu: cpus()[0]?.model,
    batch_size: batchSize, replay_ms: elapsed, external_requests: requests, browser_errors: errors,
  }));
  if (!ok) process.exitCode = 1;
} finally {
  await context.close();
}
