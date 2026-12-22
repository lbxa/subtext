// Only loaded in a disposable offline profile. This tests rendering, never authorship.
let held: Array<() => void> = [];
let forbidden = false;
chrome.runtime.onMessage.addListener((request, _sender, reply) => {
  if (request.type === "release") {
    held.forEach(deliver => deliver());
    held = [];
    reply(true);
  } else if (request.type === "status") {
    reply({ pending: held.length, forbidden });
  } else if (request.type === "paragraph") {
    if (request.text.startsWith("Delayed")) {
      held.push(() => reply(true));
      return true;
    }
    if (request.text.startsWith("Forbidden")) forbidden = true;
    reply(request.text.startsWith("At the landing"));
  }
});
