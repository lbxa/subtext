import assert from "node:assert/strict";
import { cpus, release } from "node:os";
import { resolve } from "node:path";
import { chromium } from "playwright-core";

const viewport = { width: 1280, height: 800 };
const browser = await chromium.launch({ channel: "chromium", headless: true });
try {
  const page = await browser.newPage({ viewport, offline: true });
  await page.addStyleTag({ path: resolve(import.meta.dir, "../design/preview.css") });
  const experiment = await page.evaluate(async () => {
    const sentence = "Today the early ferry carried seven people across the harbor. ";
    const phrase = "early ferry";
    const offset = sentence.indexOf(phrase);
    const article = document.createElement("article");
    const nodes = Array.from({ length: 1000 }, () => {
      const paragraph = document.createElement("p");
      const node = document.createTextNode(sentence.repeat(10));
      paragraph.append(node);
      article.append(paragraph);
      return node;
    });
    document.body.append(article);
    await document.fonts.ready;

    // Identical blocks have a constant pitch. Measure it once before timing.
    const pitch = article.children[1]!.getBoundingClientRect().top
      - article.children[0]!.getBoundingClientRect().top;
    const visible = nodes.slice(0, Math.ceil(innerHeight / pitch));
    const frame = () => new Promise<number>(resolve => requestAnimationFrame(resolve));
    const warmups = 3;
    const samples = [];
    for (let trial = -warmups; trial < 20; trial++) {
      // Alternate order, returning to an unmarked page before each measurement.
      const batches = trial % 2 ? [nodes, visible] : [visible, nodes];
      for (const batch of batches) {
        await frame();
        const start = performance.now();
        const marks = new Highlight();
        for (const node of batch) {
          for (let i = 0; i < 10; i++) {
            const from = i * sentence.length + offset;
            marks.add(new StaticRange({
              startContainer: node, startOffset: from,
              endContainer: node, endOffset: from + phrase.length,
            }));
          }
        }
        CSS.highlights.set("subtext-gpt", marks);
        const registrationMs = performance.now() - start;
        await frame();
        const nextFrameMs = performance.now() - start;
        if (trial >= 0) samples.push({ ranges: marks.size, registrationMs, nextFrameMs });
        CSS.highlights.delete("subtext-gpt");
        await frame();
      }
    }
    return { words: article.textContent.trim().split(/\s+/).length, warmups, samples };
  });

  assert.equal(experiment.words, 100_000);
  const counts = [...new Set(experiment.samples.map(row => row.ranges))];
  assert.equal(counts.length, 2);
  assert(counts.includes(10_000));
  const summary = counts.map(ranges => {
    const rows = experiment.samples.filter(row => row.ranges === ranges);
    assert.equal(rows.length, 20);
    const percentile = (key: "registrationMs" | "nextFrameMs", p: number) =>
      rows.map(row => row[key]).sort((a, b) => a - b)[Math.ceil(rows.length * p) - 1];
    return {
      ranges,
      registrationP50Ms: percentile("registrationMs", 0.5),
      registrationP95Ms: percentile("registrationMs", 0.95),
      nextFrameP50Ms: percentile("nextFrameMs", 0.5),
      nextFrameP95Ms: percentile("nextFrameMs", 0.95),
    };
  });
  console.log(JSON.stringify({
    chrome: browser.version(), cpu: cpus()[0]?.model, os: process.platform,
    osRelease: release(), viewport, summary, ...experiment,
  }));
} finally {
  await browser.close();
}
