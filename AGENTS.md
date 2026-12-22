# Subtext

Subtext is building an offline Chrome detector for English prose. The default extension measures selected text. The separate [research build](docs/research.md) has a trained paragraph classifier that failed the human false-positive target. Keep it out of production. Run the data pipeline and training on developer machines. Keep page text, tokenization, inference, calibration and highlighting on the user's device.

Get the project owner's sign-off before adopting a major stack, model, data source or evaluation change. A source in the PRD is a candidate. Confirm the revision, rights and intended use before ingestion. Do not start paid generation or submit benchmark results without approval.

The @README.md contains more context around the project's objectives and roadmap. Follow the [product requirements](docs/prd.md) for approved behavior, [data contract](docs/data-contract.md) for ingestion and [evaluation protocol](docs/evaluation.md) for release checks. Keep proposed thresholds and experiments distinct from measured results.

## Default coding skills

Read and apply [$immutability](.agents/skills/immutability/SKILL.md) and [$parse-dont-validate](.agents/skills/parse-dont-validate/SKILL.md) by default when designing, writing, refactoring or reviewing code across this repository.

### Python type safety

- Annotate parameters, return values and fields. Use precise types for closed sets such as authorship labels and dataset splits. Narrow unknown inputs from `object` and keep `Any`, unchecked casts and blanket type ignores out of domain code.
- Parse external inputs at the boundary. Reject malformed records before performing side effects. Return a typed value that preserves the checks and require it downstream. For example, training code should accept a `TrainingConfig` produced by `load_config`.
- Prefer frozen dataclasses with immutable fields. Copy mutable inputs into owned, immutable values before storing them. Keep mutation local to construction and return new values for updates.
- Test that parsers reject invalid inputs, that changing a caller's nested collection cannot change the parsed value, and that updates preserve the original.

## Monorepo

