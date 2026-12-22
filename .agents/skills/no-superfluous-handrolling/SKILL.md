---
name: no-superfluous-handrolling
description: Use when O work may reimplement behavior already provided by a maintained dependency, framework, generated GraphQL contract, shared package, or platform API.
---

# Prefer Owned Capabilities

Before writing infrastructure-like code:

1. Search the workspace for an existing owner.
2. Check the framework or SDK already used by the owning package.
3. Use Context7 for current library or CLI documentation.
4. Compare dependency cost, maintenance, security, and fit.
5. Hand-roll only when the behavior is small, stable, local, and clearer without a dependency.

Prefer Relay generation over manual GraphQL response types, Drizzle over ad hoc SQL mapping where the repository already uses it, class-validator or explicit schemas over property probing, and existing `@o/*` contracts over copied helpers.

Do not add a dependency for a trivial operation, and do not hide a third-party API behind a pass-through wrapper. Any adapter must translate a real boundary or own policy.
