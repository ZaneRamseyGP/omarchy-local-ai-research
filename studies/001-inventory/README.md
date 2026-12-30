# Study 001 · Finding three labels in a long inventory

[Research home](../../README.md) · [CSV](data/results.csv) · [Model and runtime fingerprints](data/runtime.json) · [Scoring code](src/verify.py)

## Question

When the information needed to answer a question is concentrated in a few marked lines, how much time does a small local model spend reading everything else? Can it still copy each label into the right slot?

Each source contains ordinary shipping records and three marked assignments for ORCHID, CANYON and HARBOR. The model is asked for just the values, in that order, separated by commas. The question supplies the marker and field names. It never supplies the values or positions.

## The largest paired trial

| Requested field | Token offset | Correct answer | Full prompt returned |
| --- | ---: | --- | --- |
| ORCHID | 7,150 | `ivory-939` | `ivory-939` |
| CANYON | 96,057 | `copper-408` | `ivory-160` |
| HARBOR | 186,996 | `ivory-160` | `ivory-408` |

The [full run](data/full/200000-2718.json) included two real labels, with the last one in the middle. The final answer combined the word from one label with the number from another. Counting only whether each value appeared would score 2/3. Checking field order scores 1/3. The JSON's `hits` array measures presence. The CSV's `correct_positions` measures placement.

The [engine log](data/full/200000-2718.log) records 200,000 tokens evaluated in a 200,192-token context. Input processing alone took 26,435.22 seconds. The KV cache occupied 21,896 MiB. Sampled peak process memory was 24,209 MiB, about 23.64 GiB. The model fit in memory and still made two assignment errors.

[Pi](data/pi/200000-2718.json) returned `ivory-939,copper-408,ivory-160`. The [shortlist](data/shortlist/200000-2718.json) returned `ivory-939, copper-408, ivory-160`. Both are correct by field. The exact-string check requires a space after each comma, a stricter rule than the user prompt.

## Results

![Time per source length for the paired seed, with correct positions shown for the full prompt](timing.svg)

| Source tokens | Full time | Full positions | Input tokens/s | Peak MiB | Pi median | Shortlist median |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8,192 | 90.26 s | 3/3 | 95.91 | 3,173.9 | 15.22 s | 3.94 s |
| 32,768 | 827.73 s | 3/3 | 40.36 | 5,888.3 | 15.40 s | 3.86 s |
| 65,536 | 3,116.55 s | 3/3 | 21.27 | 9,509.5 | 15.07 s | 3.85 s |
| 131,072 | 12,061.55 s | 2/3 | 10.94 | 16,665.7 | 15.78 s | 3.88 s |
| 200,000 | 26,548.37 s | 1/3 | 7.57 | 24,209.0 | 15.64 s | 4.09 s |

The figure uses paired seed 2718. The last two columns use medians over seeds 2718–2722. Each full run used only 2718. The 131,072-token [response](data/full/131072-2718.json) substituted `lemon-775` for `elm-775`. The other two labels were in position.

## Methods

The host was a 64 GB Apple M1 Max running Omarchy Linux. All runs used the same Qwen3-VL-2B-Instruct Q4_K_M GGUF file in text mode. CPU inference used llama.cpp revision `37ef73b56`. No image projector, GPU inference or remote API was involved.

1. **Full prompt.** A fresh llama-completion process with four CPU threads, Flash Attention, FP16 KV, temperature zero, 64 output tokens allowed and context shifting disabled. The original runner checked the token count in stderr and sampled the completion process high-water mark. Wall times include launch and completion. The five [filtered logs](data/full/) contain the context and timing lines. Only completed trials with the expected token count are included.
2. **Pi search.** The task explicitly asks for grep. Pi chose a pattern and called its native grep tool once per file. The model saw the results in an 8,192-token window. Timing includes the private server, Pi startup, search and answer with two CPU threads. The archived call records show tool and status, not the raw pattern. The CSV leaves Pi's input-token count blank because the run did not record it. Its child memory metric cannot establish total server memory.
3. **Eight lines.** The [lexical ranker](src/evidence.py) scores lines against the final question using term frequency, inverse document frequency and line length. It takes the eight highest scores, breaks ties by earlier line number and restores source order. This reduced the total prompt to 210–215 tokens. The ranker receives only the inventory and the question. The program checks reference answers separately after inference. A fresh four-thread completion used an 8,192-token window.

