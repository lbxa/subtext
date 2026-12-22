/** Map each code point boundary, including the end, to a UTF-16 offset in its text node. */
export function utf16Boundaries(text: string, nodeStart = 0): Uint32Array {
  const offsets = new Uint32Array(text.length + 1);
  offsets[0] = nodeStart;
  let index = 0;
  let offset = nodeStart;
  for (const point of text) {
    offset += point.length;
    offsets[++index] = offset;
  }
  return offsets.subarray(0, index + 1);
}
