import assert from "node:assert/strict";
import { copyFile, mkdir, mkdtemp, rm } from "node:fs/promises";
import { join, resolve } from "node:path";
import { chromium, type Page } from "playwright-core";

const source = resolve(import.meta.dir, "..");
const url = "https://subtext.test/";
const mark = "subtext-likely-ai";

async function waitForMark(page: Page, expected: boolean) {
  await page.waitForFunction(([key, marked]) => CSS.highlights.has(key) === marked,
    [mark, expected] as const);
}

function parseReference(output: string) {
  const data: unknown = JSON.parse(output);
  assert(data && typeof data === "object");
  assert("model" in data && typeof data.model === "string");
  assert("threshold" in data && typeof data.threshold === "number" && Number.isFinite(data.threshold));
  assert("scores" in data && data.scores && typeof data.scores === "object");
  const scores = Object.entries(data.scores).map(([text, value]) => {
    assert(text && typeof value === "number" && Number.isFinite(value));
    return [text, value] as const;
  });
  return { model: data.model, threshold: data.threshold, scores: Object.fromEntries(scores) };
}

type Reference = ReturnType<typeof parseReference>;

async function verifyParity(popup: Page, reference: Reference) {
  const actual = await popup.evaluate(async texts => {
    const detector: typeof import("../detector") = await import(chrome.runtime.getURL("detector.js"));
    const verdicts = await Promise.all(texts.map(text => chrome.runtime.sendMessage({ type: "paragraph", text })));
    return { scores: texts.map(detector.score), threshold: detector.threshold, verdicts };
  }, Object.keys(reference.scores));
  const expected = Object.values(reference.scores);
  assert(expected.includes(reference.threshold), "Missing exact threshold case");
  assert.equal(actual.threshold, reference.threshold);
  assert.deepEqual(actual.scores, expected);
  assert.deepEqual(actual.verdicts, expected.map(value => value >= reference.threshold));
}

