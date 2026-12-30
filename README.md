# Omarchy local AI research

Independent experiments on Apple Silicon running Omarchy Linux. Each study includes the inputs or a way to reconstruct them, the model's actual answers, and the code used to score them.

[Study 001](studies/001-inventory/) · [All 55 results](studies/001-inventory/data/results.csv) · [Research log](CHANGELOG.md) · [Share a replication](CONTRIBUTING.md)

## 200,000 tokens on an M1 Max

**Three marked fields took 7 hours 22 minutes to find with the full prompt and 3.69 seconds with eight selected lines.** The full prompt got one field in the right position. The eight-line prompt got all three.

This was a lookup in a synthetic shipping inventory. The question named the fields and the `AUDITED` marker. All three workflows ran locally with Qwen3-VL-2B-Instruct Q4_K_M on CPU. Only the full-prompt workflow sent 200,000 tokens to the model.

![Elapsed time on a logarithmic scale. Full-prompt time rose from 90 seconds at 8,192 tokens to over seven hours at 200,000. Pi search took 16 to 29 seconds across the paired runs and eight-line selection stayed under four seconds.](studies/001-inventory/timing.svg)

### Same inventory, three workflows

| Run at 200,000 source tokens, seed 2718 | Time | Correct positions | What the model saw |
| --- | ---: | ---: | --- |
| [Full prompt](studies/001-inventory/data/full/200000-2718.json) | 7 h 22 m 28 s | 1/3 | The entire prompt |
| [Pi with grep](studies/001-inventory/data/pi/200000-2718.json) | 16.63 s | 3/3 | A search task and the matching records |
| [Eight-line shortlist](studies/001-inventory/data/shortlist/200000-2718.json) | 3.69 s | 3/3 | A 211-token prompt including instructions |

The elapsed-time ratio was about **7,200× for this one lookup**. The model processed dramatically less text. The ratio compares different workflows, including startup and different CPU settings. It tells us very little about inference speed on equal inputs or about reasoning across a whole book.

### Did it repeat?

Across five inventory sizes and five seeds, both search methods placed **75 of 75 labels** correctly. The shortlist matched the exact answer string in 24 of 25 trials and Pi in 22 of 25. The remaining answers differed in spacing. At the largest size the five-run medians were **4.09 s** and **15.64 s**, respectively.

Full-prompt testing used one seed per size. The longest exact answer in that series came at 65,536 tokens. More seeds would be needed to estimate reliability or identify a context limit.

**Practical takeaway** — If a file has predictable fields, try a parser first. If the question needs a model, test how well a search tool can select the evidence before sending the entire file. These tasks deliberately make search easy.

## Check the results locally

Python 3.11 or later is enough to regenerate the inventories, replay the ranking, score all 55 saved answers and check the five full-prompt logs. No model download or network connection is required.

```sh
git clone https://github.com/ZaneRamseyGP/omarchy-local-ai-research.git
cd omarchy-local-ai-research
python3 -B check.py
```

Try a deterministic lookup on the same 200,000-token source without loading a model.

```sh
python3 -B studies/001-inventory/src/run.py fields
```

The [technical report](studies/001-inventory/) explains the error cases, measurement boundaries, and how to rerun inference. To follow new work, use **Watch → Custom → Releases** on GitHub. [Release snapshots](https://github.com/ZaneRamseyGP/omarchy-local-ai-research/releases) keep earlier data available as methods evolve.
