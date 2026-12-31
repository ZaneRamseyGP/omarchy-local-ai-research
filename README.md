# Omarchy local AI research

Independent measurements on Apple Silicon running Omarchy Linux. Each study links a specific observation to the inputs, outputs and checks behind it.

| Question | What we observed on one M1 Max | Evidence |
| --- | --- | --- |
| Who stopped a click on a changed window? | The model proposed the old number twice. The controller rejected both requests before a click. | [003 · Screenshot replay](studies/003-visual-actions/) |
| Where did Vulkan help? | In six text pairs, output started sooner but generation took longer. In four image pairs, moving the projector to Vulkan cut elapsed time at a cost of about 805 MiB more GPU resident memory. | [002 · Timing and memory](studies/002-vulkan/) |
| How much of a 200,000-token inventory did a lookup need? | In one paired trial, eight selected lines yielded all three labels in 3.69 seconds. The full prompt yielded one in the right position in 7 hours 22 minutes. The question named the fields and marker. | [001 · Long context and search](studies/001-inventory/) |

## Check the evidence

Run `python3 -B check.py` with Python 3.11 or later. It verifies archived data, scores and tables offline without a model. Individual reports explain which experiments can be replayed.

## What gets published

We add results that change what a reader can conclude. That includes failures, corrections and replications that strengthen or challenge an earlier finding. We keep earlier datasets intact and document changes in the [research log](CHANGELOG.md).

[Share a result](CONTRIBUTING.md) · [Download a dated release](https://github.com/ZaneRamseyGP/omarchy-local-ai-research/releases)