async function verify(extension: string, check: "controller" | "classifier" | Reference) {
  const context = await chromium.launchPersistentContext("", {
    channel: "chromium", headless: true, offline: true,
    args: [`--disable-extensions-except=${extension}`, `--load-extension=${extension}`],
  });
  try {
    context.setDefaultTimeout(5000);
    const requests: string[] = [];
    const errors: string[] = [];
    context.on("weberror", error => errors.push(error.error().message));
    await context.route(/^https?:/, route => {
      if (route.request().url() === url && route.request().isNavigationRequest()) {
        return route.fulfill({ path: join(import.meta.dir, "article.html"), contentType: "text/html; charset=utf-8" });
      }
      requests.push(route.request().url());
      return route.abort();
    });
    const worker = context.serviceWorkers()[0] ?? await context.waitForEvent("serviceworker");
    // Capture the number of automatic requests even when no paragraph crosses the threshold.
    await worker.evaluate(() => {
      let count = 0;
      chrome.runtime.onMessage.addListener((message, _sender, reply) => {
        if (message.type === "paragraph") count++;
        if (message.type === "test-count") reply(count);
      });
    });
    const page = context.pages()[0] ?? await context.newPage();
    await page.goto(url);
    const first = await page.locator("#first").innerText();
    const original = await page.locator("#first").innerHTML();
    const popup = await context.newPage();
    await popup.goto(new URL("popup.html", worker.url()).href);
    const power = popup.getByRole("switch");
    await popup.locator("#power[aria-checked=true]").waitFor();
    await popup.waitForFunction(async () => await chrome.runtime.sendMessage({ type: "test-count" }) === 2);
    assert(await popup.getByRole("radio", { name: /Fine/ }).isDisabled());
    assert(await popup.getByRole("radio", { name: /Medium/ }).isDisabled());
    assert(await popup.getByRole("radio", { name: /Coarse/ }).isChecked());

    if (check !== "classifier") {
      await waitForMark(page, true);
      assert.deepEqual(await page.evaluate(key => {
        return [...CSS.highlights.get(key)!].map(span => span.startContainer.textContent);
      }, mark), [first]);
      assert.equal(await page.locator("#first").innerHTML(), original);
    }
    if (check === "controller") {
      await page.evaluate(text => {
        CSS.highlights.set("host", new Highlight());
        for (const attributes of [{ hidden: true }, { contentEditable: "true" }, { lang: "fr" }]) {
          const p = document.createElement("p");
          Object.assign(p, attributes);
          p.textContent = "Forbidden " + text;
          document.body.append(p);
        }
        for (const invalid of ["Forbidden " + "short ".repeat(48), "Forbidden " + text.repeat(120)]) {
          const block = document.createElement("p");
          block.textContent = invalid;
          document.body.append(block);
        }
        document.querySelector("#first")!.textContent = "Delayed " + text;
      }, first);
      const pending = () => popup.waitForFunction(async () =>
        (await chrome.runtime.sendMessage({ type: "status" })).pending === 1);
      const release = () => popup.evaluate(() => chrome.runtime.sendMessage({ type: "release" }));
      await pending();
      await waitForMark(page, false);
      await page.locator("#first").evaluate(p => { p.textContent = "Removed before the reply."; });
      await release();
      await page.locator("#second").evaluate((p, text) => { p.textContent = "Delayed " + text; }, first);
      await pending();
      assert(!await page.evaluate(key => CSS.highlights.has(key), mark));
      const second = await context.newPage();
      await second.goto(url);
      await waitForMark(second, true);
      await power.press("Space");
      await waitForMark(second, false);
      await release();
      await popup.reload();
      await popup.locator("#power:enabled[aria-checked=false]").waitFor();
      assert(!await page.evaluate(key => CSS.highlights.has(key), mark));
      assert(await page.evaluate(() => CSS.highlights.has("host")));
      await page.locator("#second").evaluate((p, text) => { p.textContent = text; }, first);
      const before = await popup.evaluate(() => chrome.runtime.sendMessage({ type: "test-count" }));
      await second.reload();
      assert.equal(await popup.evaluate(() => chrome.runtime.sendMessage({ type: "test-count" })), before);
      await power.press("Enter");
      await waitForMark(page, true);
      await waitForMark(second, true);
      assert.deepEqual(await popup.evaluate(() => chrome.runtime.sendMessage({ type: "status" })),
        { pending: 0, forbidden: false });
    } else {
      if (check === "classifier") {
        const { score, threshold } = await import("../detector");
        const verdict = await popup.evaluate(text => chrome.runtime.sendMessage({ type: "paragraph", text }), first);
        assert.equal(verdict, score(first) >= threshold);
      } else {
        await verifyParity(popup, check);
      }
      await power.click();
      await waitForMark(page, false);
      assert.equal(await popup.evaluate(text => chrome.runtime.sendMessage({ type: "paragraph", text }), first), null);
    }
    assert.deepEqual(requests, []);
    assert.deepEqual(errors, []);
    const name = typeof check === "string" ? check : "Python parity";
    console.log(`Chrome ${context.browser()!.version()} passed the offline ${name} check`);
  } finally {
    await context.close();
  }
}

// A separate build keeps test-only verdicts out of the unpacked extension.
const scratch = resolve(source, "../../../scratch");
await mkdir(scratch, { recursive: true });
const temporary = await mkdtemp(join(scratch, "candidate-test-"));
try {
  await Bun.build({
    entrypoints: ["popup.ts", "content.ts", "browser/worker.ts"].map(path => join(source, path)),
    target: "browser", format: "iife", naming: "[name].[ext]", outdir: temporary,
  });
  for (const file of ["manifest.json", "popup.html", "popup.css"]) {
    await copyFile(join(source, file), join(temporary, file));
  }
  await verify(temporary, "controller");

  // Replace the mock worker in scratch with the real worker and a Python fixture.
  const fixture = Bun.spawnSync([".venv/bin/python", "-B", "scripts/check_lexical_parity.py"], {
    cwd: resolve(source, "../../.."),
  });
  assert(fixture.success, fixture.stderr.toString());
  const reference = parseReference(fixture.stdout.toString());
  const path = join(temporary, "lexical.model");
  await Bun.write(path, reference.model);
  await Bun.build({
    entrypoints: ["worker.ts", "detector.ts"].map(file => join(source, file)),
    target: "browser", format: "esm", outdir: temporary,
    plugins: [{
      name: "python-fixture",
      setup(build) {
        build.onResolve({ filter: /artifacts\/lexical\.model$/ }, () => ({ path }));
      },
    }],
  });
  await verify(temporary, reference);
} finally {
  await rm(temporary, { recursive: true });
}
if (!process.argv.includes("--synthetic-only")) await verify(join(source, "dist"), "classifier");
