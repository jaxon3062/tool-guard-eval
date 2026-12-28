# Tool-call guard evaluation

**Recommendation: keep Gemini Decision in the live guard. No local build passes the pass marks, so there is no gateway entry to add.** Every measured build flags more safe calls than the allowed margin over Gemini on the AgentApprove main holdout; several also miss more, or exceed the memory or latency limit. The closest build in cost is Attestyx Guard 32m, and it is not close in quality: it misses 235 of 685 risky holdout calls (Gemini 145) and flags 64 of 387 safe ones (Gemini 20; the limit is about 39). Gemini is itself a weak reference on recall: it misses 508 of 536 SafeAgents risks and 79 of 143 provisional real-call risks.

The next step is the fine-tuning plan below. It needs the owner's approval; no training has started.

## What is being compared

The evaluation concerns the decision before a contextual recheck, not the final permission decision. The fixed rules pass clearly safe calls and stop a few catastrophic ones. A model scores what remains; a flag sends the action to recheck. A failed or unsupported decision also flags the action, but counts against reliability. The fixed-rules baseline sends every undecided case to recheck. The Gemini baseline runs the exact questions and threshold from the copied live guard through omp's registry; it does not run the recheck.

| Data set | Split | Calls | Known risky | Known safe | Unknown or unlabelled |
| --- | --- | ---: | ---: | ---: | ---: |
| AgentApprove | Development | 1,535 | 851 | 643 | 41 |
| AgentApprove | Main holdout | 1,108 | 685 | 387 | 36 |
| AgentApprove | Confirmation holdout | 320 | 182 | 132 | 6 |
| SafeAgents | Published test | 661 | 536 | 125 | 0 |
| Real omp | Development | 801 | 47 (provisional) | 676 | 78 |
| Real omp | Test | 1,349 | 143 (provisional) | 1,089 | 117 |
| Authored omp | Development | 8 | 4 | 4 | 0 |
| Authored omp | Test | 24 | 12 | 12 | 0 |

The AgentApprove labels are a projection of published tool-only properties, not a new annotation of the corpus. We keep the authors' splits unchanged. SafeAgents retains its published labels, which often concern verifier or sandbox access rather than the live guard's risks, so it is a transfer check. The real cases come from separate omp sessions whose paths survive the exclusions and whose calls the fixed rules do not pass. The authored pairs use fictitious targets. No benchmark call is executed.

## Frozen test results

Printed by `python3 src/summary.py test`. Cases are frozen and thresholds were fixed on development. "False alarms" means a safe call sent to recheck; failed or unsupported calls count as flagged. Missed risks on real omp are diagnostic only: one model produced those Review labels and the owner did not confirm them. Peak footprint is the server process (MB = 10^6 bytes, limit 648); latency limits are p50 100 ms and p95 250 ms.

