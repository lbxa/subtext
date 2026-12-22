---
name: push
description: Use when asked to push the current O branch and create or update its GitHub pull request.
---

# Push O Changes

1. Confirm `gh auth status`, branch, remote, working tree, and intended commits.
2. Run `pnpm run verify`; do not publish a known-broken branch without explicit direction.
3. Push with upstream tracking when needed.
4. If rejected for branch drift, use the `pull` skill and verify again.
5. Create or update the pull request with a concise summary, rationale, and validation.
6. Report the PR URL and any remaining checks or risks.

Use `--force-with-lease` only after intentional history rewriting. Never switch remotes, protocols, or credentials as an authentication workaround.
