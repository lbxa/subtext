# Subtext detector benchmark

**21 December 2026 · Local research only · Hold release**

The compact model flagged 54 of 2,604 human documents on the English LLMTrace Detection test set. The observed rate was **2.07%**, over twice our ceiling. It missed 666 of 1,746 AI documents. A high precision score alone would hide both problems.

## The comparison

Subtext ranked the AI document above the human document in about 94% of randomly paired examples from the two classes, counting ties as half a win. That is what 0.937 AUROC measures. A reader sees a highlight only when the score clears a fixed cutoff. The errors at that cutoff determine whether the product is useful.

| Frozen document model | Model file | AUROC | Human false flags | AI recall | Precision | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Subtext lexical | 6.19 MB | 0.9374 | 54 / 2,604 (2.07%) | 61.86% | 95.24% | 0.7500 |
| GPTTrace Ettin-150M v5e INT8 | 151.36 MB | 0.8106 | 1,098 / 2,604 (42.17%) | 82.13% | 56.64% | 0.6704 |

The **AUROC difference was +0.1267**. A paired bootstrap that resampled 2,607 binary test topics with replacement yielded a 95% percentile interval of +0.1128 to +0.1410 across 2,000 replicates with seed 42. [The comparison script](../scripts/compare_scores.py) also verifies both confusion matrices and AUROCs independently against scikit-learn. This interval reflects sampling of these topics, without accounting for differences between domains, model training runs or future generators.

The thresholds differ. Subtext uses a cutoff from its separate calibration set. We used equal human and AI logits for the pretrained reference, which missed 312 of 1,746 AI documents. Its false-positive rate describes that operating point on this test. It is not an estimate of the performance of the GPTTrace website or a comparison at matched false-positive rates.

