# Improving recall at low human false-positive rates

On 3,293 fresh English LLMTrace documents, **the original classifier plus Wizard Boxer caught 143 more AI texts and flagged 31 fewer human texts** than the original classifier alone. We froze ten configurations before opening the final metrics. This combination had the highest observed recall among those that flagged at most 1% of human texts. It was a secondary experiment. The primary matched classifier failed on this dataset.

**Keep the extension unchanged.** The combination's observed human false-positive rate was 0.80%, but its one-sided 95% upper bound was 1.20%. Its two weight files alone made a 276.65 MB ZIP, well above the 40 MB package limit. These tests measure whole documents. The separate release check requires complete scans in all three modes on 250,000 independent human controls.

## Results on the final panel

| Frozen configuration | Humans flagged / 1,999 | Upper bound | AI caught / 1,294 | AUROC |
| --- | ---: | ---: | ---: | ---: |
| Original 6.19 MB | 47 (2.35%) | 2.98% | 840 (64.91%) | 0.9349 |
| Matched 6.18 MB, primary | 87 (4.35%) | 5.17% | 803 (62.06%) | 0.9133 |
| Matched, stricter cutoff | 33 (1.65%) | 2.19% | 617 (47.68%) | 0.9133 |
| Both compact models | 31 (1.55%) | 2.08% | 795 (61.44%) | 0.9447 |
| Wizard Boxer | 18 (0.90%) | 1.32% | 965 (74.57%) | 0.9680 |
| Wizard Boxer, 0.5 cutoff | 27 (1.35%) | 1.85% | 999 (77.20%) | 0.9680 |
| Wizard Boxer, stricter cutoff | 1 (0.05%) | 0.22% | 784 (60.59%) | 0.9680 |
| Boxer + original | 16 (0.80%) | 1.20% | 983 (75.97%) | 0.9718 |
| Boxer + matched | 7 (0.35%) | 0.64% | 878 (67.85%) | 0.9597 |
| All three | 17 (0.85%) | 1.26% | 959 (74.11%) | 0.9664 |

Boxer + original recovered 202 of the original classifier’s misses and lost 59 of its detections. That left 311 misses, down from 454. It cleared 38 of the original false flags and introduced seven. Boxer + matched gave up 105 detections in exchange for nine fewer false flags. Its 0.64% upper bound was below the limit on this sample.

For Boxer + original, recall rose 11.05 percentage points, with a paired 95% interval of +8.60 to +13.50 points. The human false-positive rate fell 1.55 points, with a paired interval of −2.25 to −0.85 points. We resampled the 2,006 binary topics together for each model, with 2,000 draws and seed 42. These intervals describe sampling variability on these topics. They do not account for selecting a combination, training variability or a shift to a new domain. The upper bounds in the table use the one-sided 95% Wilson formula on document counts. Shared origins can reduce the effective sample size.

**Short inputs caused most of the false flags.** Fourteen of the 16 were below 50 words. On the 50-word-and-longer subset, Boxer + original flagged 2 of 1,469 human texts (0.14%) and detected 826 of 1,004 AI texts (82.27%). Skipping shorter inputs entirely would surface only 826 of the full 1,294 AI texts (63.83%). The highest human error rate by domain was factual writing at 7 of 256 (2.73%).

| Earlier LLMTrace panel | Original human FPR | Boxer + original human FPR | Original AI recall | Boxer + original AI recall |
| --- | ---: | ---: | ---: | ---: |
| Original test, 4,350 texts | 54 / 2,604 (2.07%) | 23 / 2,604 (0.88%) | 1,080 / 1,746 (61.86%) | 1,306 / 1,746 (74.80%) |
| First follow-up, 16,743 texts | 227 / 10,063 (2.26%) | 72 / 10,063 (0.72%) | 4,189 / 6,680 (62.71%) | 5,100 / 6,680 (76.35%) |

This takes the original miss rate from 38.14% to 25.20% on the same documents. We had seen both earlier panels, so they serve as regression checks. We did not pool them with the final test.

## Matched training on its own source distribution

The paired corpus has separate human and AI challenges. The AI texts came from four generators absent from matched training (Step-5, Kimi-K3.1-Pro, glimpse-1.0 and Hy4) and 973 source IDs. All examples had at least 50 words. Its source mix, length distribution and generation methods differ from LLMTrace.

