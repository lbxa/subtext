function showDiagnostic(tabId: number, text: string, details: string) {
  void chrome.action.setBadgeText({ tabId, text });
  void chrome.action.setTitle({ tabId, title: `Subtext layout diagnostic — ${details}` });
}

chrome.action.onClicked.addListener(async ({ id }) => {
  if (id === undefined) return;
  try {
    await chrome.scripting.executeScript({ target: { tabId: id }, files: ["content.js"] });
  } catch {
    showDiagnostic(id, "!", "unavailable on this page");
  }
});

chrome.runtime.onMessage.addListener((message, sender) => {
  const tabId = sender.tab?.id;
  if (tabId === undefined || message?.type !== "subtext-layout") return;
  const { codePoints, rectangles } = message;
  if (!rectangles) {
    showDiagnostic(tabId, "", "select text, then click to measure it");
    return;
  }
  const badge = rectangles > 999 ? "999+" : String(rectangles);
  showDiagnostic(tabId, badge, `${codePoints} code points, ${rectangles} text rectangles`);
});
