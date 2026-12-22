---
name: avoid-useless-wrappers
description: Use when O work adds or extracts a helper, service, adapter, factory, hook, module, or package and the abstraction must justify its ownership or reuse.
---

# Avoid Useless Wrappers

Keep code at its call site unless extraction provides at least one concrete benefit:

- Two or more real production callers.
- Ownership of a domain invariant, lifecycle, policy, or side effect.
- Isolation of an external service, database, platform, or test boundary.
- Removal of complex duplication that would otherwise drift.
- A public package contract that consumers should depend on.

Reject pass-through services, one-call helpers, generic repository wrappers, and `libs/` packages created only to make code look organized. Existing NestJS providers and `@o/ddd` patterns do not justify another layer by themselves.

When reviewing an abstraction, ask where it is called, what decision it owns, and whether inlining improves readability. Prefer deletion or inlining when the answers are weak.
