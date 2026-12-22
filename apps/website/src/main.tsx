import { useState } from "react";
import { createRoot } from "react-dom/client";
import metrics from "../figures/metrics.json";
import followUp from "../figures/recall.json";
import sample from "../figures/sample.json";
import matchedChrome from "../figures/matched-chrome.json";

const { subtext, gpttrace } = metrics;
const jsonLink = (data: object) => "data:application/json;charset=utf-8," + encodeURIComponent(JSON.stringify(data, null, 2));
const originalDownload = jsonLink(metrics);
const latestDownload = jsonLink({ ...followUp, sample, matchedChrome });
const local = subtext.binary;
const reference = gpttrace.binary;
const human = local.false_positive + local.true_negative;
const ai = local.true_positive + local.false_negative;
const count = (n: number) => n.toLocaleString("en-US");
const percent = (rate: number) => `${(rate * 100).toFixed(2)}%`;
const mb = (bytes: number) => (bytes / 1e6).toFixed(2);

function Switcher({ name, options, second, select }: {
  readonly name: string;
  readonly options: readonly [string, string];
  readonly second: boolean;
  readonly select: (second: boolean) => void;
}) {
  return (
    <div className="switcher" role="radiogroup" aria-label={name}>
      {options.map((option, i) => (
        <label key={option}>
          <input type="radio" name={name} checked={second === (i === 1)}
            onChange={() => select(i === 1)} />
          <span>{option}</span>
        </label>
      ))}
    </div>
  );
}

function DetectionCurve() {
  const [zoom, setZoom] = useState(false);
  const plot = zoom ? "roc-zoom" : "roc";
  return (
    <figure>
      <div className="row">
        <h2>ROC curve</h2>
        <Switcher name="False positive range" options={["Full range", "0–5%"]} second={zoom} select={setZoom} />
      </div>
      <picture>
        <source media="(max-width: 500px)" srcSet={`./${plot}-small.svg`} width="360" height="290" />
        <img src={`./${plot}.svg`} width="570" height="355"
          alt={`AI recall against the false positive rate, from 0 to ${zoom ? 5 : 100}%. Subtext detects ${percent(local.recall)} of AI texts and wrongly flags ${percent(local.fpr)} of human texts.`} />
      </picture>
      <figcaption aria-live="polite">
        {zoom
          ? "The dashed line marks our 1% limit. GPTTrace’s cutoff falls outside this view."
          : "Markers show the cutoffs fixed before testing. The dashed line shows chance."}
      </figcaption>
    </figure>
  );
}

function Comparison() {
  const rows = [
    ["AUROC", local.auroc.toFixed(4), reference.auroc.toFixed(4)],
    ["Precision", percent(local.precision), percent(reference.precision)],
    ["AI recall", percent(local.recall), percent(reference.recall)],
    ["F1 score", local.f1.toFixed(4), reference.f1.toFixed(4)],
    ["False positive rate", percent(local.fpr), percent(reference.fpr)],
    ["False negative rate", percent(local.fnr), percent(reference.fnr)],
    ["Model size", `${mb(subtext.model_bytes)} MB`, `${mb(gpttrace.model_bytes)} MB`],
  ];
  return (
    <section>
      <div className="row"><h2>Model comparison</h2></div>
      <table aria-label="Whole-document results">
        <thead>
          <tr>
            <th scope="col">Metric</th>
            <th scope="col" className="subtext">Subtext</th>
            <th scope="col" className="reference">GPTTrace</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, a, b]) => (
            <tr key={label}><th scope="row">{label}</th><td>{a}</td><td>{b}</td></tr>
          ))}
        </tbody>
      </table>
      <p className="note">
        Subtext wrongly flagged {local.false_positive} of {count(human)} human texts as AI.
        Its <strong>{percent(local.fpr)}</strong> false-positive rate exceeds our <strong>1% limit</strong>.
      </p>
    </section>
  );
}

