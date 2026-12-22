# From source text to a reproducible dataset

**Design proposal for [M1](prd.md#delivery-plan).** A developer should be able to point the builder at a pinned local snapshot, inspect the origin of any highlighted character and rebuild the same labeled documents after changing the order of the input files. Start with synthetic records. No provider, model or network access is required for this milestone.

## What the builder accepts

One versioned run configuration names the input manifests, intended use, transformation rules, split assignments, schema version and output location. Resolve relative paths against the configuration file. Record its digest and the code and dependency versions. Changing an input creates a new run.

| Input | Required evidence | If missing or inconsistent |
| --- | --- | --- |
| Source registry entry | Stable source ID, exact revision, adapter and schema versions, label granularity, language, offset unit, interval convention and source grouping rule | Stop before reading source records. |
| Rights decision | Decision ID, reviewer, date, terms and upstream evidence, revision and record scope, allowed uses, retention rules and notices | Stop if the requested use lacks approval. A narrower record restriction takes precedence. |
| Snapshot manifest | Names, sizes and SHA-256 digests of immutable local files, source revision, acquisition time and adapter version | Stop on a missing file, schema mismatch or checksum mismatch. Never refresh a source during replay. |
| Partition manifest | Source groups, frozen assignments, benchmark exclusions and any parent or duplicate links already known | Stop on conflicting assignments. Quarantine unresolved relations before splitting. |

Treat storing source text, training, sending seed text to a provider, evaluating, redistributing text and distributing weights as separate uses. The manifest must also specify whether JSONL inspection exports are allowed. Keep raw snapshots and any restricted evidence in approved local storage. If the terms prevent replay, record that limitation and exclude the source from reproducible builds that require those bytes.

## Where checks happen

1. **Parse the run.** Resolve the registry, decisions and file inventory before processing records. Read each snapshot without changing it. Stop the run on a structural failure. A broken adapter must never appear to have produced an empty successful release.
2. **Parse each record.** The source adapter interprets its declared units and labels. Convert an external value into an owned, immutable document or return one rejection with the source locator and a stable reason code. Keep raw text out of logs. Count rejections by source, revision and reason.
3. **Resolve relationships.** Match parents and known duplicate groups across all shards. Check that each parent exists, ancestry has no cycles, each document appears once and each group has exactly one split. Block publication on unresolved leakage, including identical canonical text crossing splits.
4. **Write a candidate.** Write typed Parquet shards in a new staging directory. Include a JSONL view only where permitted. Read the files back and recompute the record digests, counts, links, coverage and split checks from the serialized rows.
5. **Publish locally.** After every check passes, publish a versioned manifest and atomically replace the local reference to the accepted build. A crash leaves the previous accepted build intact. Never use an incomplete directory as input to training.

The current [span checks](../packages/contracts/src/subtext_contracts/annotations.py) and [partition audit](../packages/pipeline/src/subtext_pipeline/partitions.py) cover part of this path. M1 should return a typed document from the parser so that consumers cannot forget the checks. Own nested collections as immutable values. Reparse serialized data at the reader boundary. Test that altering an input list after parsing cannot change the document.

## Canonical records

The canonical record is independent of the tokenizer. The proposed Parquet schema uses UTF-8 strings for IDs, labels and text, UTC timestamps for known dates, lists of strings for references, and a list of structs for spans. Bounds are nonnegative 64-bit integers. Distinguish a missing optional value from an empty collection.

| Fields | Meaning and constraints |
| --- | --- |
| `document_id`, `source_group_id`, `parent_ids` | A document identifies one text from one source record. A group spans all related originals and variants. Originals have an empty parent list. |
| `text`, `text_sha256`, `language`, `domain`, `document_kind` | Nonempty canonical text, digest of its UTF-8 bytes, and the metadata used for filtering and subgroup reports. |
| `source_id`, `source_revision`, `source_record_id`, `source_url`, `published_at`, `collected_at` | Trace back to the exact record. A URL and publication date may be absent. Preserve the original collection time on replay. |
| `rights_id`, `evidence_tier`, `review_status` | Link the record to its decision and authorship evidence. Keep rejected and pending records outside the approved export. |
| `generation_job_ids`, `transform_history` | Ordered references to recorded generations and versioned transformations. A transformation records its inputs, parameters and resulting content hash. |
| `split`, `dataset_version`, `schema_version` | One of `train`, `development`, `calibration`, `test` and the two version identifiers. The partition manifest separately records the evaluation cohort and round. |
| `spans` | Ordered, nonempty intervals covering every code point exactly once, including punctuation and whitespace. |

Assign every [human control](evaluation.md#human-false-positives) to `test` before allocating the modeling groups. Keep frozen manifests for pilot and V1 separate. Check all control and benchmark groups against one another, the modeling splits and generation seeds. Count the standard test split, human controls and challenges separately.

Each span has `start`, `end`, `authorship`, `evidence_tier`, `model_identity_status`, and nullable `model_family`, `model_id`, `model_revision`, `generation_job_id` and `editor_model_id`. References to the original generation and the later editor have different meanings.

- `human` requires documented evidence. Retained or copied text keeps its verified origin.
- `ai_generated` requires evidence of direct generation. A verified family can supervise family prediction even if the exact revision is unavailable.
- `ai_assisted` requires evidence of a substantive edit. Preserve the earlier authorship and the editor separately. A diff alone cannot establish authorship.
- `unknown` fills unsupported or ambiguous regions. Exclude them from supervised loss. An unannotated gap is human only when the source contract establishes that fact.

Record whether the evidence is exact construction, verified history, audited alignment or uncertain. Distinguish verified revision, verified family, alias only and unavailable identity. An alias never supplies a revision target. A generation job is required for first-party generation. Imported annotations may instead refer to the source's documented evidence.

## Worked offset example

The proposed normalization converts CRLF and lone CR to LF, then applies [Unicode NFC](https://www.unicode.org/reports/tr15/). Pin the Unicode database and transformation version. Preserve spaces, case and punctuation. Convert source offsets to code point boundaries **before** changing the text. Map those boundaries through each transformation and verify that each source slice, transformed under the same policy, equals its canonical slice.

The following synthetic text uses JSON escapes. The first accent occupies two code points in the source. The croissant occupies two UTF-16 units. The newline occupies two source characters.

```json
{
  "source": "The cafe\u0301 was full. 🥐\r\nWe found a table. I stayed.",
  "canonical": "The café was full. 🥐\nWe found a table. I stayed."
}
```

| Evidence | Source code points | Canonical code points | Canonical UTF-8 bytes | Canonical UTF-16 units | Original UTF-16 units |
| --- | --- | --- | --- | --- | --- |
| Human prefix | [0, 23) | [0, 21) | [0, 25) | [0, 22) | [0, 24) |
| Generated sentence | [23, 40) | [21, 38) | [25, 42) | [22, 39) | [24, 41) |
| Unknown suffix | [40, 50) | [38, 48) | [42, 52) | [39, 49) | [41, 51) |

All five intervals in the middle row recover the same sentence, “We found a table.” Applying the canonical UTF-16 offsets directly to the source would highlight the wrong text. In Chrome, map back to the actual text nodes captured for that scan. The browser may already have collapsed line breaks.

Reject a source boundary inside a surrogate pair, a UTF-8 sequence, CRLF or a sequence that collapses across that boundary. If a transform reorders characters and a boundary has no unique mapping, quarantine the row as `ambiguous_boundary`. Never round a boundary onto a neighboring word.

## Identity and rebuilds

Derive `document_id` from a versioned, unambiguous encoding of source ID, revision, record ID and text hash. Give each generated variant its own stable record ID. Keep identity independent of file paths, processing order and split. A corrected label must change the logical record digest even if the document ID stays the same.

Compute the logical dataset digest over records ordered by document ID. Include annotations, provenance, rights references, split and schema. Specify field order, null representation, time precision and UTF-8 encoding in the schema version. Track file checksums separately. Repacking the same records into different shards can change those bytes. Exclude run times, output paths and physical layout from the logical digest.

If a source is withdrawn, mark affected releases ineligible for further use. Trace descendants through parent, generation and export links, rebuild without them and identify which weights require retraining. A previous build may remain auditable only under the applicable retention rules. Never roll back to a revoked artifact.

## M1 acceptance test

Use two local input shards, a fixed test manifest and four synthetic rows. These are parser tests and cannot contribute to a detector score.

| Row | Expected outcome |
| --- | --- |
| A | Human prefix from the example, group A, train. |
| A1 | Mixed derivative of A with the three spans above, group A, train. Preserve the unknown suffix. |
| B | Independent, fully human control, group B, test. |
| C | Boundary between the base `e` and its combining accent in the example. Reject with `ambiguous_boundary`. |

Expect four rows read, three accepted, one rejected, two groups, two train documents and one test document. Reverse shard order and change the output shard size. Require identical IDs, content hashes, labels, lineage, splits, logical digest and audit counts. Compare the permitted JSONL view with the Parquet rows.

In separate runs, alter a pinned file, remove approval, duplicate an ID, move A1 into test, copy A into test under a different ID, introduce a parent cycle and interrupt publication. Each case must prevent a new release. Check the failure reason and confirm that no partial release is visible. A rights withdrawal must also prevent further use of the affected old release.
