# 002 · Where did Vulkan save time on an M1 Max?

[Study 001](../001-inventory/) changed how much text the model read. Here we held inputs fixed within each pair. Two comparisons isolate different choices on a 64 GB M1 Max running Omarchy Linux, kernel 7.3.0-22-1-ARCH, Aurora and llama.cpp b13520. Both use Qwen3-VL-2B-Instruct Q4_K_M.

## Text arrived sooner even though generation took longer

All 12 processes returned the right four digits. In each of six pairs Vulkan produced visible output sooner and finished sooner. The runtime measured slower generation in all six.

| Median seconds over six prompts | CPU | Vulkan |
| --- | ---: | ---: |
| Launch to first nonblank output | 6.185 | 3.624 |
| Launch to exit | 6.940 | 4.696 |
| Evaluate 44 prompt tokens | 3.293 | 1.945 |
| Four timed generation steps | 0.675 | 0.925 |

The first output arrived 2.53–3.09 seconds earlier per pair. The generation penalty was 0.24–0.26 seconds. First output is measured at stdout, which can buffer tokens. The last two rows are internal timings and exclude startup. Four steps give very little evidence about sustained generation. We have no GPU measurement here for the 200,000-token prompt.

[Text pairs](data/text.csv) · [Commands, outputs and timing excerpts](data/text/)

Each process started fresh on AC power with warmup disabled, a fresh home and cache, affinity to CPUs 0 and 1, one inference thread, one batch thread, context 512, temperature zero and seed 2718. File pages could remain cached. CPU went first in three pairs. Sequence comes from record write order. The GPU runs reported 29/29 layers offloaded and active compute counters. An earlier 7042 pilot lacked a layer trace and is outside the comparison. The single CPU thread limits the baseline.

## The image projector changed the cost of a request

The language model stayed on Vulkan. The projector converts an image into input for the model. We changed its placement using the existing [llama.cpp options](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md). The [worker diff](src/projector.diff) shows the change.

| Pi request | CPU projector | Vulkan projector | CPU time / Vulkan time |
| --- | ---: | ---: | ---: |
| Read the waiting button | 50.76 s | 14.08 s | 3.60× |
| Look up the pictured code in 9,000 rows | 92.41 s | 16.93 s | 5.46× |
| Read the confirmation | 54.94 s | 14.06 s | 3.91× |
| Preview a JSON change | 56.08 s | 19.33 s | 2.90× |

Peak observed GPU client resident memory rose by **805–807 MiB** per pair, rounded to the nearest MiB. This counter measures the client's share of unified memory. It does not measure the change in total system memory.

Both placements passed all four checks. The lookup returned `7061 iris-927`. For the preview we checked the actual patch. Only `code` changed from `0000` to `7061` in a scratch copy, `count` stayed at 7 and the original remained unchanged.

Each time covers one full request including startup. Pi used a private server, two inference threads, context 8,192, batch 128, microbatch 64 and an F16 projector. We ran the CPU projector block first. Each task ran once per placement, so cache and order effects remain possible. A useful replication would alternate placement on identical images and repeat each pair.

[Image pairs](data/vision.csv) · [JPEGs and records](data/vision/) · [Component hashes](data/components.json)

## Check the comparison

From this folder run `python3 -B src/verify.py` to check the archived outputs, image hashes, tool calls, timings and CSVs. Use `python3 -B src/verify.py --parcels` to print the lookup table. Records retain source hashes and selected measurements. Host telemetry and unrelated logs are omitted. The checks run offline without rerunning inference or installing device drivers.
