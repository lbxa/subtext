---
name: turborepo
description: Use when changing O's turbo.json, package task graph, caching, filters, boundaries, workspace package dependencies, or deterministic monorepo verification.
---

# Turborepo in O

Use current Turborepo documentation through Context7 before changing CLI or configuration behavior.

## Repository Contract

- Package manifests own task implementations.
- Root scripts delegate orchestration to Turbo.
- `turbo.json` owns task dependencies, cache inputs, outputs, and environment declarations.
- `pnpm run boundaries` rejects cross-package imports missing from the importing manifest.
- `pnpm run verify` runs boundaries plus build, lint, typecheck, and test; network-dependent doctor tasks remain separate.

## Workflow

1. Identify the owning package and its direct dependencies.
2. Add or change the package script before changing root orchestration.
3. Declare every imported workspace or external package in that package manifest.
4. Add accurate outputs only for files the task writes; leave side-effect-only tasks uncached.
5. Declare environment inputs that affect task results.
6. Use `--filter` for focused checks, then run boundaries and the full gate.

Do not hide application logic in root scripts, duplicate commands across packages, use filesystem-relative imports across package boundaries, or silence boundary findings with configuration exceptions when a manifest dependency is the correct fix.
