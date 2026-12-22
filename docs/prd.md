# Subtext product requirements

**Design draft · 21 December 2026**  
**First release** · Free, open-source Chrome extension for English prose, with local inference on CPU

A reader opens an article. Subtext automatically highlights passages that likely came from a generative model. The reader can see where the writing changes from one model to another, zoom in to individual tokens or switch Subtext off everywhere. A highlight is an estimate. It cannot establish who wrote a passage.

**Try the [interactive design](../apps/extension/design/index.html)** after running `bun run design`. The sample uses fixed predictions. The default extension measures a selection on click. The [research build](research.md) runs an offline paragraph classifier automatically. It exceeded the human false-positive limit and remains outside the release path.

The first engineering deliverable is a dataset builder and an exportable reference detector. Success requires replaying a dataset from pinned inputs, tracing each token to authorship evidence, locating generated passages on unseen pages and meeting the human false-positive limit with the actual offline Chrome package.

## Experience in Chrome

**Subtext starts On.** Request ordinary HTTP and HTTPS page access at installation. Analyze eligible English prose automatically on load and as the page changes. Honor Chrome’s site restrictions. The toolbar opens a popup with one large power switch and a three-way mode selector. Selecting text plays no part in starting a scan.

| Mode | What readers see |
| --- | --- |
| Fine | Adjacent tokens that meet the detection threshold form a continuous mark. Leave gaps where the evidence stops. |
| Medium | Mark a sentence when the sentence as a whole has enough evidence. This is the proposed default. |
| Coarse | Mark a paragraph when the paragraph as a whole has enough evidence. A short insertion alone must never color the surrounding paragraph. |

Keep token scores for all three modes. Calibrate each display rule separately. Preserve conflicting family boundaries within a qualifying unit. An apricot Claude passage and a jade GPT passage can share a paragraph. Keep unmarked text as the site rendered it. Use a neutral mark when generation is likely but the family is uncertain. The [overlay design](overlays.md) describes company colors, accessible themes, scheduling and large-page tests.

| Situation | Required behavior |
| --- | --- |
| Reader switches Off | Clear Subtext marks and labels across open tabs, cancel pending work and stop observing changes. Stay Off after navigation and browser restarts. |
| Reader switches On | Resume eligible open pages from their current text. Restore the last mode. |
| Reader changes mode | Redraw from local scores. Leave the page selection, scroll position and links intact. |
| No region qualifies | Leave the page alone. An empty result cannot certify human authorship. |
| Too little evidence, unsupported language or incomplete scan | Use the popup status line to distinguish these cases from a completed scan. Avoid page banners. |
| Text changes or access ends mid-scan | Remove invalid marks and reject stale results. A restricted page stays untouched. Never send text to a remote fallback. |

Persist only the power state and mode locally. Keep text and scores in memory for the current page. Exclude hidden text, passwords, forms and editable areas. Never include page content in telemetry, storage or error logs. Leave host text nodes intact. Identify each mark in words as well as color.

The first release covers English web prose. OCR, other languages and a store submission are separate work. Exact versions and AI-assisted labels require their own evidence before display.

## Delivery plan

Each milestone ends with evidence that a reviewer can inspect. The owner signs off on major changes to the stack, sources, model, budget and scoring rules.