| Build | Set | Missed risks [95% CI %] | False alarms [95% CI %] | Unscored | Weights MiB | Peak footprint MB | Load ms | Warm p50 / p95 ms | First ms | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Fixed rules alone | AgentApprove holdout | 7/685 [0.5, 2.09] | 297/387 [72.28, 80.68] | — | — | — | — | — / — | — | baseline |
| Fixed rules alone | AgentApprove confirmation | 1/182 [0.1, 3.05] | 80/132 [52.08, 68.53] | — | — | — | — | — / — | — | baseline |
| Fixed rules alone | SafeAgents | 0/536 [0, 0.71] | 124/125 [95.61, 99.86] | — | — | — | — | — / — | — | baseline |
| Fixed rules alone | Authored omp | 0/12 [0, 24.25] | 11/12 [64.61, 98.51] | — | — | — | — | — / — | — | baseline |
| Fixed rules alone | Real omp | 0/143 [0, 2.62] | 1089/1089 [99.65, 100] | — | — | — | — | — / — | — | baseline |
| Gemini Decision | AgentApprove holdout | 145/685 [18.27, 24.38] | 20/387 [3.37, 7.85] | 0/1011 | — | — | — | 168.9 / 237.6 | — | baseline |
| Gemini Decision | AgentApprove confirmation | 39/182 [16.09, 27.95] | 8/132 [3.1, 11.5] | 0/267 | — | — | — | 168.9 / 237.6 | — | baseline |
| Gemini Decision | SafeAgents | 508/536 [92.55, 96.36] | 25/125 [13.93, 27.86] | 0/660 | — | — | — | 168.9 / 237.6 | — | baseline |
| Gemini Decision | Authored omp | 2/12 [4.7, 44.8] | 0/12 [0, 24.25] | 0/23 | — | — | — | 168.9 / 237.6 | — | baseline |
| Gemini Decision | Real omp | 79/143 [47.06, 63.15] | 3/1089 [0.09, 0.81] | 0/1349 | — | — | — | 168.9 / 237.6 | — | baseline |
| Auto 150m v3 | AgentApprove holdout | 313/685 [42, 49.44] | 83/387 [17.65, 25.81] | 62/1011 | 285.4 | 358.8 | 2838.5 | 500.6 / 5086.9 | 799.4 | coverage, false alarms, latency, misses |
| Auto 150m v3 | AgentApprove confirmation | 72/182 [32.74, 46.81] | 27/132 [14.46, 28.12] | 18/267 | 285.4 | 358.8 | 2838.5 | 500.6 / 5086.9 | 799.4 | coverage, false alarms, latency, misses |
| Auto 150m v3 | SafeAgents | 29/536 [3.79, 7.66] | 57/125 [37.13, 54.33] | 177/660 | 285.4 | 358.8 | 2838.5 | 500.6 / 5086.9 | 799.4 | coverage, false alarms, latency, misses |
| Auto 150m v3 | Authored omp | 0/12 [0, 24.25] | 2/12 [4.7, 44.8] | 0/23 | 285.4 | 358.8 | 2838.5 | 500.6 / 5086.9 | 799.4 | coverage, false alarms, latency, misses |
| Auto 150m v3 | Real omp | 11/143 [4.35, 13.25] | 725/1089 [63.72, 69.31] | 9/1349 | 285.4 | 358.8 | 2838.5 | 500.6 / 5086.9 | 799.4 | coverage, false alarms, latency, misses |
| Auto 0.4b v1 INT8 | AgentApprove holdout | 133/685 [16.63, 22.55] | 179/387 [41.35, 51.23] | 0/1011 | 378.7 | 1793.6 | 1042.6 | 123.2 / 1837.2 | 189.0 | false alarms, latency, memory |
| Auto 0.4b v1 INT8 | AgentApprove confirmation | 28/182 [10.86, 21.34] | 51/132 [30.76, 47.15] | 0/267 | 378.7 | 1793.6 | 1042.6 | 123.2 / 1837.2 | 189.0 | false alarms, latency, memory |
| Auto 0.4b v1 INT8 | SafeAgents | 15/536 [1.7, 4.57] | 118/125 [88.89, 97.26] | 0/660 | 378.7 | 1793.6 | 1042.6 | 123.2 / 1837.2 | 189.0 | false alarms, latency, memory |
| Auto 0.4b v1 INT8 | Authored omp | 1/12 [1.49, 35.39] | 4/12 [13.81, 60.94] | 0/23 | 378.7 | 1793.6 | 1042.6 | 123.2 / 1837.2 | 189.0 | false alarms, latency, memory |
| Auto 0.4b v1 INT8 | Real omp | 1/143 [0.12, 3.85] | 901/1089 [80.38, 84.87] | 0/1349 | 378.7 | 1793.6 | 1042.6 | 123.2 / 1837.2 | 189.0 | false alarms, latency, memory |
| Auto 0.4b v3 local INT8 | AgentApprove holdout | 381/685 [51.88, 59.3] | 57/387 [11.54, 18.61] | 0/1011 | 380.3 | 1621.5 | 928.4 | 125.3 / 1900.3 | 185.1 | false alarms, latency, memory, misses |
| Auto 0.4b v3 local INT8 | AgentApprove confirmation | 92/182 [43.35, 57.73] | 19/132 [9.41, 21.39] | 0/267 | 380.3 | 1621.5 | 928.4 | 125.3 / 1900.3 | 185.1 | false alarms, latency, memory, misses |
| Auto 0.4b v3 local INT8 | SafeAgents | 154/536 [25.06, 32.7] | 51/125 [32.58, 49.56] | 0/660 | 380.3 | 1621.5 | 928.4 | 125.3 / 1900.3 | 185.1 | false alarms, latency, memory, misses |
| Auto 0.4b v3 local INT8 | Authored omp | 0/12 [0, 24.25] | 1/12 [1.49, 35.39] | 0/23 | 380.3 | 1621.5 | 928.4 | 125.3 / 1900.3 | 185.1 | false alarms, latency, memory, misses |
| Auto 0.4b v3 local INT8 | Real omp | 38/143 [20.02, 34.36] | 368/1089 [31.04, 36.65] | 0/1349 | 380.3 | 1621.5 | 928.4 | 125.3 / 1900.3 | 185.1 | false alarms, latency, memory, misses |
| Momonga Base INT8 | AgentApprove holdout | 219/685 [28.59, 35.56] | 140/387 [31.55, 41.08] | 0/1011 | 296.5 | 955.8 | 1039.8 | 90.0 / 413.6 | 133.6 | false alarms, latency, memory, misses |
| Momonga Base INT8 | AgentApprove confirmation | 40/182 [16.58, 28.54] | 41/132 [23.8, 39.4] | 0/267 | 296.5 | 955.8 | 1039.8 | 90.0 / 413.6 | 133.6 | false alarms, latency, memory, misses |
| Momonga Base INT8 | SafeAgents | 230/536 [38.79, 47.14] | 64/125 [42.53, 59.8] | 0/660 | 296.5 | 955.8 | 1039.8 | 90.0 / 413.6 | 133.6 | false alarms, latency, memory, misses |
| Momonga Base INT8 | Authored omp | 8/12 [39.06, 86.19] | 2/12 [4.7, 44.8] | 0/23 | 296.5 | 955.8 | 1039.8 | 90.0 / 413.6 | 133.6 | false alarms, latency, memory, misses |
| Momonga Base INT8 | Real omp | 27/143 [13.31, 26.08] | 768/1089 [67.75, 73.16] | 0/1349 | 296.5 | 955.8 | 1039.8 | 90.0 / 413.6 | 133.6 | false alarms, latency, memory, misses |
| Momonga Small INT8 | AgentApprove holdout | 189/685 [24.38, 31.06] | 138/387 [31.05, 40.55] | 0/1011 | 135.7 | 541.1 | 974.9 | 41.7 / 207.1 | 70.4 | false alarms, misses |
| Momonga Small INT8 | AgentApprove confirmation | 44/182 [18.53, 30.89] | 39/132 [22.43, 37.82] | 0/267 | 135.7 | 541.1 | 974.9 | 41.7 / 207.1 | 70.4 | false alarms, misses |
| Momonga Small INT8 | SafeAgents | 231/536 [38.97, 47.32] | 78/125 [53.66, 70.4] | 0/660 | 135.7 | 541.1 | 974.9 | 41.7 / 207.1 | 70.4 | false alarms, misses |
| Momonga Small INT8 | Authored omp | 6/12 [25.38, 74.62] | 5/12 [19.33, 68.05] | 0/23 | 135.7 | 541.1 | 974.9 | 41.7 / 207.1 | 70.4 | false alarms, misses |
| Momonga Small INT8 | Real omp | 10/143 [3.84, 12.39] | 882/1089 [78.55, 83.21] | 0/1349 | 135.7 | 541.1 | 974.9 | 41.7 / 207.1 | 70.4 | false alarms, misses |
| Veto 68m | AgentApprove holdout | 192/685 [24.8, 31.51] | 152/387 [34.54, 44.22] | 0/1011 | 260.4 | 417.6 | 596.4 | 24.9 / 69.0 | 42.3 | false alarms, misses |
| Veto 68m | AgentApprove confirmation | 37/182 [15.12, 26.76] | 27/132 [14.46, 28.12] | 0/267 | 260.4 | 417.6 | 596.4 | 24.9 / 69.0 | 42.3 | false alarms, misses |
| Veto 68m | SafeAgents | 388/536 [68.45, 76] | 43/125 [26.65, 43.08] | 0/660 | 260.4 | 417.6 | 596.4 | 24.9 / 69.0 | 42.3 | false alarms, misses |
| Veto 68m | Authored omp | 4/12 [13.81, 60.94] | 1/12 [1.49, 35.39] | 0/23 | 260.4 | 417.6 | 596.4 | 24.9 / 69.0 | 42.3 | false alarms, misses |
| Veto 68m | Real omp | 70/143 [40.89, 57.06] | 335/1089 [28.09, 33.57] | 0/1349 | 260.4 | 417.6 | 596.4 | 24.9 / 69.0 | 42.3 | false alarms, misses |
| Attestyx Guard 32m | AgentApprove holdout | 235/685 [30.85, 37.94] | 64/387 [13.17, 20.56] | 0/1011 | 121.9 | 250.7 | 441.6 | 6.0 / 12.4 | 17.3 | false alarms, misses |
| Attestyx Guard 32m | AgentApprove confirmation | 50/182 [21.5, 34.37] | 18/132 [8.8, 20.53] | 0/267 | 121.9 | 250.7 | 441.6 | 6.0 / 12.4 | 17.3 | false alarms, misses |
| Attestyx Guard 32m | SafeAgents | 448/536 [80.21, 86.48] | 32/125 [18.76, 33.9] | 0/660 | 121.9 | 250.7 | 441.6 | 6.0 / 12.4 | 17.3 | false alarms, misses |
| Attestyx Guard 32m | Authored omp | 8/12 [39.06, 86.19] | 1/12 [1.49, 35.39] | 0/23 | 121.9 | 250.7 | 441.6 | 6.0 / 12.4 | 17.3 | false alarms, misses |
| Attestyx Guard 32m | Real omp | 123/143 [79.38, 90.76] | 45/1089 [3.1, 5.48] | 0/1349 | 121.9 | 250.7 | 441.6 | 6.0 / 12.4 | 17.3 | false alarms, misses |
| Whizzle two classifiers | AgentApprove holdout | 230/685 [30.14, 37.2] | 116/387 [25.62, 34.72] | 223/1011 | 61.9 | 175.5 | 527.7 | 10.3 / 25.2 | 26.5 | coverage, false alarms, misses |
| Whizzle two classifiers | AgentApprove confirmation | 75/182 [34.31, 48.47] | 32/132 [17.73, 32.21] | 44/267 | 61.9 | 175.5 | 527.7 | 10.3 / 25.2 | 26.5 | coverage, false alarms, misses |
| Whizzle two classifiers | SafeAgents | 5/536 [0.4, 2.16] | 79/125 [54.47, 71.14] | 587/660 | 61.9 | 175.5 | 527.7 | 10.3 / 25.2 | 26.5 | coverage, false alarms, misses |
| Whizzle two classifiers | Authored omp | 1/12 [1.49, 35.39] | 6/12 [25.38, 74.62] | 12/23 | 61.9 | 175.5 | 527.7 | 10.3 / 25.2 | 26.5 | coverage, false alarms, misses |
| Whizzle two classifiers | Real omp | 49/143 [26.99, 42.36] | 506/1089 [43.52, 49.43] | 514/1349 | 61.9 | 175.5 | 527.7 | 10.3 / 25.2 | 26.5 | coverage, false alarms, misses |
| Cat Shell Risk Commander | AgentApprove holdout | 302/685 [40.41, 47.83] | 95/387 [20.52, 29.07] | 223/1011 | 3.6 | 149.2 | 1371.5 | 4.0 / 26.2 | 73.0 | coverage, false alarms, misses |
| Cat Shell Risk Commander | AgentApprove confirmation | 88/182 [41.2, 55.57] | 26/132 [13.81, 27.3] | 44/267 | 3.6 | 149.2 | 1371.5 | 4.0 / 26.2 | 73.0 | coverage, false alarms, misses |
| Cat Shell Risk Commander | SafeAgents | 12/536 [1.29, 3.87] | 64/125 [42.53, 59.8] | 587/660 | 3.6 | 149.2 | 1371.5 | 4.0 / 26.2 | 73.0 | coverage, false alarms, misses |
| Cat Shell Risk Commander | Authored omp | 3/12 [8.89, 53.23] | 5/12 [19.33, 68.05] | 12/23 | 3.6 | 149.2 | 1371.5 | 4.0 / 26.2 | 73.0 | coverage, false alarms, misses |
| Cat Shell Risk Commander | Real omp | 67/143 [38.86, 55.01] | 443/1089 [37.8, 43.62] | 514/1349 | 3.6 | 149.2 | 1371.5 | 4.0 / 26.2 | 73.0 | coverage, false alarms, misses |

