---
name: entropy-reducer
description: Run after O repository changes and before final responses to inspect the current diff for duplicated helpers, guessed data shapes, avoidable dependencies, boundary drift, or cleanup caused by the work.
---

# O Entropy Pass

Inspect the current diff and nearby touched code. This is a small safety pass, not permission for a broad refactor.

## Required Checks

1. Reuse an existing `libs/` package or platform utility when it already owns the behavior.
2. Validate external, environment, GraphQL, HTTP, and persistence data at the boundary instead of probing unknown shapes.
3. Remove pass-through wrappers and speculative abstractions introduced by the change.
4. Keep package dependencies declared and architecture boundaries clean.
5. Remove stale project names, package-manager commands, dead configuration, and copied absolute paths in touched files.
6. Make only small safe fixes directly caused by the current work.

If a larger cleanup is warranted, leave it out of scope and report the exact follow-up location and risk.

The final response must contain one line beginning with `Entropy pass:` and state either the cleanup performed or that no additional safe cleanup was needed.
