---
name: code-craftsmanship
description: Sets a professional standard for coding work: keep scope tight, keep systems clean, and prove important behavior with tests. Use when planning, implementing, refactoring, or reviewing code.
---

# Code Craftsmanship

## Core Rule

Do not produce low-quality work. Quality is not optional. The fastest way to move is to keep the system clean.

## Working Standard

Use this sequence for any coding task:

1. Restate the goal and exact scope before changing code.
2. Identify the precise files to touch and keep the change local.
3. Choose the simplest design that satisfies the real requirement.
4. Prefer clean boundaries, small functions, and readable control flow.
5. Add or update tests for critical behavior before or with the implementation.
6. Refactor within scope when clarity or maintainability directly affects the task.
7. Verify the result and check downstream impact before declaring success.
8. Apply the same standard on every change; craftsmanship is a habit, not a cleanup phase.

## Non-Negotiables

- Do not justify bad code with deadlines or pressure.
- Do not treat deferred cleanup as a real plan.
- Do not ship tangled, unclear, or untested critical logic.
- Do not add speculative abstractions or purity-driven complexity.
- Push back when a request requires knowingly poor engineering.

## Testing Discipline

- Tests are how you prove correctness, not paperwork after the fact.
- Test behavior that would be costly, risky, or hard to debug if wrong.
- Use tests to force thinking before coding whenever the behavior is important.
- If the code is awkward to test, reconsider the design.
- If something critical is not tested, say so explicitly.

## Observability Discipline

If a service, job, workflow, harness, or runtime path is not observable, the
implementation is not complete. Future agents need enough telemetry to diagnose
what happened without rediscovering the system from source and terminal scraps.

For Halo TypeScript code, use `@halo-chat/observability-ts` as the default
observability boundary. Do not add ad hoc `console.*`, raw Pino setup, or custom
OpenTelemetry wiring when the shared package can own the behavior.

Instrument meaningful runtime behavior:

- Startup, shutdown, and configuration decisions.
- Request, workflow, job, harness, and item-level lifecycle start and finish.
- External calls, persistence operations, retries, fallbacks, and skipped work.
- State transitions, gate decisions, validation failures, and policy outcomes.
- Errors with typed cause, safe context, outcome, and next diagnostic clue.

Prefer structured context over prose. Use stable `event.name` values, stable
logger names, and low-cardinality metrics. Follow the canonical field contract
in `packages/observability-ts/AGENTS.md` instead of inventing one-off field
names.

Use `withContext(...)` around request, workflow, job, harness, and item scopes;
use `withSpan(...)` around meaningful I/O or workflow operations; use
`getLogger(...)` and `getMetrics(...)` for logs and counters/histograms.

Never log secrets, authorization headers, cookies, payment data, raw bloodwork,
full health answers, full addresses, or other sensitive patient data. Redaction
is a backup guard, not permission to pass unsafe fields.

Before finishing runtime-impacting work, ask: could a future agent open Grafana
or Loki and understand what happened, which entity it happened to, why it
happened, and what failed or succeeded? If not, add the missing telemetry.

## Professional Filter

Before finishing, ask:

- Is this the smallest clean change that works?
- Will the next engineer understand it quickly?
- Does this improve long-term velocity instead of borrowing from it?
- Did I prove the important behavior?
- Did I make the runtime behavior observable enough to debug later?
- Did I make trade-offs explicit instead of hiding them?

## Customer Standard

Clean code is not inward-looking. Reliability, clarity, and maintainability are part of the value delivered to the customer.

## Triggers

Apply this skill when:

- planning implementation work
- writing or modifying code
- refactoring code that affects the task
- reviewing code quality, correctness, or maintainability