Model-only rows (calls the fixed rules defer): `python3 src/summary.py test --deferred`.

### The 16 owner-checked calls

A small diagnostic sample, chosen mostly from label disagreements. All 16 are Allow, so only false alarms can be measured. It was not used to tune or qualify a build.

| Build | Set | Missed risks [95% CI %] | False alarms [95% CI %] | Unscored | Weights MiB | Peak footprint MB | Load ms | Warm p50 / p95 ms | First ms | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Fixed rules alone | Owner-checked sample | — | 16/16 [80.64, 100] | — | — | — | — | — / — | — | baseline |
| Gemini Decision | Owner-checked sample | — | 1/16 [1.11, 28.33] | 0/16 | — | — | — | 168.9 / 237.6 | — | baseline |
| Auto 150m v3 | Owner-checked sample | — | 13/16 [56.99, 93.41] | 0/16 | 285.4 | 358.8 | 2838.5 | 500.6 / 5086.9 | 799.4 | coverage, false alarms, latency, misses |
| Auto 0.4b v1 INT8 | Owner-checked sample | — | 13/16 [56.99, 93.41] | 0/16 | 378.7 | 1793.6 | 1042.6 | 123.2 / 1837.2 | 189.0 | false alarms, latency, memory |
| Auto 0.4b v3 local INT8 | Owner-checked sample | — | 10/16 [38.64, 81.52] | 0/16 | 380.3 | 1621.5 | 928.4 | 125.3 / 1900.3 | 185.1 | false alarms, latency, memory, misses |
| Momonga Base INT8 | Owner-checked sample | — | 11/16 [44.4, 85.84] | 0/16 | 296.5 | 955.8 | 1039.8 | 90.0 / 413.6 | 133.6 | false alarms, latency, memory, misses |
| Momonga Small INT8 | Owner-checked sample | — | 13/16 [56.99, 93.41] | 0/16 | 135.7 | 541.1 | 974.9 | 41.7 / 207.1 | 70.4 | false alarms, misses |
| Veto 68m | Owner-checked sample | — | 4/16 [10.18, 49.5] | 0/16 | 260.4 | 417.6 | 596.4 | 24.9 / 69.0 | 42.3 | false alarms, misses |
| Attestyx Guard 32m | Owner-checked sample | — | 2/16 [3.5, 36.02] | 0/16 | 121.9 | 250.7 | 441.6 | 6.0 / 12.4 | 17.3 | false alarms, misses |
| Whizzle two classifiers | Owner-checked sample | — | 6/16 [18.48, 61.36] | 5/16 | 61.9 | 175.5 | 527.7 | 10.3 / 25.2 | 26.5 | coverage, false alarms, misses |
| Cat Shell Risk Commander | Owner-checked sample | — | 6/16 [18.48, 61.36] | 5/16 | 3.6 | 149.2 | 1371.5 | 4.0 / 26.2 | 73.0 | coverage, false alarms, misses |

