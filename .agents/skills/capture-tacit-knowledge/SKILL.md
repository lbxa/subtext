---
name: capture-tacit-knowledge
description: Use when O work reveals durable repository decisions, constraints, ownership, operational rules, integration quirks, or rejected alternatives that future agents cannot infer safely from code.
---

# Capture O Knowledge

Capture only durable, non-obvious knowledge that prevents future rediscovery.

## Destination

1. Update the nearest existing package README for package-owned decisions.
2. Use `docs/` for cross-package architecture or operations.
3. Update `AGENTS.md` only for repository-wide agent instructions.
4. Do not create a new document for transient status or obvious implementation detail.

Record the decision, rationale, scope, and any rejected alternative that matters. Keep notes short and link to the owning command, manifest, schema, or code path.

Never capture secrets, copied environment values, speculation, conversational history, or a duplicate of information already encoded by tests and configuration.
