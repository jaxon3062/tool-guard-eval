# Tool-call guard evaluation

**Status: development only. Keep Gemini Decision in the live guard.** No build has qualified on frozen test data. Real-call labeling and owner review are pending. The authorized labeling job receives only redacted rows after a local pattern scan; no candidate has seen test rows. There is no gateway entry to install on this evidence.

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

## If the finished test finds no qualifying build

Train a binary classifier from the MIT-licensed [Ettin encoder 32m](https://huggingface.co/jhu-clsp/ettin-encoder-32m). Use the eligible AgentApprove development calls, authored development pairs, and owner-reviewed real development groups if approved. Add new authored pairs for reversible versus irreversible writes and edits, delegated actions, and shared-state changes; hold the published test sets and entire real sessions out. Fine-tune only the classifier head first, then the last encoder blocks only if the development errors justify it. Compare against a frozen encoder, export signed INT8 ONNX with a local `/health` service, and rerun the same tests and runtime budgets. Estimate one to two hours on this Mac with a 6 GB working-memory ceiling, one process, and 512-token inputs; these are planning bounds, not measured results. No training has started or been approved.
