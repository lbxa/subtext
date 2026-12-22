---
name: security-best-practices
description: Use only when explicitly asked for secure-by-default implementation or a security review of O's TypeScript, React Native, Astro, Strapi, NestJS, GraphQL, Drizzle, or Python code.
---

# O Security Review

Ground every finding in repository evidence and current authoritative framework guidance. Prioritize exploitable behavior over generic hardening lists.

## High-Risk Surfaces

- JWT access and refresh-token handling in the NestJS API.
- GraphQL authorization, input validation, query cost, and error exposure.
- Drizzle queries, migrations, tenant or ownership filters, and secret handling.
- Mobile token storage, deep links, logs, and network trust.
- Strapi administration, upload providers, roles, plugins, and public content APIs.
- Python model inputs, serialized artifacts, external requests, and environment configuration.

## Method

1. Define scope, entry points, data sensitivity, and attacker access.
2. Trace untrusted input to authorization decisions, storage, external calls, and output.
3. Confirm controls in code and configuration; do not infer them from names.
4. Rank findings by impact and realistic exploitability.
5. Recommend the smallest secure fix and a regression check.

Never print secrets or copied environment values. Do not report style preferences as vulnerabilities, and do not change authentication or authorization behavior without explicit scope.
