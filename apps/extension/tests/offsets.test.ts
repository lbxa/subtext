import { expect, test } from "bun:test";
import cases from "../../../fixtures/offsets.json";
import { utf16Boundaries } from "../src/offsets";

const encoder = new TextEncoder();

test("shared cases are present and have distinct IDs", () => {
  expect(cases.length).toBeGreaterThan(0);
  expect(new Set(cases.map(({ id }) => id)).size).toBe(cases.length);
});

for (const { id, text, utf8, utf16 } of cases) {
  test(`DOM and UTF-8 boundaries for ${id}`, () => {
    const offsets = [...utf16Boundaries(text)];
    expect(offsets).toEqual(utf16);
    expect(offsets.map(end => encoder.encode(text.slice(0, end)).length)).toEqual(utf8);
    expect(offsets.slice(1).map((end, i) => text.slice(offsets[i], end))).toEqual([...text]);
  });
}

test("a selection can start partway through a text node", () => {
  const node = "Hi 👋🏽 Alex";
  const offsets = utf16Boundaries(node.slice(3, 9), 3);
  expect([...offsets]).toEqual([3, 5, 7, 8, 9]);
  expect(node.slice(offsets[0], offsets[2])).toBe("👋🏽");
});