The original workflows exclude inventory construction, separate token counting and grading. For the largest paired trial, selection took 0.07951 s and completion took 3.6062 s. Dividing 26,548.37 by their sum gives 7,203.05. This is an elapsed-time comparison across unequal workloads and unequal answer quality. Concurrent tasks, caches and thread counts can affect timing.

## Reproduce the study

Run these commands from the root of the repository.

```sh
python3 -B check.py
cd studies/001-inventory
python3 -B src/run.py fields --size 200000 --seed 2718
```

The Python generator uses the original seeded vocabulary, bin sequence and [saved layout counts](data/layouts.json). The four counts give the number of ordinary records before, between and after the marked lines. The final count gives the number of padding words. The original tokenizer calibrated those counts. Regeneration checks SHA-256 hashes for the complete prompt, the inventory alone and the selected prompt. Offline verification checks saved counts and logs. A fresh tokenizer is required to independently recount tokens.

To inspect the selected evidence without a model, run this from the study directory.

```sh
python3 -B - <<'PY'
import sys
sys.path.insert(0, 'src')
from inventory import make, rank
prompt, lines = rank(*make(200000, 2718))
print(lines)
print(prompt)
PY
```

### Optional inference on Linux

Supply an existing copy of the exact GGUF identified in [runtime.json](data/runtime.json) and a directory of llama.cpp binaries from revision `37ef73b56`. The runner checks the model hash. The original binary hashes are provided for comparison across builds. No weights are distributed. Replace the two paths below.

```sh
BIN=/path/to/llama-bin
MODEL=/path/to/Qwen3-VL-2B-Instruct-Q4_K_M.gguf
python3 -B src/run.py shortlist --bin "$BIN" --model "$MODEL"
python3 -B src/run.py full --size 8192 --bin "$BIN" --model "$MODEL"
```

The full 200,000-token trial can take hours. Select `full --size 200000` deliberately on mains power. The replay checks Linux available memory, keeps a 12 GiB reserve and stops after 13 hours. It does not pause on battery. The original uninterrupted 200K trial recorded no battery pauses. The replay prints a separate JSON record to stdout and leaves the archived data intact.

### Optional Pi search on Omarchy

The Pi path requires the Omarchy layout with bubblewrap, iproute2, ripgrep, Pi, the installed `/usr/share/omarchy-local-ai/agent_local.py` provider helper and `llama-server`. It binds the supplied binary directory read-only inside an isolated session. Use a dedicated directory with only the runtime files. The [original Pi records](data/pi/200000-2718.json) identify the helper and server by hash. The replay calls the archived launcher directly, so startup timing can differ slightly from the original CLI wrapper.

```sh
python3 -B src/run.py pi --bin "$BIN" --model "$MODEL"
```

The replay scripts are portable adaptations of the original harness. The ranker, Pi launcher, worker and scope extension are byte-checked against archived hashes. Output timing depends on the host. The field parser is a convenient no-model reference and is excluded from the three measured workflows.

## Limits and next questions

One machine, one quantized model, one direct run per length and a single synthetic task family limit what can be inferred. The marked fields also occur in the requested order. No benchmark here tests document-wide reasoning, unmarked prose or a calibrated accuracy threshold. Future trials could randomize field order, include conflicting records, remove markers, compare a plain parser and repeat full runs across more seeds. Replications and negative results are welcome through the [contribution guide](../../CONTRIBUTING.md).