function Errors() {
  const [length, setLength] = useState(false);
  const group = length ? "words" : "domain";
  const rows = Object.entries(length ? subtext.by_words : subtext.by_domain);
  return (
    <section className="section">
      <div className="row">
        <h2>Subtext error rates</h2>
        <Switcher name="Group errors by" options={["Domain", "Word count"]} second={length} select={setLength} />
      </div>
      <div className="pair" aria-live="polite">
        {(["human", "ai"] as const).map((side) => {
          const isHuman = side === "human";
          const description = rows.map(([name, data]) => {
            const label = length ? name + " words" : name.replaceAll("_", " ");
            return `${label} ${percent(isHuman ? data.fpr : data.fnr)}`;
          });
          return (
            <figure key={side}>
              <figcaption>
                <div className="row">
                  <h3>{isHuman ? "False positive rate" : "False negative rate"}</h3>
                  <span>Lower is better</span>
                </div>
                {isHuman
                  ? `Subtext wrongly flagged ${count(local.false_positive)} of ${count(human)} human texts as AI.`
                  : `Subtext missed ${count(local.false_negative)} of ${count(ai)} AI-generated texts.`}
              </figcaption>
              <picture>
                <source media="(max-width: 500px)" srcSet={`./${group}-${side}-small.svg`}
                  width="360" height={length ? 136 : 328} />
                <img src={`./${group}-${side}.svg`} width="500" height={length ? 136 : 328}
                  alt={description.join(", ")} />
              </picture>
            </figure>
          );
        })}
      </div>
    </section>
  );
}

function ChromePerformance({ matched = false }: { readonly matched?: boolean }) {
  const chrome = matched ? matchedChrome : metrics.chrome;
  return (
    <section className="section">
      <h2>{matched ? "Matched classifier in Chrome" : "Subtext in Chrome"}</h2>
      <dl>
        <div><dt>Median round trip</dt><dd>{chrome.p50_ms} ms</dd></div>
        <div><dt>95th percentile</dt><dd>{chrome.p95_ms} ms</dd></div>
        <div><dt>Sampled worker JS heap</dt><dd>{mb(chrome.heap_min_bytes)}–{mb(chrome.heap_max_bytes)} MB</dd></div>
      </dl>
      <p className="note">
        We timed 50 warm requests to the extension worker using one synthetic 1,000-word paragraph
        in Chrome 161 on an Apple M4 Max. Timings exclude startup, text extraction and painting.
        Heap samples exclude native memory and other processes.
      </p>
    </section>
  );
}

function Methodology() {
  return (
    <section id="methodology" className="section">
      <h2>Methodology</h2>
      <p>
        We scored {count(human)} human and {count(ai)} AI documents from the English{" "}
        <a href="https://huggingface.co/datasets/iitolstykh/LLMTrace_detection/tree/332053804f8798177ff2ecb1148e1839ed429ba3">LLMTrace Detection test set</a>.
        We excluded {count(subtext.mixed.documents)} mixed documents. This experiment measures whole-document
        classification. It leaves word-level highlights and model attribution untested.
      </p>
      <p>
        Subtext reads the full document and uses a cutoff calibrated on a separate human sample. We ran{" "}
        <a href="https://huggingface.co/nakas/gpttrace-ettin150-text-v5e/tree/9dadc95474b74a7be285866203788a6568b3c216">GPTTrace Ettin-150M v5e INT8</a>{" "}
        locally with a 512-token limit and an equal-logit cutoff. AUROC compares rankings across cutoffs.
        Precision, recall and error rates use each model’s own cutoff.
      </p>
      <p>
        This is a research build. Release requires a separate test on 250,000 independent human
        documents, with a one-sided 95% upper confidence bound of 1% or less. That test is still pending.
      </p>
    </section>
  );
}

const validation = followUp.final;
const compact = followUp.paired;
const candidates = [
  ["Original", "baseline"], ["Matched", "matched"], ["Both compact", "compact_blend"],
  ["Wizard Boxer", "boxer"], ["Boxer + original", "reference_baseline"],
  ["Boxer + matched", "reference_matched"], ["All three", "reference_both"],
] as const;

