# Subtext

A super minimal AI detection extension. Discern human content from AI content with ease. 

Always ships with the latest detection models trained on the current generation of models. be on the lookout for updates.

Free and open-source <3

## Design preview

Read the [PRD](docs/prd.md) or try the [sample article](apps/extension/design/index.html) in Chrome after [setup](AGENTS.md#setup-and-checks) and `bun run design`. The preview uses simulated predictions. The default extension measures text layout.

The [first benchmark](docs/research.md) covers the separate research build. Its offline paragraph classifier exceeded our 1% human false-positive limit. It is unsuitable for release.

In the [follow-up study](docs/recall.md), combining the original classifier with Wizard Boxer raised AI recall from 64.91% to 75.97% on 3,293 fresh LLMTrace documents. The observed human false-positive rate fell from 2.35% to 0.80%. The upper confidence bound was 1.20%, and the weights alone compressed to 276.65 MB. The combination remains a local research experiment.

Run `bun run website` to explore the [benchmark plots](AGENTS.md#benchmark-website) at [127.0.0.1:3000](http://127.0.0.1:3000). Compare all documents with those at least 50 words long. Switch to the original test to see the ROC curve and errors by domain and length.
