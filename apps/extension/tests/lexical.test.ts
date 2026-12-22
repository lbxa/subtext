import { expect, test } from "bun:test";
import { features, readLexicalModel } from "../candidate/lexical";

test("word, word pair and character features use the training convention", () => {
  expect([...features("I’m 24!")]).toEqual([
    "i", "'", "m", "0", "!", "i '", "' m", "m 0", "0 !",
    "~i '", "~ ' ", "~' m", "~ m ", "~m 0", "~ 0 ", "~0 !",
  ]);
});

test("a repeated term contributes once and the model owns its weights", () => {
  const weights = [["foo", 4, 4], ["bar", -1, 1]];
  const model = readLexicalModel({ format: "subtext-lexical-v1", intercept: -0.5, threshold: 1, weights });
  weights[0]![1] = 20;
  expect(model.score("Foo foo BAR")).toBeCloseTo(3 / Math.sqrt(5) - 0.5, 12);
  expect(model.score("🛳")).toBe(-0.5);
});

test("an invalid bundle cannot produce scores", () => {
  const model = { format: "subtext-lexical-v1", threshold: 1, intercept: 0 };
  for (const weights of [[], [["x", 1, 0]], [["x", 1, 2], ["x", 1, 3]], [["x", NaN, 1]]]) {
    expect(() => readLexicalModel({ ...model, weights })).toThrow();
  }
});