function Validation() {
  const [eligible, setEligible] = useState(false);
  const scope = eligible ? "eligible" : "all";
  const rows = candidates.map(([label, key]) => {
    const result = validation.models[key];
    return { label, ...(eligible ? result.eligible : result) };
  });
  const combined = validation.models.reference_baseline;
  const shown = eligible ? combined.eligible : combined;
  const humanTotal = shown.false_positive + shown.true_negative;
  const aiTotal = shown.true_positive + shown.false_negative;
  return (
    <section className="validation">
      <div className="row">
        <h2>English LLMTrace validation</h2>
        <Switcher name="Document length" options={["All lengths", "50+ words"]} second={eligible} select={setEligible} />
      </div>
      <div className="pair" aria-live="polite">
        {(["fpr", "recall"] as const).map(metric => {
          const isHuman = metric === "fpr";
          const stem = `./validation-${scope}-${metric}`;
          return (
            <figure key={metric}>
              <figcaption>
                <div className="row">
                  <h3>{isHuman ? "False positive rate" : "AI recall (true positive rate)"}</h3>
                  <span>{isHuman ? "Lower is better" : "Higher is better"}</span>
                </div>
                {isHuman
                  ? `Share of ${count(humanTotal)} human-written texts wrongly flagged as AI.`
                  : `Share of ${count(aiTotal)} AI-generated texts correctly identified as AI.`}
              </figcaption>
              <picture>
                <source media="(max-width: 500px)" srcSet={stem + "-small.svg"} width="360" height="296" />
                <img src={stem + ".svg"} width="500" height="296"
                  alt={rows.map(row => {
                    const hits = isHuman ? row.false_positive : row.true_positive;
                    return `${row.label} ${percent(row[metric])} (${count(hits)} of ${count(isHuman ? humanTotal : aiTotal)})`;
                  }).join(", ")} />
              </picture>
              <p className="chart-scale">
                {isHuman ? "0–5% scale · Dashed line at the 1% limit" : "0–100% scale · 100% means no misses"}
              </p>
            </figure>
          );
        })}
      </div>
      <p className="note" aria-live="polite">
        <strong>Boxer + original</strong> wrongly flagged {count(shown.false_positive)} of {count(humanTotal)} human texts
        ({percent(shown.fpr)}) and detected {count(shown.true_positive)} of {count(aiTotal)} AI texts ({percent(shown.recall)}).{" "}
        {eligible
          ? `This view excludes ${count(validation.human - humanTotal)} human and ${count(validation.ai - aiTotal)} AI texts under 50 words. Counting skipped AI texts as misses brings recall to ${percent(combined.recall_with_minimum)} across all lengths.`
          : `The one-sided 95% upper bound for human false flags is ${percent(combined.upper_95)}.`}
        {" "}
        Blue bars use compact models only.
        Orange bars include Wizard Boxer’s {mb(followUp.freeze.model_bytes.boxer)} MB neural model.
      </p>
    </section>
  );
}