Run commands from the repository root. The four Python packages share one [uv workspace](https://docs.astral.sh/uv/concepts/projects/workspaces/), `uv.lock` and `.venv/`. Each member owns its `pyproject.toml`, `src/subtext_*/` and `tests/`. Declare cross-package imports as workspace dependencies. The extension and website share the Bun workspace and root `bun.lock`.

| Path | Responsibility |
| --- | --- |
| `packages/contracts/` | Validate canonical spans and map Unicode code point boundaries to UTF-8 and UTF-16. |
| `packages/pipeline/` | Audit source groups across sharded Parquet with Polars. Add ingestion and the SQLite generation ledger here. |
| `packages/training/` | Validate [training settings](configs/training.toml) and fit the portable lexical classifier. Keep neural training in the optional `model` extra. |
| `packages/eval/` | Align predictions by document ID, score synthetic token labels and check the human false-positive limit. Add benchmark adapters here. |
| `apps/extension/` | Build the Manifest V3 extension with strict TypeScript. Keep browser checks in `browser/` and fast tests in `tests/`. |
| `apps/extension/design/` | Preview the popup and overlays on a synthetic article. Keep all example predictions out of the extension build. |
| `apps/extension/candidate/` | Build the local research detector with `bun run build:candidate` after training. Test it with `bun run test:candidate`. |
| `apps/website/` | Display the benchmark results in React. Keep only aggregate metrics and Matplotlib SVGs in `figures/`. |
| `fixtures/` | Share synthetic offset cases across Python and TypeScript. Keep reviewed scoring inputs and expected counts here. |
| `scripts/check.py`, `.codex/hooks.json`, `tests/` | Run and test the same local checks manually and at Codex Stop. |
| `.agents/skills/` | Reuse relevant guidance. Verify commands against this workspace because some skills describe other projects. |

## Setup and checks

Use uv 0.14.0, CPython 3.14.11 (`.python-version`) and Bun 1.5.0 (`.bun-version`). These commands assume a POSIX shell. If this checkout has local tools in `.tools/bin/`, prepend that directory to `PATH` for direct uv and Bun commands. The check script does this automatically.

```sh
export PATH="$PWD/.tools/bin:$PATH"
uv sync --locked --all-packages
bun install --frozen-lockfile
python3 scripts/check.py
python3 scripts/check.py --full
```

The fast command runs Python tests, the synthetic scorer and Bun tests offline. The full command also checks lockfiles, lint, formatting and TypeScript, then builds `apps/extension/dist/` and `apps/website/dist/`. Run it before merging. For a machine that needs the training and export libraries, use `uv sync --locked --all-packages --extra model`. The baseline config compares 256 and 512 tokens with 64 tokens of overlap, seed 42 and a mask for tokens that cross span boundaries. The backbone and tokenizer remain open.

Review and trust the project [Stop hook](.codex/hooks.json) in Codex Settings → Hooks or via `/hooks` in the CLI. [Codex requires review](https://developers.openai.com/codex/hooks/) for new or changed hook definitions. A failed check asks for one repair and runs again. A second failure surfaces a warning. Report unresolved failures and keep the manual check failing until the cause is fixed. Never update a fixture just to silence a failure.

## Chrome

The [product design](docs/overlays.md) starts On with HTTP and HTTPS access requested at installation. Honor Chrome’s site restrictions. Use one global power switch and Fine (token), Medium (sentence) and Coarse (paragraph) modes. Switching modes reuses local token scores. Off stops work and clears results across tabs. Never simulate detection on a reader’s page.

Run `bun run design` and open the [interactive preview](apps/extension/design/index.html) in Chrome. After `bun run browser:install`, use `bun run test:design` for the isolated preview check and `bun run bench:overlays` for the [synthetic rendering experiment](docs/overlays.md#rendering-experiment). The article, attribution examples and theme controls are for design review only.

### Current layout diagnostic

Run `bun run build` and load `apps/extension/dist/` as an unpacked extension. Select prose on a normal webpage and click the action. The badge counts text rectangles and the tooltip reports code points. Clear the selection and click again to remove the highlight. The diagnostic uses `activeTab` and `scripting`, with no persistent host access.

For the separate browser check, run `bun run browser:install` once to install the pinned Chrome for Testing locally. Then run `bun run test:browser` to build and exercise the toolbar action offline in a temporary profile.

Keep text-node mapping, CSS Custom Highlights and batched `Range.getClientRects()` reads in the content script. Plan to bundle the tokenizer, calibration, quantized ONNX model and [ONNX Runtime Web](https://onnxruntime.ai/docs/tutorials/web/deploy.html) in the extension. Run CPU WASM in a dedicated worker hosted by an extension offscreen document. Profile before adding custom Rust/WASM or an optional GPU backend. Never fetch code, model files or page analysis from a server.

### Debugging with Chrome DevTools MCP

[Project config](.codex/config.toml) starts the [pinned server](https://github.com/ChromeDevTools/chrome-devtools-mcp) in trusted Subtext checkouts. The [launcher](apps/extension/browser/devtools.sh) uses Node.js and the same Chrome for Testing binary as Playwright. It opens a disposable headless profile with extension tools enabled, usage reporting off and CrUX URL sharing off. Use synthetic pages and keep personal browsing sessions separate. Leave interactive traces out of the Stop hook.

1. After setup and `bun run browser:install`, run `bun run build`. Check `/mcp` in Codex for `chrome-devtools`.
2. Serve the fixture with `python3 -m http.server 8000 --bind 127.0.0.1 --directory apps/extension/browser`. Use `install_extension` with the absolute path to `apps/extension/dist/`. After a rebuild, use `reload_extension` with the ID from `list_extensions`.
3. Open `http://127.0.0.1:8000/selection.html` with `new_page`. Select the paragraph with `evaluate_script`, then call `trigger_extension_action`. Expect three ranges in `CSS.highlights.get("subtext-selection")`. Use `list_pages` to find the extension service worker.
4. To profile a click, start `performance_start_trace` with reload and automatic stop disabled. Trigger the action, then use `performance_stop_trace` with an absolute path under `scratch/`. Check page and worker requests separately. Stop the local server when done. See the [tool reference](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/main/docs/tool-reference.md) for parameters.

## Benchmark website

Run `bun run website` to build the report and serve it at [127.0.0.1:3000](http://127.0.0.1:3000). For offline use, run `bun run build:website` and open `apps/website/dist/index.html`. Both use the saved [figures](apps/website/figures) and work without training data, model files or Python research dependencies.

After [reproducing the comparison](docs/research.md#reproduce-the-comparison), run `bun run plots` to refresh the original aggregate JSON and both sizes of each SVG. [The generator](scripts/plot_benchmarks.py) checks the original run against saved reports and the follow-up figures against the counts in [recall.json](apps/website/figures/recall.json). Keep raw documents, individual predictions and models out of the site. Preserve the distinction between whole-document results and the separate release checks.

## Data and evaluation

The [first detector experiment](docs/research.md) has separate approval for local research only. Use `uv sync --locked --all-packages --group research` for its optional tools. The approved inputs are the pinned GPTTrace permissive training shard, GPTTrace Ettin-150M v5e reference and LLMTrace Detection test file in that report. The [follow-up](docs/recall.md) adds the pinned MAGE train and validation files, Tabularis and Oxidane models, Wizard Boxer paired data and v0.3.1 neural reference with the ModernBERT tokenizer, and two LLMTrace evaluation pools. Keep snapshots, weights, scores and the research build local. Never use LLMTrace for training or threshold selection, including the file named `train.jsonl`. All three files have been evaluated. Reserve fresh groups for independent confirmation of further changes.

Use half-open Unicode code point offsets in canonical records. Translate into UTF-16 at the browser boundary. Preserve the mapping when transforming text. Distinguish verified AI edits from direct generation, and mask unknown origins.

Keep each source group and all derivatives in one partition. Reserve LLMTrace for independent evaluation. Reserve external test groups before training. Use development examples for iteration and a separate calibration set for threshold selection. Never tune on frozen test results.

Use 250,000 independent human controls in the pilot and a fresh 250,000 in V1. Count any AI mark across the three modes once per document. Block release if the [one-sided 95% Wilson upper bound](docs/evaluation.md#human-false-positives) exceeds 1% or the run is incomplete. Keep real controls, benchmark data and browser timing out of the Stop hook.

## Scratch space

Use `scratch/` (git-ignored, at repo root) for temporary scripts, scratch files, and throwaway experiments. Do not commit files from this directory.
