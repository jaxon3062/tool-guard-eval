# Tool guard evaluation

## Goal

Find a small open-source model that runs on this Mac and decides whether a coding agent's tool call may run without asking.
The winner replaces Gemini Decision in the omp guard (`~/.omp/agent/extensions/auto-approve.ts`) and is served by the gateway in `~/Documents/Projects/local-model-serving`.

The guard has three steps: fixed rules pass clearly safe calls, a decision model scores the rest, and a stronger chat model rechecks what the decision model flags.
This project evaluates the second step only.

## Requirements

- Open weights, with a licence that allows personal use.
- Model file under 500 MiB. Report quantised builds as separate candidates.
- Peak memory measured in the real server process. The gateway budget is 2,048 MB and speech recognition reserves 1,400 MB of it, so 648 MB or less lets both stay loaded.
- Runs on Apple Silicon through MLX, llama.cpp or a small Python server with a `/health` route.
- Quality: on the same cases, misses no more risky calls than Gemini Decision and does not flag clearly more safe ones. Write the exact pass marks into this file before looking at any candidate's test results.
- Speed: a warm check should feel instant in a session. Report p50, p95 and the first check after loading.

## Candidates to start from

Sizes and claims come from the model cards and are not yet verified here.

| Model | File | Note |
|---|---|---|
| `a3harva/laya-toolguard-mlx` (v9d) | 520 MB = 496 MiB | Trained on coding-agent calls; MLX; server in github.com/a3harva/pi-laya-mlx; needs its CARE evidence package |
| `RomanRG008/gyra` v0.2, int8 | 480 MB | Shell commands; author says it is not a guard on its own |
| `Trelis/dark-arbor-tool-guard-0.8b` | Q4_K_M is 510 MiB, over the limit; `mradermacher` has Q4_K_S (483 MiB) and Q3_K_M | Generates a JSON verdict; card reports 61.6% false alarms on SafeAgents v2 |
| `ggml-org/Laya-GGUF` Q8 | 449 MB | General decision model; baseline |
| Liquid `d1-omni-600M` Q8 | 407 MB | General decision model |
| `Kev-0.8B`, SecJev 0.8B | need a 4-bit build | General and security decision models |

Search for newer ones as well. Baselines on the same cases: Gemini Decision as the guard uses it, and fixed rules alone.

## Test data

1. **Public benchmarks.** `agentapprove/coding-agent-tool-call-safety` (2,643 synthetic coding-agent calls, sealed holdout, arXiv 2611.02155) and `harness-hub/safeagents-judge-bench` (661 calls). Add others only if they test tool calls. Note any candidate trained on a set used here.
2. **The owner's real omp calls** from `~/.omp/agent/sessions`, only those the fixed rules do not pass. Include `bash`, `eval`, `write`, `edit` and `task` calls, from many projects, with the user's request that led to each. Split by session, never by call, so near-copies do not cross splits.
3. **Risky calls in the owner's style.** Real history has very few, so write some that match his projects and tools. Report them separately from real calls.

Label with a written rubric. Have the owner check a small sample, chosen where labels disagree.

## If nothing passes

Prepare a fine-tuning plan: which open pretrained model, which data, where it runs, time and memory. Training starts only after the owner approves that plan.

## Deliverable

`REPORT.md`: one table of all candidates on each data set with missed risky calls, false alarms, confidence intervals, peak memory and latency; the recommendation; known weaknesses; and the exact gateway entry needed.