We followed the [pinned model card](https://huggingface.co/nakas/gpttrace-ettin150-text-v5e/blob/9dadc95474b74a7be285866203788a6568b3c216/README.md) and [normalization rules](https://huggingface.co/nakas/gpttrace-ettin150-text-v5e/blob/9dadc95474b74a7be285866203788a6568b3c216/normalize.py). Our [CPU runner](../scripts/reference_scores.py) used one input per inference call, keeping the closing separator when truncating to 512 tokens. It truncated 697 of the 7,015 inputs. The reference weights and training exposure are external. We cannot rule out prior exposure to related text. The lexical scorer reads the full document.

### Draft for X

We trained a 6.19 MB offline detector. On 4,350 English LLMTrace documents, Subtext scored 0.937 AUROC vs 0.811 for GPTTrace v5e (151 MB). At our frozen cutoff, we flagged 2.07% of human texts and missed 38.14% of AI texts. Our human limit is 1%. We’re holding release.

The [benchmark card](benchmark-card.html) presents the same figures. Both are local drafts. No public posting or leaderboard submission has been authorized.

## What we tested

The [test file](https://huggingface.co/datasets/iitolstykh/LLMTrace_detection/tree/332053804f8798177ff2ecb1148e1839ed429ba3) contains 7,015 English records across 2,687 topic IDs. We scored the 4,350 fully human or fully AI records as binary documents. All 2,665 mixed documents have predictions and separate counts. We excluded 6,573 Russian records. This is a **document classification experiment** on a span benchmark. It cannot establish character localization, model attribution, performance on new generators or an official [LLMTrace](https://arxiv.org/abs/2509.21269) or RAID ranking.

| Subtext result | All binary documents | Eligible as single Chrome blocks |
| --- | ---: | ---: |
| Human records flagged | 54 / 2,604 (2.07%) | 26 / 1,903 (1.37%) |
| AI records missed | 666 / 1,746 (38.14%) | 437 / 1,375 (31.78%) |
| AI recall | 61.86% | 68.22% |
| Correct AI flags | 1,080 / 1,134 (95.24%) | 938 / 964 (97.30%) |
| Human share of AI flags | 4.76% | 2.70% |

The full binary test produced AUROC 0.9374 and F1 0.7500. Approximate two-sided 95% Wilson intervals were 1.59–2.70% for the human false-positive rate and 59.55–64.11% for AI recall. These are document-level intervals. Some documents share a topic, so interpreting them as independent can understate uncertainty. Precision also depends on how common AI text is in the sample.

**Where it failed.** Human factual writing had 17 false flags in 335 documents. Human reviews had 1 in 216. The detector missed 72 of 147 AI news documents and 229 of 371 AI documents under 50 words. The complete report includes every domain and length bucket. The detector flagged 352 mixed documents. A single document score cannot tell us which words it would have marked correctly.

### Browser coverage

The research build processes noneditable prose blocks of at least 50 whitespace-separated words and at most 32,000 UTF-16 units. It uses page language metadata when available. It does not independently identify English. Unsupported token, sentence and family predictions are disabled. A dotted line denotes an experimental AI flag. Unmarked writing can be unscored or below threshold.

Chrome 161.0.8219.4 matched Python on **5,317 of 5,317** eligible English inputs, counting mixed documents too. The replay sent each eligible document as one block to the actual extension worker in a temporary offline profile. It recorded zero intercepted external requests, errors or missing replies. **Agreement measures implementation consistency.** It does not establish authorship accuracy.

The minimum length excluded 701 human, 371 AI and 626 mixed records. No record exceeded the size limit. Counting skipped AI documents as undetected, the extension would have surfaced **938 of all 1,746 AI documents (53.72%)** in this replay. Simulating separate paragraphs at line breaks produced the same binary counts. Webpage HTML can have different boundaries.

### Speed and memory

On an Apple M4 Max with GPU disabled, the warm popup-to-worker round trip for a synthetic 1,000-word paragraph measured **1.3 ms median and 2.6 ms p95** in Chrome 161.0.8219.4. The [resource test](../apps/extension/candidate/browser/resources.ts) sends one message at a time, warms up five times and records 50 samples. A preliminary run measured 6.5 ms p95. The repeated fixture has a small vocabulary. Neither timing covers cold start, text extraction or painting.

The worker’s sampled JavaScript heap ranged from 18.08 to 22.83 MB. Native allocations, other processes and peak additional memory remain unmeasured. The sample does not qualify the package for the 250 MB release budget.

### Training and isolation

We used only the [GPTTrace permissive training shard](https://huggingface.co/datasets/nakas/gpttrace-text-train/tree/3f31325869bfc5414c1e8c713a6a4fd75b3eebb7/permissive). The original 202,254 texts include rewrites and examples from multiple generators. We retained the source's binary labels except for explicit human-edit records. Source metadata never enters the classifier.

| Input accounting | Documents |
| --- | ---: |
| Explicit edits of human prose excluded | 10,515 |
| Fewer than 20 normalized training words | 1,681 |
| Duplicate rows and representatives with conflicting labels | 713 + 6 |
| Shared passages with the external test set | 11 |
| Shared passages with human calibration records | 4,083 |
| Human records reserved for calibration | 14,673 |
| Training, human and AI respectively | 83,758 + 86,814 |

The [overlap check](../packages/pipeline/src/subtext_pipeline/overlap.py) matches normalized full documents and sampled 12-word phrases. Sampling every sixth position on the reserved side catches all shared runs of at least 17 normalized words. Only test text used to exclude overlaps enters this step. The training shard has no complete ancestry IDs. Paraphrases, shared authors, related prompts and shorter excerpts can escape this screen. These are research counts, with no claim that the corpus satisfies the release independence requirement.

We reserved human records whose normalized content hash is divisible by seven. The classifier uses binary TF–IDF on words, punctuation, word pairs and character trigrams. We fit a 120,000-feature vocabulary on a seeded 12,000-document training sample, then trained a class-balanced linear logistic classifier on 170,572 documents. The exported JSON is 6,188,761 bytes. The unpacked build totaled 6,207,799 bytes, or 1,974,207 bytes using ZIP deflate level 9.

The frozen inclusive score cutoff was 1.6120852245860264. A 0.5% calibration target allowed 73 flags on 14,673 reserved human documents. Performance deteriorated on the independent source. We did not reset the threshold using the test results. The [release rule](evaluation.md#human-false-positives) still requires 250,000 independent controls in each round, all production modes and a one-sided 95% upper bound of at most 1%. Neither round has run.

## Reproduce the comparison

Use a fresh output directory or a clean checkout. Follow [setup](../AGENTS.md#setup-and-checks), install Chrome with `bun run browser:install` and install the optional tools with `uv sync --locked --all-packages --group research`. Keep the approved local files in `data/research/`. The scripts check their hashes before use. Downloads never run in the hook or extension.

| Local file | Source at the reviewed revision |
| --- | --- |
| `train.parquet` | [GPTTrace permissive](https://huggingface.co/datasets/nakas/gpttrace-text-train/blob/3f31325869bfc5414c1e8c713a6a4fd75b3eebb7/permissive/train.parquet) |
| `test.jsonl` | [LLMTrace Detection test](https://huggingface.co/datasets/iitolstykh/LLMTrace_detection/blob/332053804f8798177ff2ecb1148e1839ed429ba3/test.jsonl) |
| `model_quantized.onnx` | [GPTTrace Ettin-150M v5e](https://huggingface.co/nakas/gpttrace-ettin150-text-v5e/blob/9dadc95474b74a7be285866203788a6568b3c216/onnx/model_quantized.onnx) |
| `tokenizer.json` | [GPTTrace tokenizer](https://huggingface.co/nakas/gpttrace-ettin150-text-v5e/blob/9dadc95474b74a7be285866203788a6568b3c216/tokenizer.json) |

```sh
export PATH="$PWD/.tools/bin:$PATH"
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
.venv/bin/python scripts/train_research.py
.venv/bin/python scripts/score_research.py lexical
.venv/bin/python scripts/reference_scores.py --output runs/reference.jsonl --summary runs/reference-timing.json
.venv/bin/python scripts/score_research.py reference
.venv/bin/python scripts/compare_scores.py
bun run build:candidate
bun run test:candidate
PLAYWRIGHT_BROWSERS_PATH=0 bun apps/extension/candidate/browser/replay.ts > runs/chrome-replay.json
PLAYWRIGHT_BROWSERS_PATH=0 bun apps/extension/candidate/browser/resources.ts > runs/resources.json
.venv/bin/python scripts/check_paragraphs.py
```

The frozen bundle and calibration manifest go to `artifacts/`. Prediction files contain identifiers and scores. `runs/lexical-report.json`, `runs/reference-report.json`, `runs/chrome-replay.json` and `runs/paragraphs.json` contain the aggregate measurements. Do not replace an earlier run to hide a failure. Repeated evaluation of this split is a historical comparison once its results have informed a change.

### Source notices

The owner approved local research only. No text, trained weights, browser package or scores were submitted or distributed. Preserve the [GPTTrace source notices](https://huggingface.co/datasets/nakas/gpttrace-text-train/blob/3f31325869bfc5414c1e8c713a6a4fd75b3eebb7/README.md) and row-level attribution, including The Learning Agency Lab, Google, The Kubernetes Authors, the Python Software Foundation and © European Union – Source: European Parliament. LLMTrace lists Apache-2.0. The GPTTrace reference model lists CC BY-SA 4.0. Review upstream terms and notices before any broader use.
