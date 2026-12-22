---
name: security-threat-model
description: Use only when explicitly asked to threat-model O or a specific O app, service, integration, or data flow using repository evidence, trust boundaries, attacker goals, and prioritized mitigations.
---

# O Threat Model

Produce a concise repository-grounded threat model. Read `references/prompt-template.md` for the output contract and `references/security-controls-and-assets.md` for calibration.

## Workflow

1. State scope, deployment assumptions, exclusions, and evidence paths.
2. Map components, entry points, data stores, identities, and external services.
3. Describe concrete trust-boundary crossings, protocols, validation, and authorization.
4. List sensitive assets and realistic attacker capabilities.
5. Write a small set of end-to-end abuse paths tied to assets and boundaries.
6. Rank likelihood and impact with short evidence-based reasoning.
7. Map each mitigation to an owner and the narrowest code or configuration location.

Pay particular attention to mobile clients crossing into GraphQL APIs, JWT refresh flows, Strapi administration and uploads, PostgreSQL ownership controls, generated GraphQL contracts, and the Python recommendation service.

Do not claim controls that were not found. Mark unknowns and assumptions explicitly, and distinguish runtime threats from development or CI risks.
