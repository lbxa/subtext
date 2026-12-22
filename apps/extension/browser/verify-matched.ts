// Run from the repository root after the local matched-pair experiment.
import { strict as assert } from "node:assert";
import { createHash } from "node:crypto";
import { readLexicalModel } from "../candidate/lexical";

const root = "runs/matched/";
const { file, documents } = await Bun.file(root + "reserve.json").json();
const retained = new Set<string>(documents);
const raw = await Bun.file("data/research/reserve/valid.jsonl").bytes();
assert.equal(createHash("sha256").update(raw).digest("hex"), file);
const model = readLexicalModel(await Bun.file(root + "weights.model").json());
const scores = new Map<string, number>();
for (const line of (await Bun.file(root + "final-matched.jsonl").text()).trim().split("\n")) {
  const { id, score } = JSON.parse(line);
  assert.ok(!scores.has(id) && Number.isFinite(score));
  scores.set(id, score);
}
let checked = 0;
let maxDifference = 0;
for (const [i, line] of new TextDecoder().decode(raw).split("\n").entries()) {
  const id = `llmtrace:${file}:${i + 1}`;
  if (!retained.delete(id)) continue;
  const { text, label, lang } = JSON.parse(line);
  assert.equal(lang, "eng");
  if (label === "mixed") continue;
  const expected = scores.get(id);
  assert.ok(expected !== undefined);
  const value = model.score(text);
  assert.equal(value >= model.threshold, expected >= model.threshold);
  maxDifference = Math.max(maxDifference, Math.abs(value - expected));
  scores.delete(id);
  checked++;
}
assert.ok(checked > 0 && maxDifference < 1e-9);
assert.equal(retained.size, 0);
assert.equal(scores.size, 0);
console.log({ checked, maxDifference });
