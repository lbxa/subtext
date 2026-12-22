import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const browser = await chromium.launch({ channel: "chromium", headless: true });
try {
  const page = await browser.newPage({ offline: true });
  const external: string[] = [];
  const errors: string[] = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => {
    if (!request.url().startsWith("file:")) external.push(request.url());
  });
  await page.goto(new URL("../design/index.html", import.meta.url).href);

  const power = page.getByRole("switch", { name: "Automatic analysis" });
  const medium = page.getByRole("radio", { name: "Medium Sentences" });
  const article = page.locator("article p");
  const original = await article.allTextContents();
  const marks = () => page.evaluate(() => {
    const result: Record<string, string[]> = {};
    for (const [name, highlight] of CSS.highlights) {
      if (!name.startsWith("subtext-")) continue;
      result[name] = [...highlight].map(span => {
        const range = new Range();
        range.setStart(span.startContainer, span.startOffset);
        range.setEnd(span.endContainer, span.endOffset);
        return range.toString();
      });
    }
    return result;
  });

  assert.equal(await power.getAttribute("aria-checked"), "true");
  assert(await medium.isChecked());
  const sentences = await marks();
  assert.equal(Object.values(sentences).flat().length, 5);
  assert.deepEqual(sentences["subtext-unknown"], [
    "Along the pier, a row of gulls lifts off in perfect sequence.",
  ]);
  await page.evaluate(() => CSS.highlights.set("host-site", new Highlight()));

  // Exercise the native radio groups and switch with the keyboard alone.
  await page.keyboard.press("Tab");
  for (const theme of ["paper", "night", "ink"]) {
    assert.equal(await page.locator("html").getAttribute("data-theme"), theme);
    assert.equal(await page.locator(":focus-visible").getAttribute("value"), theme);
    assert.deepEqual(await marks(), sentences);
    await page.keyboard.press("ArrowRight");
  }
  await page.keyboard.press("Tab");
  assert(await power.evaluate(element => element.matches(":focus-visible")));
  await page.keyboard.press("Tab");
  assert(await medium.evaluate(element => element.matches(":focus-visible")));
  await page.keyboard.press("ArrowLeft");
  const tokens = await marks();
  assert.equal(Object.values(tokens).flat().length, 9);
  assert.deepEqual(tokens["subtext-claude"], [
    "comes apart in the water", "its own thin line of gold.",
  ]);
  await page.keyboard.press("ArrowLeft");
  const paragraphs = await marks();
  assert.deepEqual(paragraphs, {
    "subtext-gpt": [original[2]],
    "subtext-gemini": [original[4]],
  });
  await page.keyboard.press("Shift+Tab");
  await page.keyboard.press("Space");
  assert.equal(await power.getAttribute("aria-checked"), "false");
  assert(await medium.isDisabled());
  assert.deepEqual(await marks(), {});
  assert.equal(await page.locator("figcaption:visible").count(), 0);
  assert(await page.evaluate(() => CSS.highlights.has("host-site")));
  await page.keyboard.press("Enter");
  assert.deepEqual(await marks(), paragraphs);
  assert.deepEqual(await article.allTextContents(), original);

  await page.setViewportSize({ width: 320, height: 750 });
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  assert.deepEqual(external, []);
  assert.deepEqual(errors, []);
  console.log("Overlay preview passed in Chrome " + browser.version());
} finally {
  await browser.close();
}