| Compact classifier | Human flags / 105,322 | AI caught / 977 |
| --- | ---: | ---: |
| Original | 782 (0.74%) | 469 (48.00%) |
| Matched | 440 (0.42%) | 925 (94.68%) |
| Matched, stricter cutoff | 97 (0.09%) | 886 (90.69%) |
| Both compact models | 112 (0.11%) | 827 (84.65%) |

The matched classifier caught 749 of 777 fresh generations and 176 of 200 continuations. Human false positives varied from 0 of 586 English learner examples to 111 of 12,000 Wikipedia examples. Removing four exact duplicates retained 440 flags in 105,318 distinct human texts. The training overlap screen covered the matched classifier. The earlier GPTTrace model predates this corpus comparison, so its exposure to related material is unknown. The counts cannot establish a release rate or a real-world precision estimate.

### Neural comparison on the paired corpus

For an additional check after the main study, we selected the 10,000 distinct human texts with the smallest SHA-256 values of their UTF-8 bytes. We used the same 977 AI examples and the same frozen thresholds. These are **subsets of the preceding data**. We did not run neural inference over all 105,322 human rows.

| Model | Human flags / 10,000 | AI caught / 977 | AI recall on final LLMTrace |
| --- | ---: | ---: | ---: |
| Original | 71 (0.71%) | 469 (48.00%) | 64.91% |
| Matched | 46 (0.46%) | 925 (94.68%) | 62.06% |
| Both compact models | 11 (0.11%) | 827 (84.65%) | 61.44% |
| Wizard Boxer | 4 (0.04%) | 961 (98.36%) | 74.57% |
| Boxer + original | 2 (0.02%) | 883 (90.38%) | 75.97% |
| Boxer + matched | 0 (0.00%) | 954 (97.65%) | 67.85% |
| All three | 2 (0.02%) | 931 (95.29%) | 74.11% |

Boxer + matched had zero observed false flags in this sample. Its one-sided 95% Wilson upper bound was 0.027%. On the final LLMTrace panel the same combination flagged seven human texts and missed 416 AI texts. The [sample report](../apps/website/figures/sample.json) includes all ten configurations. The substantial change in recall across sources is the main reason to use an independent corpus when choosing the next model.

### Chrome measurements

We replayed every final LLMTrace document through the extension’s TypeScript scorer in Bun. All 3,293 matched-model scores equaled the Python scores exactly. The two compact weight files together made a 3.98 MB ZIP.

For the browser measurement we built a separate copy of the research extension with only the matched classifier. The ZIP was 2,010,415 bytes. In Chrome for Testing 161 on an Apple M4 Max, 50 warm requests to the worker for a synthetic 1,000-word paragraph took 0.60 ms at the median and 0.80 ms at p95. Samples of the worker’s used JavaScript heap ranged from 18.07 to 21.65 MB. The fixture observed no external requests or browser errors. These [timings](results/matched-resources.json) include messaging. They exclude startup, text extraction, painting, other processes and native memory. Neither peak memory nor a neural browser build was measured.

The [aggregate results](../apps/website/figures/recall.json) contain all operating points, length and domain breakdowns, model hashes and topic intervals. The [local website](../apps/website/dist/index.html) compares the two studies. Build it with `bun run build:website`.

## Protocol

The first detector flagged 54 of 2,604 human documents and missed 666 of 1,746 AI documents. Its [original ROC curve](../apps/website/figures/roc.svg) shows why raising the cutoff alone fails. At most 886 of those AI documents could be caught while flagging no more than 1% of human documents. We kept the original classifier and its cutoff unchanged for comparison.

The first round tested a word and character classifier trained on direct generations and human texts from the GPTTrace permissive shard and MAGE. Within each source we gave the two classes equal weight up to a cap of 12 times the original weight of a document. The second round trained the same classifier on pairs of human and AI texts covering the same topic. Both used the same lexical features and model format as the [first experiment](research.md). Source, generator and method metadata never enter the browser scorer.

### Development

We used two internal challenges to test how much a model relies on familiar sources and generators. These are development experiments. The original training corpus had already been used in earlier work.

