// Keep these features in lockstep with subtext_training.lexical.
export function features(text: string): Set<string> {
  const normalized = text.toLowerCase().replaceAll("’", "'").replace(/[“”]/gu, '"');
  const tokens = (normalized.match(/[a-z]+|[0-9]+|[.,!?;:'"()\[\]/%&\-]|[—–…]/gu) ?? [])
    .map(token => /^[0-9]/u.test(token) ? "0" : token);
  const result = new Set(tokens);
  for (let i = 1; i < tokens.length; i++) result.add(tokens[i - 1] + " " + tokens[i]);
  const stream = tokens.join(" ");
  for (let i = 0; i + 2 < stream.length; i++) result.add("~" + stream.slice(i, i + 3));
  return result;
}

function finite(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

export function readLexicalModel(value: unknown) {
  if (!value || typeof value !== "object" ||
      !("format" in value) || value.format !== "subtext-lexical-v1" ||
      !("threshold" in value) || !finite(value.threshold) ||
      !("intercept" in value) || !finite(value.intercept) ||
      !("weights" in value) || !Array.isArray(value.weights) || !value.weights.length) {
    throw new Error("Missing or invalid lexical model");
  }
  const { intercept, threshold } = value;
  const weights = new Map<string, readonly [number, number]>();
  for (const row of value.weights) {
    if (!Array.isArray(row) || row.length !== 3 || typeof row[0] !== "string" ||
        !row[0] || weights.has(row[0]) || !finite(row[1]) || !finite(row[2]) || row[2] <= 0) {
      throw new Error("Invalid lexical weight");
    }
    weights.set(row[0], [row[1], row[2]]);
  }
  function score(text: string): number {
    let sum = 0;
    let norm = 0;
    for (const term of features(text)) {
      const pair = weights.get(term);
      if (!pair) continue;
      sum += pair[0];
      norm += pair[1];
    }
    return norm ? intercept + sum / Math.sqrt(norm) : intercept;
  }
  return { threshold, score } as const;
}
