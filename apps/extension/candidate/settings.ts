export const maxCharacters = 32_000;

// Missing on a new install. A malformed saved preference must never turn scanning on.
export async function readPower(): Promise<boolean> {
  const { enabled } = await chrome.storage.local.get({ enabled: true });
  return enabled === true;
}

export function watchPower(render: (enabled: boolean) => void) {
  let awaitingInitial = true;
  const refresh = (changes: Record<string, chrome.storage.StorageChange>) => {
    if (!changes.enabled) return;
    awaitingInitial = false;
    render(changes.enabled.newValue === true);
  };
  chrome.storage.local.onChanged.addListener(refresh);
  void readPower().catch(() => false).then(enabled => {
    if (awaitingInitial) render(enabled);
  });
  return () => {
    awaitingInitial = false;
    chrome.storage.local.onChanged.removeListener(refresh);
  };
}