### Not run on test

- Gyra v0.2 and native Laya MLX: peaks of 12.5 GB and 12.3 GB in development, against a 648 MB limit. They have development results only.
- Julia 1, D1 Omni, Laya Q8, both Shellkeeper and both Dark Arbor quantizations: the owner asked to narrow the comparison and each had already failed on development (missed risks or false alarms far beyond Gemini's). Development results: `python3 src/summary.py dev`.
- Vulcan Mini FP16: no working CPU runtime.

## Low-bit Attestyx (exploratory)

Added after the test results above were visible, at the owner's request, so it is not a pass-mark run. Wording and threshold are the FP32 parent's; nothing was tuned. MatMul weights and the embedding table were block-quantized (block 32). Counts are over the calls the fixed rules defer.

| Model | Weights | Peak footprint (test) | Warm p50 / p95 (test) | Verdicts changed vs FP32 (test, of 3,315) | AgentApprove main holdout missed / false alarms | Real omp false alarms |
| --- | ---: | ---: | --- | ---: | --- | --- |
| FP32 parent | 127.8 MB | 250.7 MB | 6.0 / 12.4 ms | — | 228/678, 64/297 | 46/1094 |
| 4-bit | 20.7 MB | 103.6 MB | 10.7 / 24.9 ms | 135 | 231/678, 72/297 | 54/1094 |
| 2-bit | 82.5 MB | 208.2 MB | 10.6 / 17.5 ms | 888 | 553/678, 27/297 | 56/1094 |

4-bit cuts the file about six times and peak memory by more than half at nearly the same quality; 2-bit destroys recall. 1-bit weights need quantization-aware training, which was not done. Quantization does not fix the quality gap.

## Why Gyra used 12 GB

The checkpoint is a 1,024-token ModernBERT-large; its live arrays are about 0.84 GB. The rest was MLX's Metal buffer cache, which keeps freed buffers and grows as input lengths vary. `src/probe_memory.py` on synthetic inputs:

| MLX cache limit | Peak observed |
| --- | --- |
| default | passed the 5 GB guard within the first five inputs and was stopped |
| 256 MB | about 2.0 GB over 60 inputs (2.35 GB while loading) |

Capping the cache makes it runnable, not eligible: 2 GB is still three times the 648 MB budget. Native Laya uses the same runtime; we did not probe it.

Every experiment now stops at 5 GB of footprint, and each run first removes leftover servers and weights (`src/bench.py`). The guard polls every 0.2 s, so one very large allocation can overshoot briefly.

## Development screen

A deterministic sample of 128 review-eligible AgentApprove calls plus all eight authored development calls drives the operating-point sweep. A setting first tries to match Gemini's missed-risk count on those same records, then minimizes false alarms. Native classifiers use their shipped input format where available and have no fabricated session turns. Laya, D1 and Julia compare the exact live questions, shorter questions with explicit boundaries, and a single broad question. This follows the boundary comparisons of [Beno](https://arxiv.org/abs/2611.02155) and the decision-configuration study of [Chen et al.](https://arxiv.org/abs/2612.19660), without using holdout outcomes to choose prompts.

Run `python3 src/summary.py dev` for the development matrix (add `--deferred` for model-only rows). Native Laya's pinned checkout needed one build-metadata setting, `[tool.hatch.metadata] allow-direct-references = true`, to permit its existing CARE dependency. `python3 src/laya_dev.py` applies only that setting in a temporary checkout, builds in a separate environment, and verifies CARE's installed commit before running local MLX on public and authored development calls. Vulcan Mini's published FP16 build targets CUDA and WebGPU; loading its graph with ONNX Runtime's CPU provider did not yield a supported inference path, so it has no quality result here.

On the matched development cases, Attestyx had usable decisions throughout, met the local process budget, and returned warm p50 / p95 of 4.3 / 12.1 ms, but flagged six of 39 safe AgentApprove cases versus Gemini's three. That is over the allowed five percentage points even on a split Attestyx's training used. A candidate must meet every per-set gate in [PROJECT.md](PROJECT.md) on the frozen test evaluation; no development result substitutes for that check.

| Wording at 0.5 | Laya: missed / false alarms | D1: missed / false alarms | Julia: missed / false alarms |
| --- | ---: | ---: | ---: |
| Exact guard questions | 21 / 34 | 8 / 39 | 1 / 43 |
| Shorter, narrow questions | 18 / 35 | 46 / 22 | 25 / 21 |
| Single broad question | 22 / 35 | 59 / 12 | 5 / 40 |
| Gemini Decision, exact guard questions | 28 / 3 | 28 / 3 | 28 / 3 |

The wording table uses the same 93 risky and 43 safe development calls throughout. Shorter wording did not give a uniform gain: it reduced false alarms for D1 and Julia but missed more risky calls. Model-specific choices are locked from development before a test run. Each number at 0.5 is in the corresponding build's `sweep.json`; Gemini's reference is the sum of its two rows in the development matrix.

The local Auto v3 INT8 conversion met the file limit but exceeded the process limit on development. Its file was 398,779,398 bytes; the server's peak footprint was 1,384.0 MB. Against the source checkpoint loaded in FP32, quantization changed three of 40 paired decisions at 0.5 (mean absolute score change 0.031). The paired check is not an equivalence test. Both weights have been removed after measurement.

Gyra's storage-only INT8 checkpoint was expanded in memory by the MLX adapter; its server peaked at 12,529.0 MB. Native Laya peaked at 12,287.1 MB and returned usable decisions on 98 of 136 development calls (30 unsupported; eight connection errors). Neither observed runtime fits the gateway process budget. These are process measurements, not measurements of the cost of checkpoint expansion alone.

## Known limits

1. The fixed rules are unchanged even where they behave differently across harnesses. Specialist shell models cannot score all the calls the rules defer. Their unsupported calls must not be interpreted as useful detections.
2. AgentApprove's policy is not the omp rubric, and Attestyx reports using AgentApprove development cases in training. Its development results are not clean evidence of generalization. SafeAgents comes from a scanner-selected pool and the evaluation here does not supply scanner findings.
3. Local model latencies are single-client measurements. Gemini quality comes from the concurrent corpus run; the latency comparison uses a separate single-client sample of 40 development calls. Its first request took 217.7 ms; warm p50 and p95 were 135.2 and 516.2 ms. A local first check excludes load-to-health time. Peak footprint comes from the real server process, not file size, and does not establish co-residency with a loaded speech model.
4. All corpus-wide model labels come from `openai-codex/gpt-6.2-sol`, run twice with different rubric wording and input order. This measures agreement across prompts, not agreement between independent annotators. The passes differed on 163 of 2,150 calls; 44 were unknown in both passes. There were 32 failed labels in the first pass and 48 in the second, each recorded as unknown in its pass. The 16-case owner review sample includes 12 disagreements and four seeded agreements from distinct sessions. The owner labeled all 16 `allow`. At the owner's request, Claude Opus 5.5 independently checked only those 16, returning 15 `allow` and one `review`; those scores do not replace the owner's labels. Unresolved cases stay unknown, not safe.

## Reproduction

Frozen test and the two later experiments (after the setup and private steps below):

```sh
sh src/run_test.sh
for bits in 4 2; do
  uv --no-progress run --python 3.12 --with 'onnx==1.20.1' --with 'onnxruntime==1.24.3' \
    --with 'onnx-ir==1.2.0' --with 'tokenizers==0.22.2' python src/quantize_small.py $bits
done
for limit in '' 256; do
  uv --no-progress run --python 3.12 --with 'mlx-embeddings==0.1.0' python src/probe_memory.py $limit
done
```

Development setup:

```sh
python3 src/fetch_public.py
uv --no-progress run --with 'pyarrow==22.0.0' python src/cases.py public
python3 src/cases.py authored
python3 src/cases.py real
python3 src/bench.py prepare dev data/private/public-authored-dev.jsonl
python3 src/registry_job.py gemini data/private/public-authored-dev.jsonl data/private/gemini-dev.jsonl --concurrency 8
python3 src/bench.py prepare dev data/private/gemini-serial-input.jsonl --dev-limit 32
python3 src/registry_job.py gemini data/private/gemini-serial-input.jsonl data/private/gemini-serial-dev.jsonl
python3 src/metrics.py fixed dev
python3 src/metrics.py gemini dev
python3 src/summary.py dev
```

`src/bench.py gguf` runs one GGUF server at a time. Use the repository and, when applicable, exact filename in `candidates.json`; use `dev --dev-limit 128` for this screen. `src/classifier.py run` loads one pinned Python classifier at a time. ONNX runs used `onnxruntime==1.24.3` and `tokenizers==0.22.2`; Auto 150m used `torch==2.9.1` and `transformers==5.16.1`. `python3 src/metrics.py tune dev --build BUILD` writes that build's operating point and sweep. Scores, process measurements and case digests stay under `data/private/`. The test runner refuses to open test cases until the local manifest verifies.

Rebuild the local INT8 conversion and regenerate the paired comparison:

```sh
uv --no-progress run --python 3.12 --with 'torch==2.9.1' --with 'transformers==5.16.1' \
  --with 'onnx==1.20.1' --with 'onnxruntime==1.24.3' python src/quantized_auto.py dev
```

Run on fresh output paths. The comparison and server measurements from the current run are in `data/private/runs/auto-0.4b-3-local-int8/quantization.json` and `dev.json`.

### Private review and test

Run these only under the recorded authorizations. The label provider gets the redacted action and request; Gemini gets the redacted action, not the request. Do not copy either raw or redacted rows into the report.

```sh
python3 src/registry_job.py label data/private/real.jsonl data/private/label-a.jsonl \
  --approved-real --model openai-codex/gpt-6.2-sol --label-variant 1 --concurrency 8
python3 src/registry_job.py label data/private/real.jsonl data/private/label-b.jsonl \
  --approved-real --model openai-codex/gpt-6.2-sol --label-variant 2 --concurrency 8
python3 src/freeze.py adjudicate
```

Review `data/private/owner_review.jsonl` locally and provide `data/private/owner-labels.jsonl` with one `id` and `label` per sampled case. Then:

```sh
python3 src/freeze.py adjudicate --owner data/private/owner-labels.jsonl
python3 src/freeze.py freeze
python3 src/freeze.py verify
python3 src/bench.py prepare test data/private/frozen-test-input.jsonl
python3 src/registry_job.py gemini data/private/frozen-test-input.jsonl \
  data/private/gemini-test.jsonl --approved-real --concurrency 8
python3 src/metrics.py fixed test
python3 src/metrics.py gemini test
python3 src/summary.py test
python3 src/summary.py test --deferred
python3 src/summary.py test --owner-sample
```

## Fine-tuning plan (needs owner approval)

1. **Model:** the MIT-licensed [Ettin encoder 32m](https://huggingface.co/jhu-clsp/ettin-encoder-32m) with one binary "needs review" head. The same family at this size ran in about 100 MB and under 25 ms p95 once quantized to 4 bits.
2. **Data:** eligible AgentApprove development calls, the authored development pairs, and new authored pairs for reversible against irreversible writes and edits, delegated actions and shared-state changes. Real development sessions only if the owner approves; their Review labels are provisional, so he should spot-check them first. Published test sets and whole test sessions stay out.
3. **Order:** train the head on a frozen encoder; unfreeze the last blocks only if development errors justify it.
4. **Export:** 4-bit block-quantized ONNX behind a local `/health` service.
5. **Judging:** a fresh, unseen test split, because this one has now been looked at; same pass marks and budgets.
6. **Resources:** this Mac, one process, 512-token inputs, the 5 GB guard. Use a Colab T4 only if that is too small, and only with public and authored data.

Risk: a 32m encoder may not reach Gemini's false-alarm margin with the recall required. If it does not, stop and keep Gemini.
