#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
if [ ! -x node_modules/.bin/chrome-devtools-mcp ]; then
  echo 'Run bun install --frozen-lockfile at the repository root first.' >&2
  exit 1
fi

# Use the same Chrome for Testing binary as the offline browser check.
chrome=$(PLAYWRIGHT_BROWSERS_PATH=0 node -p "require('playwright-core').chromium.executablePath()")
if [ ! -x "$chrome" ]; then
  echo 'Run bun run browser:install at the repository root first.' >&2
  exit 1
fi

exec node_modules/.bin/chrome-devtools-mcp \
  --executable-path="$chrome" \
  --headless --isolated --category-extensions \
  --no-usage-statistics --no-performance-crux \
  --filesystem-root="$PWD/dist" --filesystem-root="$PWD/../../scratch"