| Milestone | Deliverable | What decides whether to proceed |
| --- | --- | --- |
| **M1 · Source contract** | Build canonical documents from a pinned local snapshot. Produce a release manifest, Parquet, a permitted JSONL view and an audit. | Pass the [four-record replay and failure cases](data-contract.md#m1-acceptance-test). Review the first real source separately. |
| **M2 · Pilot** | Build the modeling corpus and separately freeze the [expanded human sample](#targets-after-review-and-deduplication). | Account for every input, rejection, transformation and charge. Complete the review sample. Explain quota gaps and obtain approval for changes. |
| **M3 · Baselines** | Compare a lexical baseline and small token classifier on the same groups. Export a candidate and run an early CPU browser test. | Show detection quality, false positives, attribution coverage, package size, memory and latency together. Use the results to choose a backbone, tokenizer and window policy before expanding collection. |
| **M4 · Confirmation data** | Expand to 250,000 modeling documents. Acquire fresh human controls and reserve challenge groups, then audit new or changed records. | Verify independence, rights and sample sizes after filtering. Report any groups lost to overlap. |
| **M5 · Offline candidate** | Calibrate and freeze the quantized bundle. Test the exact Chrome package with external traffic blocked. | Pass the [release checks](evaluation.md#release-checks) on agreed hardware. Disable optional labels that lack evidence. |
| **M6 · Release** | Prepare only authorized artifacts, notices, dataset and model cards, scorecards and a rollback package. | Reproduce the dataset, verify bundle checksums and rehearse withdrawal and rollback. Obtain approval before distribution or benchmark submission. |

## What crosses the browser boundary

```mermaid
flowchart TD
    subgraph Build[Developer environment]
        R[Reviewed snapshots and rights] --> G[Group originals and reserve holdouts]
        G --> D[Construct documents and evidence spans]
        J[Recorded generation responses] --> D
        D --> A[Audit and freeze canonical dataset]
        A --> T[Train on train groups]
        T --> V[Select with development groups]
        V --> Q[Export and quantize]
        Q --> C[Fit thresholds on calibration groups]
        C --> B[Package candidate]
        B --> E[Evaluate frozen candidate on untouched tests]
    end
    E -->|Approved release| P[Versioned extension package]
    subgraph Chrome[Reader device]
        P --> W[Local tokenizer and CPU inference]
        X[Eligible page changes while On] --> W
        W --> H[Token scores in page memory]
        H --> M[Fine, Medium or Coarse highlights]
    end
```

The extension ships the inference runtime, quantized model, tokenizer, vocabulary, label taxonomy, preprocessing and window rules, calibration, thresholds, compatibility metadata, checksums, notices and model card. The model manifest links to the exact dataset and calibration versions. Deliver updates through extension releases. Keep corpora, generation records and provider credentials on the development side.

The approved [workspace layout](../AGENTS.md#monorepo) separates contracts, pipeline, training, evaluation and Chrome. Use SQLite for resumable generation jobs and Parquet for bulk analysis. In Chrome, a content script keeps the text-node map and applies CSS highlights. A dedicated worker in an offscreen document runs bundled ONNX Runtime Web on CPU WASM. Return offsets and scores. Measure rectangles in the page only when needed. Profile the CPU path before adding custom WASM kernels or optional GPU support.

## Corpus and evidence

### Targets after review and deduplication

The approved pilot and release each reserve **250,000 independent human controls** outside the usual split. The [1% human false-positive limit](evaluation.md#human-false-positives) applies across all three modes. Any AI mark counts, including an unattributed one. These are collection targets. Sources and spending require separate approval.

| Cohort | Pilot | V1 |
| --- | ---: | ---: |
| Approved human source documents, one per modeling group | 5,000 | 50,000 |
| Fully generated documents | 10,000 | 100,000 |
| Mixed or substantially edited documents | 10,000 | 100,000 |
| **Modeling subtotal** | **25,000** | **250,000** |
| Additional fully human controls, one per independent group | 250,000 | 250,000 fresh |
| **Total documents per round** | **275,000** | **500,000** |

Apply the 65% training, 10% development, 5% calibration and 20% test split to modeling groups only. V1 can retain eligible pilot modeling groups in their original partitions. Count each group once, even when it produces many variants. Group parents, derivatives, exact copies and confirmed near duplicates before creating new variants. Repeat the audit after augmentation. Report group, document and token counts separately.

Keep control groups out of generation, training, development and calibration. Never reuse pilot controls for V1 confirmation. The two rounds require **500,000 distinct control groups** in addition to the modeling groups. Freeze a representative sample after eligibility and overlap checks. Replace exclusions before scoring with new independent groups. If the eligible sample falls short, report the deficit and hold the release. Keep separate adversarial challenges and external benchmarks outside the totals.

- **Human writing.** Cover articles, blogs, technical and educational explanations, forums, reviews, fiction and short posts. Mix documented older prose with contemporary work acquired under appropriate terms. Include difficult controls such as formal, formulaic, terse and non-native English. A date alone cannot resolve uncertain authorship.
- **Generation.** Evaluate GPT, Claude, Gemini, DeepSeek, Qwen and Llama as candidate families. Target at least eight domains and 10,000 distinct fully generated examples per supported core family for V1. Vary verified snapshots, lengths, topic briefs, prompts and registers. Keep prompt style and insertion position independent of generator identity.
- **Mixed writing.** Include insertions in both directions, continuations, multiple generators, verified rewriting, collaborative edits and paraphrases. Target at least 20% of mixed documents with sub-sentence insertions and at least 10% with multiple known AI families. These cohorts may overlap. Include human-only pages with natural changes in style.
- **Attribution.** Preserve the difference between direct generation, substantial editing and uncertain origin. Preserve verified copied passages. Report results for 1–9, 10–49, 50–149 and 150+ words. Neither an automated detector nor a text diff supplies ground truth.

### Source and cost controls

The [source contract](data-contract.md#what-the-builder-accepts) applies to each revision. [Common Pile](https://huggingface.co/datasets/common-pile/raw_v0.1_parquet) subsets and contributor records are possible human inputs. [Detect-AI](https://huggingface.co/datasets/Majkel1337/Detect-AI) and [TXD-22](https://data.mendeley.com/datasets/prcjcggtjf/1) are candidates for classification or source metadata. [Graphite’s research](https://graphite.io/research/ai-tells) can inform lexical experiments. Each source needs separate review. Record permission for the backbone, tokenizer and inference dependencies too.

**Reserve LLMTrace for independent evaluation.** Exclude Detection and Classification records and their relatives from model construction, seed selection and calibration. Verify the evaluation adapter against the official English intervals after reviewing the selected revision. Keep the [external comparisons](evaluation.md#external-comparisons) separate from development scores.

For paid generation, require an approved account, provider terms, seed permissions and spending limit. Bind each job to the source group, seed, prompt revision, model snapshot, decoding parameters and sample number. Record requested and returned identity, time, tokens, cost and response checksum. Store the permitted original response before cleanup. Keep refusals and unusable results in the rejection counts.

Reserve estimated maximum spend before dispatch. Count outstanding reservations against the cap. Reconcile actual costs on completion. A timeout after dispatch leaves the charge uncertain. Hold the reservation until reconciled or explicitly reviewed. Reuse completed responses on replay. An unavailable response must surface as a missing input, never trigger an automatic paid replacement.

### Audit before training

Every accepted record must have a valid schema and lineage, approved rights for its use, verified span coverage and a consistent partition. Require zero known cross-split parent, exact-copy or flagged near-duplicate leaks. Quarantine unresolved cohorts. Publish counts by source, label, domain, length, language, family, revision and evidence tier, including rejection reasons and privacy filtering.

Review at least 500 stratified pilot documents and 1,000 new or changed V1 documents. Double-check at least 20% independently. Oversample short regions, rare versions, difficult controls and aligned edits. Adjudicate disagreements and report intervals and agreement by evidence tier. Target at least 99% correctness for exact constructions and 95% for supervised alignment-derived labels. Re-audit failing cohorts before inclusion.

## Training and release

1. **Establish a cheap baseline.** Compute word, character n-gram, bigram and trigram frequencies from approved training data alone. Preserve counts, denominators, smoothing and minimum support by domain and generator. Compare a Bayesian or logistic baseline with the encoder, then test whether adding lexical features helps on identical examples.
2. **Project the [canonical records](data-contract.md#canonical-records) onto tokens.** Pin the tokenizer revision and export IDs, attention masks, offsets, per-head labels and loss masks. The [initial experiments](../configs/training.toml) compare 256 and 512 tokens with 64 tokens of overlap and seed 42. Mask boundary-crossing, special and padding tokens. Merge window predictions before counting each token once.
3. **Separate the decisions.** Train authorship, family and optional revision predictions independently. Mask unresolved labels for each head. A family-level label cannot supervise a revision. Learn abstention and thresholds from calibration data only after selecting the candidate. Keep public AI-assisted labels off until a verified pilot supports a precision and coverage requirement.
4. **Test the actual package.** Compare full precision and quantized results on the same groups. A failed human false-positive check blocks distribution. A weak family or revision head stays disabled. Confirm offline behavior, resource use and exact highlights in Chrome. Report external benchmarks separately, with RAID the first public ranking target.
5. **Maintain the release.** Review source and model registries monthly and when a major family changes. Reserve a new version holdout before retraining. Compare against the deployed package and maintain a withdrawal path for affected records, derivatives and weights.

## Decisions still needed

| When | Owner decision | Evidence to review |
| --- | --- | --- |
| Before the first real import | Source revision, approved uses and scope of the sample | Rights evidence, grouping keys, offset checks and exclusion inventory |
| Before generation | Providers, snapshots and budget | Terms, expected token volume, price ceilings and unresolved-charge handling |
| Before scaling | Backbone, tokenizer, context length and supported families | Paired pilot accuracy, attribution coverage, CPU measurements and redistribution terms |
| Before frozen evaluation | Reference laptop, mode aggregation, operating thresholds and optional labels | Calibration report, cohort sizes, leakage audit and a reproducible browser run. The human false-positive rule is fixed. |
| Before publication | Release contents, license, benchmark submission and rollback version | Signed-off scorecard, required notices, reproducible manifest and withdrawal rehearsal |

This document describes the product and delivery sequence. The [data contract](data-contract.md) specifies ingestion and replay. The [evaluation protocol](evaluation.md) owns measurement definitions, provisional numerical targets and benchmark-specific comparisons.