* For the source challenge we withheld Europarl, ASAP2 and Kubernetes documentation, including their calibration examples. The balanced classifier caught 6,524 of 8,494 AI texts (76.81%) and flagged 79 of 15,383 human texts (0.51%). The generators can still occur in other sources.
* For the generator challenge we removed every record naming GPT-OSS-20B at either step of a rewrite. We evaluated direct generations and rewrites originating with GPT-OSS separately. We reserved humans whose normalized content hash gave remainder two modulo five. We removed training passages overlapping the reserved examples before learning the vocabulary. Each fit used the same 14,673 human controls and a 0.5% calibration target.

| GPTTrace training recipe | Humans flagged / 16,695 | Direct AI caught / 7,334 | Rewrites caught / 9,605 |
| --- | ---: | ---: | ---: |
| Original recipe, retrained | 76 (0.46%) | 4,419 (60.25%) | 6,691 (69.66%) |
| Keep one quarter of rewrites by content hash | 73 (0.44%) | 4,597 (62.68%) | 5,816 (60.55%) |
| Direct generations, balanced by source | 75 (0.45%) | 5,272 (71.88%) | 4,448 (46.31%) |

The direct-only recipe caught 853 more direct generations and lost 2,243 rewritten examples compared with the original recipe. The two changes were tested together, so these counts cannot attribute the difference to source balancing alone.

### Evaluation reserve

The original English LLMTrace test results were already visible. For the new panel we took the English portion of the file named `train.jsonl` and used it exclusively for evaluation. Before scoring, we removed entire topics that overlapped the original English test topics, had empty normalized text, or shared an exact normalized document or sampled 12-word passage with the earlier test or any approved local training or development file. Sampling every sixth position on the reserved side catches every shared run of at least 17 normalized words. The screen retained 10,437 of 10,642 topics. It cannot rule out paraphrases, shared authors, shorter passages or prior exposure of external models.

All primary scores use complete human or AI documents, including texts under 50 words. Mixed documents have no single binary target. The separate 50-word subset allows a length comparison. It does not simulate HTML paragraph splitting or measure highlight accuracy.

### Round one results

On the 16,743 binary documents from 10,085 topics, none of the 14 frozen configurations improved recall while keeping human false flags below 1%. The primary model trained on 252,100 examples and used 24,673 separate human controls for calibration. Adding MAGE reduced its ability to distinguish the two classes on LLMTrace. Even the best point on its test ROC curve below the 1% limit caught only 25.63% of AI examples. We used this curve only to diagnose the failure.

| Model or combination | Humans flagged / 10,063 | AI caught / 6,680 |
| --- | ---: | ---: |
| Original | 227 (2.26%) | 4,189 (62.71%) |
| Source-balanced GPTTrace | 127 (1.26%) | 3,394 (50.81%) |
| GPTTrace + MAGE, primary | 146 (1.45%) | 1,964 (29.40%) |
| GPTTrace + MAGE, stricter cutoff | 64 (0.64%) | 1,480 (22.16%) |
| Tabularis ModernBERT | 30 (0.30%) | 838 (12.54%) |
| Oxidane TMR | 29 (0.29%) | 1,420 (21.26%) |
| Primary + both encoders, length-specific cutoffs | 27 (0.27%) | 2,790 (41.77%) |

The last row had the highest observed recall under 1% in this round. We identified it after seeing the results. See [all 14 comparisons](results/followup.json) and [the frozen configurations](results/cutoffs.json). For each encoder we used the AI logit minus the human logit at up to 512 tokens. The encoder and blend cutoffs came from 13,623 human controls drawn from GPTTrace and MAGE. Each blend averages scores after subtracting the human median and scaling the distance to the chosen human tail to one. The length variants calibrate separately below 50, at 50–149 and at 150 or more words.

### Round two design

We trained the 6.18 MB matched classifier on 60,199 pairs from 55,961 source IDs. For a continuation the comparison text was the corresponding human suffix. We kept multiple children of the same source together. If a parent ID or either side of a pair overlapped the reserved material, we dropped the entire group. We excluded edits and used no LLMTrace document as training or calibration data.

The main cutoff allowed at most 0.5% empirical false flags on 18,115 separate human controls from the paired corpus. We also fixed a stricter 0.1% cutoff. These calibration targets describe the controls only. A detector can behave differently on new sources.