function PairedCorpus() {
  const [subset, setSubset] = useState(false);
  const rows = subset ? candidates.map(([label, key]) => [label, sample.models[key]] as const) : [
    ["Original", compact.models.baseline],
    ["Matched", compact.models.matched],
    ["Matched, strict", compact.models.matched_strict],
    ["Both compact", compact.models.compact_blend],
  ] as const;
  return (
    <section className="section">
      <div className="row">
        <h2>Wizard Boxer’s held-out data</h2>
        <Switcher name="Human records" options={["105,322 humans", "10,000 sample"]} second={subset} select={setSubset} />
      </div>
      <p className="note" aria-live="polite">
        {subset
          ? "We ran all seven configurations on the same 10,000 distinct human texts, selected by content hash."
          : "We ran the compact classifiers on all 105,322 human records."}
        {" "}Both views use the same {count(compact.ai)} AI texts from four generators held out of
        matched training. The sources and generation methods overlap with that training set.
      </p>
      <table className="held" aria-label="Results on the paired corpus">
        <thead>
          <tr><th scope="col">Model</th><th scope="col">False positive rate</th><th scope="col">AI recall</th></tr>
        </thead>
        <tbody>
          {rows.map(([label, row]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>{percent(row.fpr)} <span>({count(row.false_positive)})</span></td>
              <td>{percent(row.recall)} <span>({count(row.true_positive)})</span></td>
            </tr>
          ))}
        </tbody>
      </table>
      {subset ? (
        <p className="note">
          Boxer + matched flagged no human texts in this sample. The one-sided 95% upper bound
          is {(100 * sample.models.reference_matched.upper_95).toFixed(3)}%. AI recall
          was {percent(sample.models.reference_matched.recall)} here and {percent(validation.models.reference_matched.recall)} on LLMTrace validation.
        </p>
      ) : <p className="note">
        The matched model caught {compact.models.matched.by_generation.fresh.detected} of 777 new texts
        and {compact.models.matched.by_generation.continuation.detected} of 200 continuations.
        Removing four repeated human texts leaves {compact.models.matched.unique_human.false_positive} false
        flags across {count(compact.models.matched.unique_human.documents)} distinct texts.
      </p>}
    </section>
  );
}

function FollowUp() {
  return (
    <>
      <Validation />
      <PairedCorpus />
      <ChromePerformance matched />
      <section id="methodology" className="section">
        <h2>Methodology</h2>
        <p>
          We trained the {mb(followUp.freeze.model_bytes.matched)} MB matched classifier on{" "}
          {count(followUp.freeze.matched_training.pairs)} human and AI pairs about the same topics.
          We fixed both cutoffs on {count(followUp.freeze.matched_training.controls)} separate human
          documents. The stricter cutoff allows fewer false flags during calibration.
        </p>
        <p>
          We removed topics that overlapped earlier tests or local research data from the{" "}
          <a href="https://huggingface.co/datasets/iitolstykh/LLMTrace_detection/tree/332053804f8798177ff2ecb1148e1839ed429ba3">LLMTrace validation split</a>.
          Each model scored the same {count(validation.human + validation.ai)} fully human or AI documents.
          The table uses separate <a href="https://huggingface.co/datasets/brecht18/wizard-boxer-data/tree/596ac5a976ba90e55f71e1e59148da84e8df738b">Wizard Boxer data</a>.
          We ran the <a href="https://github.com/benjamin-recht/wizard-boxer/releases/tag/v0.3.1">neural reference</a> locally with its published 0.8739 cutoff.
        </p>
        <p>
          These experiments measure whole documents. Highlight accuracy remains untested. Release
          requires 250,000 independent human controls and a one-sided 95% upper bound of at most 1%
          for any highlight across all three modes.
        </p>
      </section>
    </>
  );
}

function App() {
  const [original, setOriginal] = useState(false);
  return (
    <>
      <header className="row">
        <strong className="wordmark">Subtext</strong>
        <nav>
          <a href="#methodology">Methodology</a>
          <a href={original ? originalDownload : latestDownload}
            download={original ? "subtext-llmtrace.json" : "subtext-follow-up.json"}>Download data <span aria-hidden="true">↓</span></a>
        </nav>
      </header>
      <main>
        <div className="intro">
          <div className="row">
            <h1>Detection benchmarks</h1>
            <Switcher name="Study" options={["Follow-up", "Original test"]} second={original} select={setOriginal} />
          </div>
          <p>
            <span>{original ? "LLMTrace Detection" : "Matched-pair training"}</span>
            {original ? count(human + ai) + " English documents" : "Two evaluation sets"}
            <time dateTime="2026-12-21">Dec 21, 2026</time>
          </p>
        </div>
        {original ? (
          <>
            <div className="pair overview">
              <DetectionCurve />
              <Comparison />
            </div>
            <Errors />
            <ChromePerformance />
            <Methodology />
          </>
        ) : <FollowUp />}
      </main>
    </>
  );
}

const root = document.getElementById("root");
if (!root) throw new Error("Missing #root");
createRoot(root).render(<App />);
