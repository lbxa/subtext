import { score, threshold } from "./detector";
import { maxCharacters, readPower } from "./settings";

// Only a verdict crosses back into the tab. The classifier never receives DOM objects.
chrome.runtime.onMessage.addListener((request: unknown, sender, reply) => {
  if (sender.id !== chrome.runtime.id || typeof request !== "object" || !request ||
      !("type" in request) || request.type !== "paragraph" || !("text" in request)) return;
  const { text } = request;
  if (typeof text !== "string" || !text.length || text.length > maxCharacters) return;
  void readPower().then(enabled => {
    if (!enabled) return reply(null);
    const value = score(text);
    reply(Number.isFinite(value) && Number.isFinite(threshold) ? value >= threshold : null);
  }).catch(() => reply(null));
  return true;
});
