# Evaluating Subtext

The [product requirements](prd.md) distinguish two questions. Did a change break the text mapping or the scorer? How often does the packaged detector make a mistake on unseen writing? Keep the data and reports for those questions separate.

## What runs today

Follow [the workspace setup](../AGENTS.md#setup-and-checks) once. None of these checks downloads models or benchmark text.

The [first research run](research.md) compared a local lexical model with a pretrained reference on LLMTrace. The [follow-up](recall.md) tested new sources, matched pairs and neural references. Keep these observed results separate from release qualification.

| Command | Evidence |
| --- | --- |
| `python3 scripts/check.py` | The same offline tests and scorer as the Codex Stop hook. Fails on the first broken stage. |
| `.venv/bin/python -m subtext_eval fixtures/scoring.json` | One sorted JSON object with the fixture SHA-256, counts, binary token F1 and human document false-positive rate. |
| `python3 scripts/check.py --full` | Fast checks plus lockfile checks, Python lint and formatting, TypeScript checks and extension build. |
| `bun run test:browser` | After `bun run browser:install`, load the unpacked extension in an isolated, offline Chrome profile. Check the toolbar action, original text, highlights across text nodes, rectangle count, clearing and intercepted page requests. |
| `bun run test:design` | Build the separate design preview and check the exact marked phrases, keyboard controls, theme switching, clearing, preservation of host highlights and narrow layout in offline Chrome. |
| `bun run bench:overlays` | After the same Chrome install, measure [highlight registration](overlays.md#rendering-experiment) on a fixed 100,000-word page. Emits JSON with environment, counts, timings and raw samples. |

The [scoring fixture](../fixtures/scoring.json) deliberately has two true positives, two false positives, four true negatives and one false negative. Its token F1 is 4/7. One of two fully human documents is flagged. The scorer counts one unknown and one AI-assisted token separately. Reordering records changes the raw input hash and must preserve the metrics.

The Stop hook has a 20-second check budget and a 30-second outer timeout. It returns the failing stage and the command to reproduce it. On a second failure in the same turn, it warns and stops asking for repairs. The manual command continues to exit nonzero. Review any change to the expected counts independently of the code being tested.

## Adding regression cases

Run on synthetic inputs with known answers. A passing run says nothing about detector accuracy.

- Read [the offset cases](../fixtures/offsets.json) in Python and in the extension tests. At index `i`, each array gives the encoded length of the first `i` Unicode code points. The last entry maps the end of the text. In `“A😀”—B`, the emoji occupies code points `[2, 3)`, UTF-8 bytes `[4, 8)` and UTF-16 units `[2, 4)`. Slicing the original text at those boundaries must recover the same character. Never normalize a string after mapping it.
- Reject incomplete or overlapping span coverage, duplicate IDs and members of the same source group in different partitions. Verify that a deliberately invalid input fails for the expected reason.
- Score fixed predictions that include mistakes. Check the underlying counts, denominators and masked tokens. Run again with records in a different order. Keep performance samples and timestamps out of the deterministic result.
- Treat missing fixtures, mismatched IDs and failed commands as errors. Never silently shrink the sample or replace expected values when a check fails.

## Iterating on a model

Select a small development set by source group, version its manifest and compare the candidate and incumbent on the same examples. Include difficult human controls, mixed passages, short insertions and cases where attribution should abstain. Use different families to develop abstention and to test unseen-family performance. Separate versions and domains by the same principle when claiming performance on unseen versions or domains.

Record the input hashes, code revision and local changes, lockfiles, seed, processing config, tokenizer and model checksums, runtime, calibration artifact and scoring rules. Save predictions keyed by example ID, retain the original labels separately and compute a paired report. Show improvements and regressions by domain and span length. Preserve a failing development case as a regression test only when its terms allow it.

Freeze the document aggregation rule, tokenizer alignment policy, thresholds and release candidate before opening the test partitions. Fit thresholds only on calibration data. Keep benchmark **test** groups and all their derivatives out of training, calibration, prompt design and the development loop. Check exact and near duplicates before generation and after augmentation. Document exclusions and any overlap that could not be ruled out.

If an inspection of pilot test errors informs a change, retain those groups for regression testing and exclude them from the next independent confirmation set. Never move a frozen group into training. Report repeated scores on a previously opened benchmark as historical comparisons.

## Human false positives

**Release is blocked if the one-sided 95% upper confidence bound exceeds 1%.** Apply the rule to the packaged detector with production settings, including the actual rules for forming visible regions. Run the same check in the pilot. Passing the pilot cannot qualify the release.

1. Freeze **250,000 independent, fully human English documents** for the pilot. Draw another 250,000 for V1. Use one eligible document per source group. Exclude shared authors or syndicated works where known, derivatives, prompts, duplicates, prior controls and benchmark relatives. Confirm provenance and document the remaining limits on independence.
2. Define the intended reading population and sampling frame before seeing predictions. Sample from that population, record the inclusion criteria, seed, IDs, group IDs and hashes, then freeze the manifest. Keep deliberately oversampled stress cases separate. Report the mix and intervals by domain, length, date, formal and non-native prose. A large sample cannot correct a biased source.
3. Run Fine, Medium and Coarse on each document using the same frozen token scores. Count a document **once** if any mode displays even one AI mark, including a mark without a family. Publish per-mode counts and their union. Do not average the three rates. Missing, duplicate, truncated or failed results invalidate the run. Never replace failures with clean negatives.
4. Divide the flagged document count by 250,000. Use the upper endpoint of the [one-sided Wilson score interval](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm) with `z = Φ⁻¹(0.95)` and no continuity correction. Compare the unrounded bound with 0.01. Publish both the observed rate and the bound.

| Documents marked in any mode | Observed rate | Upper bound, rounded for display | Outcome of this check |
| ---: | ---: | ---: | --- |
| 2,418 | 0.9672% | 0.999931% | Pass |
| 2,419 | 0.9676% | 1.000338% | Block |
| 2,500 | 1.0000% | 1.033267% | Block |

These are calculated examples. The release sample has yet to be collected. The [scorer](../packages/eval/src/subtext_eval/human_controls.py) joins a manifest of `document_id` and `source_group_id` to per-document scan rows. Each row supplies `document_id`, `complete` and three booleans, `fine`, `medium` and `coarse`. Mark a mode true when it displays any AI highlight. Set `complete` true only after all eligible text in all modes has been evaluated. The scorer checks IDs, counts and the bound. The dataset audit must establish provenance and group independence. The Stop hook runs [synthetic checks](../packages/eval/tests/test_human_controls.py) of this logic.

If a test result guides model selection or threshold changes, retire that sample from independent confirmation. A retry of a broken run must preserve the manifest, model and operating rules. Record the failure and the fix. A modified detector needs fresh confirmation data.

## Proposed scoring rules for review

Lock these definitions before the first model comparison. External benchmarks use their own official rules.

| Unit | Count and denominator |
| --- | --- |
| Display mode | Report the regions actually drawn in each mode separately, including the fraction of human tokens colored inside mixed units. Report the underlying token score once. The human document limit always applies to the union. |
| Token | Combine overlapping windows before scoring once per token. Binary F1 uses direct generation as positive and human as negative. Count assisted, unknown, ambiguous, padding and special tokens separately and exclude them from this binary score. Publish masking and abstention rates. |
| Region | Compare half-open character intervals within one document. Admit edges at IoU ≥ 0.5 and choose the one-to-one assignment with maximum total IoU. Break ties by more matches, then earlier start and end positions. Match before bucketing. For precision divide matched predictions in the bucket by all predictions in it. For recall divide matched references in the bucket by all references in it. |
| Boundary | For each matched pair, report absolute start and end errors separately in words. Pin one word segmentation rule and version for both boundaries and length buckets. Count unmatched regions in precision and recall and publish their number beside the boundary errors. |
| Family | Coverage divides eligible reference regions given a family by all eligible reference regions, including missed detections and abstentions. Among those assignments, precision for a family divides correct assignments by all assignments to it. Freeze the family list and report each denominator. A supported family with no predictions has insufficient evidence and cannot silently drop out of the macro score. |
| Version | Count independent verified reference positives for each version separately from predictions of that version. The former measures sample support. Only the latter supplies the denominator of precision. Report both counts and coverage. |

For example, suppose the detector locates 85 of 100 eligible passages and assigns a family to 60. Coverage is 60%, even if the 25 abstentions were appropriate. Computing 60/85 would hide the 15 missed passages. Include a separate end-to-end count of family claims on unmatched highlights.

## Release checks

Compare the lexical baseline, full-precision encoder and packaged quantized detector on identical inputs. Publish counts, denominators and confidence intervals. Report missing evidence as unevaluated. The human document limit is approved. Other V1 targets remain provisional.

| Question | Measurement and proposed target |
| --- | --- |
| Does the extension highlight human prose? | Pass the [250,000-document human check](#human-false-positives). Also report the fraction of human tokens highlighted. |
| Does it locate AI text? | Binary token F1 ≥ 0.80. Match regions one to one by maximum overlap with IoU ≥ 0.5. For regions of at least 50 words, precision ≥ 95% and recall ≥ 80%. Median absolute boundary error ≤ 10 words. Report the 90th percentile too. |
| Can it name the generator? | On eligible AI spans of at least 50 words, macro precision ≥ 80% at coverage ≥ 60%. Assign known families to at most 10% of unseen-family examples. Report abstentions. Enable a version only with ≥ 90% precision, reported coverage and ≥ 200 independent positives. |
| What did quantization cost? | Require each drop in token F1 and family precision to be at most two percentage points against full precision. Recheck human false positives on the shipped model. |

Report region results for 1–9, 10–49, 50–149 and 150+ words. Include class-wise precision, recall and F1, character IoU, calibration error and confusion matrices. Score verified AI assistance separately. Exclude unknown authorship from supervised scoring. A failed human false-positive check blocks release. Disable unsupported attribution labels.

### Chrome on CPU

Use the exact extension ZIP and an agreed reference laptop. Record its CPU, OS, Chrome build, backend, threads, window size, stride, input hashes, run counts and warmup policy. Disable GPU acceleration for the reference inference run. Use a controlled local page, record its idle traffic, then block external traffic and count scan attempts, including failed attempts, from the page, service worker, offscreen document and inference worker. A successful offline run alone cannot establish that no request was attempted.

Measure a fresh initialization separately from warm scans of a fixed 1,000-word page. Preserve raw timings, peak process memory above the idle baseline, model bytes and compressed package bytes. Report cold initialization p95 (≤ 5 s), warm CPU inference p95 (≤ 3 s), peak extra memory (≤ 250 MB), ZIP size (≤ 40 MB) and zero scan requests. Time extraction, inference and highlight layout separately so a slow page can be diagnosed. Run the [large-page scenarios](overlays.md#large-page-checks) with captured predictions as well as the real worker to isolate rendering costs.

## External comparisons

Run each benchmark with its own pinned test split, scoring code and labels after rights review. Record the dataset revision, scorer commit, exact model, label mapping, training exposure and exclusions. Keep each score separate.

| Comparison | Protocol |
| --- | --- |
| [RAID](https://github.com/liamdugan/raid#leaderboard-submission) | First public ranking target. Export one document confidence per test ID and prepare `predictions.json` and `metadata.json` for review. Report TPR at 1% FPR. The [official scorer](https://github.com/liamdugan/raid/blob/main/raid/evaluate.py) tunes by domain by default. This cannot establish the extension's fixed-threshold human false-positive rate. |
| [LLMTrace Detection](https://arxiv.org/html/2509.21269v2) | Evaluation only. Reserve the English test topics, their relatives and the overlapping Classification collection before building the corpus. Score character intervals with mAP at IoU 0.5 and mean mAP over 0.5–0.95. |
| [OpAI-Bench](https://github.com/VILA-Lab/OpAI-Bench) | Keep every revision of a source together. Project onto the benchmark units. Report AI F1 and accuracy by edit, coverage and stage, plus macro F1. |
| [MAABench](https://komseok0109.github.io/ATLAS/) and [OpenTuringBench](https://huggingface.co/datasets/MLNTeam-Unical/OpenTuringBench) | For MAABench, compare attribution in domain and under domain, version and joint shifts. For OpenTuringBench, report binary and multiclass metrics by split. Review non-commercial restrictions before use. |
| [SemEval 2024 Task 8](https://aclanthology.org/2024.semeval-1.279/) | Use A for document detection, B for source classification and C for transition mean absolute error. |
| [PAN 2026](https://pan.webis.de/clef26/pan26-web/generated-content-analysis.html) | Score each disguised-writing case independently with the official evaluator. Keep restricted texts out of the repository and distributions. |

Keep competitor comparisons on a separately approved common sample. Compare only the output granularity the competing system exposes. No external submission or upload runs as part of local verification.
