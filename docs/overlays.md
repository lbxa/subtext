# Reading with Subtext

Run `bun run design` after [setup](../AGENTS.md#setup-and-checks) and open the [sample article](../apps/extension/design/index.html) in Chrome. The article has fixed, illustrative predictions. The theme switcher belongs to the preview. The extension popup has two controls.

## What the reader sees

**Power** turns analysis on or off across permitted pages. The large [Hugeicons](https://hugeicons.com/) power symbol sits above a text status. Off clears results immediately and stays Off until the reader turns it back on. A site restriction can prevent analysis even when the switch is On. Show “No access to this page” in the status line and keep the switch state accurate.

**Analysis mode** changes which regions qualify for display. It never changes the underlying text or reruns the model. Medium is the proposed starting point. Remember the last choice when the reader switches back on.

| Try it in the sample | What should change |
| --- | --- |
| Fine · tokens | Nine marked runs. Only “comes apart in the water” and “its own thin line of gold.” light up in the Claude example. |
| Medium · sentences | Five marked sentences. “We leave at nine.” remains untouched while the following sentence is apricot. |
| Coarse · paragraphs | Two whole paragraphs qualify. The short Claude and unattributed insertions no longer cause a mark. |
| Off | Every mark and attribution disappears. Reading, selecting and copying the article still work. |

The fixture contains hand-labeled examples for each mode. Production must derive all three views from the same calibrated token scores. Compare aggregation rules on development data, including minimum supported length and how much of a sentence or paragraph needs evidence. Fit each operating threshold on calibration data and freeze it before opening test results.

Do not let a strong token expand to its entire paragraph by itself. When multiple models contribute to a qualifying unit, divide it at the supported attribution boundaries. Never extend a model label to unrelated text. Leave unsupported gaps unmarked. The [human limit](evaluation.md#human-false-positives) applies even when one mode is more aggressive than the others.

## Theme proposals

Use one hue per model company. A model family gets a consistent shade within that hue, plus a written label. The family and company come from the model bundle’s versioned taxonomy. The company describes the developer of the model, independent of who hosted the inference endpoint. Show a version only if it passes its own precision check.

| Example attribution | Paper on light pages | Night on dark pages | Ink when fills obscure the page |
| --- | --- | --- | --- |
| Claude · Anthropic | Apricot `#FFD3B1` | Copper `#784225` | Solid underline |
| GPT · OpenAI | Jade `#A9E8CE` | Pine `#145945` | Double underline |
| Gemini · Google | Periwinkle `#CBD4FF` | Indigo `#384789` | Dashed underline |
| Likely AI · Model unknown | Gray `#DFDFE3` | Slate `#484954` | Dotted underline |

The samples illustrate attribution, without promising support for any particular model. Add shades only for families that qualify. Never use stronger saturation to imply higher confidence. Keep human and inconclusive text in the original page style.

Pick the palette from the text and background of the reading area. A dark system theme can still display a light article. Check the rendered text contrast against the intended fill. Fall back to Ink when the background varies, a link would lose its styling or the fill would obscure the text. Honor forced colors and retain a readable label. The reader should never have to configure a palette.

Use the spare margin for model and company names where space permits. On a crowded page, show a compact label for the passage under inspection without covering the text. Provide the same passage and attribution in the keyboard-accessible popup when there is no margin. Do not insert controls into every sentence. The narrow sample page places labels above the corresponding paragraph to let reviewers see them all.

## Automatic scanning

Request [install-time access](https://developer.chrome.com/docs/extensions/develop/concepts/declare-permissions) for `http://*/*` and `https://*/*`. Chrome’s [content script declarations](https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts#static-declarative) can start a small controller on eligible pages. Check the locally stored power state before reading the page, installing observers or starting the inference worker. Open pages should adopt changes without a reload. Browser-restricted pages remain outside the scan.

| Event | Required work |
| --- | --- |
| First load or On | Find visible English reading blocks first. Skip hidden content, form controls, passwords, editors and extension UI. Queue the rest of the eligible prose in bounded batches. |
| Block enters view | Move it to the front of the queue. Finish visible work before distant content. Resume background batches when resources are available. |
| Site inserts, replaces or removes text | Coalesce mutations by block. Drop its old marks immediately. Rebuild its offset map and rescore only changed windows and neighbors that depend on their context. |
| Mode changes | Redraw scored blocks from cached evidence. Apply the latest mode when pending results arrive. |
| Scroll, resize, font change or zoom | Let Chrome reposition native highlights. Recompute only visible label positions that need geometry. Do not rescore unchanged prose. |
| Navigation, site access removed or Off | Invalidate the affected page revisions, stop observers, cancel queued work, release text and scores and delete only Subtext’s marks, styles and labels. Discard late replies. Off applies to every open tab. |

### Work per block

1. **Read.** Capture text and a compact map of text-node boundaries. Account for inline markup, combining marks, emoji, line breaks and synthetic separators. Preserve the path from [canonical offsets](data-contract.md#worked-offset-example) back to the original UTF-16 text nodes. A DOM boundary inside a sentence cannot change its author.
2. **Score.** Send bounded text windows with a page revision, block revision and request ID to the bundled CPU worker. Keep tokenization and ONNX inference off the main thread. Merge overlapping windows once. Return packed offset, class and attribution values. No DOM nodes or rectangles cross the worker boundary.
3. **Check freshness.** Confirm that power, access, document, block contents and bundle version still match before drawing. Track queued work and cap cache bytes. Drop distant cached blocks first under memory pressure. Mark partial coverage in the popup if the scan cannot finish.
4. **Paint.** Group contiguous compatible spans into [CSS Custom Highlights](https://developer.mozilla.org/en-US/docs/Web/API/CSS_Custom_Highlight_API). Reuse a named highlight per visual style. Leave the site’s highlights and selection intact. Avoid per-token DOM wrappers and full-page rectangle arrays. [Batch geometry reads](https://web.dev/articles/avoid-large-complex-layouts-and-layout-thrashing) for visible labels before writing positions.

Keep analysis in page-scoped memory. Never persist text, URL history, prediction logs or per-site result caches. Ship the tokenizer, model, calibration and runtime with the extension. Avoid remote inference, telemetry and network fallback.

## Large-page checks

Use identical local HTML, recorded predictions, a fixed viewport and a pinned Chrome build. Check the following scenarios separately from the fast Stop hook. Repeat with the packaged model for [CPU release measurements](evaluation.md#chrome-on-cpu).

| Scenario | Acceptance evidence |
| --- | --- |
| 1,000-word article with inline links and mixed model spans | Recover the exact text at each boundary. Selection, link targets, copied text and scroll position survive every mode change. |
| 100,000 words with 10,000 disjoint marked runs | Record time to first visible mark, time to completion, main-thread long tasks, peak extra memory, live ranges and rectangle reads. Verify zero per-token nodes and zero geometry reads for offscreen labels. |
| Feed appends, recycles and removes blocks while scrolling | Track queue depth, worker calls and retained nodes. Unchanged cached blocks require no new calls. Queue and memory must settle after scrolling stops. |
| Twenty mode switches on a stable page | Compare p50 and p95 time to the next painted frame. Require zero new inference calls and the same final ranges as a fresh render. |
| Off, navigation or revocation during inference | Deliver a delayed reply after cancellation. It must leave zero stale marks. Other extensions’ marks survive. Reopen Chrome while Off and verify zero analysis jobs. |

The sample article exercises styling and controls. The experiment below isolates the cost of setting up highlights on a long page. The remaining scenarios require the production page controller and model.

## Rendering experiment

Run `bun run bench:overlays` after `bun run browser:install`. The [benchmark](../apps/extension/browser/measure-overlays.ts) builds 1,000 paragraphs with 100 words each. It marks the same two words in every ten-word sentence, either for the initial viewport or for the entire article. Each trial starts on an unmarked page. Three warmups precede 20 measured trials per condition, alternating the order. Save the JSON output to compare runs.

Two local runs used headless Chrome 161.0.8219.4 on an Apple M4 Max, Darwin 25.5.0, with a 1280 × 800 viewport. Each cell shows the first and second runs in order.

| Initial work | Ranges | Create and register ranges, p95 | Time until next animation frame, p95 |
| --- | ---: | ---: | ---: |
| Visible paragraphs | 50 | 0.1 ms / 0.1 ms | 17.5 ms / 16.7 ms |
| Entire article | 10,000 | 7.0 ms / 3.1 ms | 20.1 ms / 17.6 ms |

Give visible blocks priority. Registering their highlights first reduced synchronous work on this fixture. The smaller measurement was near the timer’s resolution. The [next frame callback](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame) includes scheduling delay and cannot tell us when pixels appeared on screen. Neither measurement includes inference, text extraction, label placement or the cost of keeping highlights current while scrolling. Test those separately before setting a release budget.
