---
name: commit
description: Use when asked to commit O repository changes or prepare a commit message from the current session and working tree.
---

# Commit O Changes

1. Inspect `git status`, unstaged diff, staged diff, and recent commit style.
2. Separate unrelated user work; never stage it implicitly.
3. Run the narrowest relevant checks and `pnpm run verify` when the full change is ready.
4. Stage only the approved scope.
5. Create an imperative conventional subject of at most 72 characters.
6. Explain material behavior and rationale in the body; include verification.
7. Commit without amending or rewriting history unless explicitly requested.

Do not commit secrets, local environment files, generated caches, build output, or unrelated worktree changes. If the intended scope is ambiguous, stop before staging.
