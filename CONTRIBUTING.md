# Contributing a result

Open a [replication issue](https://github.com/ZaneRamseyGP/omarchy-local-ai-research/issues/new) with a short description and the study ID. Include failed runs as well as successful ones.

- Name the chip, memory, OS, model, quantization, runtime revision, thread count and accelerator settings.
- Record the source hash, input size, seed, question, method, output, timing boundaries and whether each answer was correct.
- Describe relevant differences such as warm caches, available power, tokenizer changes or concurrent work.
- Share only synthetic or redistributable inputs. Remove private documents, local paths, identifiers and credentials. Keep model weights and binaries out of the repository.

## What earns an update?

Start with what a reader can learn beyond the closest published result. Link that result and identify the new evidence. A measured tradeoff, an unexpected failure, a correction or an independent replication that changes confidence can all qualify. A null result counts when the comparison is informative.

Keep routine progress, feature announcements, setup tutorials and repeated runs without a new conclusion out of the research log. Distinguish what the model did from what the surrounding software enforced. Limit conclusions to the tested conditions.

## Publishing an update

Keep each study self-contained. Preserve the original records. Add a separate dataset for a replication or changed method. Use a new numbered folder for a different research question. Include a short report, machine-readable results, failure cases and a command that checks the data offline.

Run `python3 -B check.py` from the repository root. Extend it for new datasets, and include the code needed to regenerate any charts. Link the new report from the home page and add a dated [research log](CHANGELOG.md) entry. Document corrections explicitly and publish a new release so previous snapshots remain citable.