We ran the [Wizard Boxer v0.3.1 neural reference](https://github.com/benjamin-recht/wizard-boxer/releases/tag/v0.3.1) locally. Its 298.04 MB weights are separate from the two compact classifiers. We used its published probability cutoffs of 0.87390584 (primary), 0.5 and 0.99909449, retaining full precision in code. We reproduced its formatting cleanup and digit masking, capped each window at 512 tokens, and scored documents over 380 words in 300-word windows with stride 250. We dropped tails shorter than 80 words. The document score is the second-highest probability for multiple windows or the only probability for a single window.

Four additional comparisons combine the two compact classifiers, each compact classifier with the neural reference, and all three together. We calibrated these combinations on 13,025 human controls after removing overlap with protected texts. We used the same median and 0.5% tail scaling as in round one. The neural probabilities were clipped to [0.0000001, 0.9999999] before converting to log odds for these combinations.

The final LLMTrace panel used the previously unscored English validation file. We discarded whole topics for overlap with either previous English file (24), or with the local training, development and paired pools (35). We retained 2,071 of 2,130 topics, including 5,363 documents. Removing 2,070 mixed documents left 3,293 binary documents. We kept the previous two panels for regression checks only. Thresholds came from development controls or published model metadata. Every LLMTrace file has now been evaluated. Future independent confirmation requires fresh data.

### Comparison with Pangram

[Pangram 4’s model card](https://www.pangram.com/research/model-card/pangram-4) reports 41 false positives among one million English FineWeb examples and 1,766 misses among 519,993 English generations. Its minimum input is 50 words. It counts a mixed prediction as an error on a fully human or fully AI document. Different corpora, scoring units and access to training examples preclude a ranking here. A head-to-head test requires the same approved, unseen documents and coverage accounting. We sent no documents to Pangram.

## Next experiment

The best lead for the extension is to train a small student model to predict both the true labels and the stronger combination’s scores. Start with short factual passages, news and questions from cleared development sources. Include examples on which the classifiers disagree and preserve an untouched mix of ordinary prose. Measure recall on short inputs separately. Use fresh authors and topics for evaluation, then verify predictions and resource use in Chrome. This needs a new model and independent evaluation data, which remain subject to sign-off.

### Local draft for X

On 3,293 fresh English LLMTrace documents, combining Subtext with Wizard Boxer raised AI recall from 64.91% to 75.97% and cut human false flags from 47 to 16 (0.80%). Research only. The 95% upper bound is 1.20% and the weights alone exceed our Chrome budget.

## Reproduce the local experiments

Start with the [original run](research.md#reproduce-the-comparison), including its frozen lexical artifact and research dependencies. Use fresh output directories. Keep the following additional snapshots under `data/research/` with their filenames intact.

| Directory | Pinned input |
| --- | --- |
| `mage/` | [MAGE](https://huggingface.co/datasets/yaful/MAGE/tree/342663f0a2b775455c023f5d36a1341ff0ec5402) train.csv and valid.csv |
| `reserve/` | [LLMTrace Detection](https://huggingface.co/datasets/iitolstykh/LLMTrace_detection/tree/332053804f8798177ff2ecb1148e1839ed429ba3) train.jsonl and valid.jsonl, evaluation only |
| `modernbert/` | [Tabularis](https://huggingface.co/tabularisai/ai-text-detection/tree/4bf4a146a66df346e5b54e4b5ebda3fee1a19a86) safetensors, config and tokenizer files |
| `tmr/` | [Oxidane](https://huggingface.co/Oxidane/tmr-ai-text-detector/tree/0ceddea903015ef99cbaa040a4d8a216aed9c683) safetensors, config, tokenizer, vocabulary, merges and special tokens |
| `paired/` | [Wizard Boxer data](https://huggingface.co/datasets/brecht18/wizard-boxer-data/tree/596ac5a976ba90e55f71e1e59148da84e8df738b) manifest.json and the [listed splits and mirrors](../scripts/matched.py), including splits_v2/golden.parquet |
| `boxer/` | v3_r1_ft.safetensors and v3_r1_ft_meta.json from the [release](https://github.com/benjamin-recht/wizard-boxer/releases/tag/v0.3.1) and four [ModernBERT-base](https://huggingface.co/answerdotai/ModernBERT-base/tree/8949b909ec900327062f0ebf497f51aef5e6f0c8) JSON files [pinned by hash](../scripts/score_boxer.py) |

The [paired data card](https://huggingface.co/datasets/brecht18/wizard-boxer-data/blob/596ac5a976ba90e55f71e1e59148da84e8df738b/README.md) identifies the upstream human corpora and model terms. Those sources retain their own licenses. Keep this work local. No distribution of texts or weights, model integration, paid services or leaderboard submissions have been approved.

The neural scripts use a separate environment because their tokenizer version differs from the original ONNX reference. The measured runs used Apple MPS on an M4 Max, float16 for the two initial encoders and bfloat16 autocast for Wizard Boxer. The CPU fallback uses float32. Kernel and precision changes can move a score across a cutoff. The measured comparison is pinned to the digest in the [report script](../scripts/eval_matched.py). If a new freeze differs, review the inputs and compare the calibration file with the saved aggregate before treating it as a replication. Run the fits sequentially to limit memory use.

```sh
export PATH="$PWD/.tools/bin:$PATH" PYTHONHASHSEED=0
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false
export PYTORCH_ENABLE_MPS_FALLBACK=1 HF_HOME="$PWD/scratch/hf-home"
mkdir -p scratch
uv venv scratch/encoders --python 3.14.11
uv pip install --python scratch/encoders/bin/python torch==2.16.0 transformers==5.27.1 \
  numpy==2.5.5 tokenizers==0.23.3 polars==2.2.0 safetensors==0.8.0
py=.venv/bin/python
nn=scratch/encoders/bin/python

$py scripts/reserve_followup.py
$py scripts/fit_followup.py prepare
$py scripts/prepare_mage.py
$py scripts/fit_followup.py source balanced
for recipe in original mixed balanced
do
  $py scripts/fit_followup.py generator "$recipe"
done
$py scripts/fit_followup.py transfer balanced
$py scripts/fit_followup.py transfer balanced --mage
$py scripts/compare_followup.py lexical
$nn scripts/score_encoder.py modernbert development
$nn scripts/score_encoder.py tmr development
$py scripts/compare_followup.py freeze
$py scripts/compare_followup.py panels
for split in confirmation historical
do
  $py scripts/compare_followup.py lexical --panel "$split"
  $nn scripts/score_encoder.py modernbert "$split"
  $nn scripts/score_encoder.py tmr "$split"
  $py scripts/compare_followup.py report --panel "$split"
done
$py scripts/summarize_followup.py

$py scripts/matched.py
$py scripts/reserve_matched.py
$py scripts/blend_controls.py
$nn scripts/score_boxer.py controls
$py scripts/eval_matched.py freeze
$py scripts/score_matched.py
for split in historical confirmation final
do
  $nn scripts/score_boxer.py "$split"
done
$py scripts/eval_matched.py report
bun apps/extension/browser/verify-matched.ts
$py scripts/paired_sample.py prepare
$nn scripts/score_boxer.py sample
$py scripts/paired_sample.py report
zip -q - data/research/boxer/v3_r1_ft.safetensors artifacts/lexical.model | wc -c
zip -q - runs/matched/weights.model artifacts/lexical.model | wc -c
```

Compare `runs/followup/summary.json` to the [first round](results/followup.json), `runs/matched/summary.json` to the [second round](../apps/website/figures/recall.json) and `runs/matched/sample.json` to the [neural comparison](../apps/website/figures/sample.json). Keep per-document scores under `runs/`. The site uses only reviewed aggregate data. Use `bun run plots` and `bun run build:website` to regenerate the figures and local page.

For the separate Chrome measurement, start with a fresh scratch directory and the same Chrome for Testing installation as in the original run. Keep the original candidate and model intact.

```sh
trial=scratch/paired-chrome
mkdir -p "$trial/artifacts" "$trial/apps/extension"
cp -R apps/extension/candidate "$trial/apps/extension/"
cp apps/extension/package.json "$trial/apps/extension/"
ln -s "$PWD/apps/extension/node_modules" "$trial/apps/extension/node_modules"
cp runs/matched/weights.model "$trial/artifacts/lexical.model"
(cd "$trial/apps/extension" && bun run build:candidate)
(cd "$trial/apps/extension/candidate/dist" && zip -q - * | wc -c)
PLAYWRIGHT_BROWSERS_PATH=0 bun "$trial/apps/extension/candidate/browser/resources.ts"
```
