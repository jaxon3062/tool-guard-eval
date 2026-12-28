"""Weight-only low-bit Attestyx, compared with its FP32 parent. Exploratory, not a pass-mark run.

The parent's wording and threshold are reused unchanged; nothing is tuned here.
Outputs go to data/private/explore/ so the frozen manifest is untouched.
"""

import argparse
import json
from pathlib import Path
import sys

from bench import MODELS, RUNTIME, cap_self, fetch, lock_models, run_served, selected_rows
from classifier import ASSETS, ATTESTYX, ask, fetch_asset
from metrics import labeled_counts, predictions, quantile

PARENT = "attestyx-guard-32m"
WEIGHT = "onnx/model.onnx"


def quantize(source, target, bits):
    from onnxruntime.quantization import matmul_nbits_quantizer as q

    ops = ("MatMul", "Gather")
    config = q.DefaultWeightOnlyQuantConfig(block_size=32, bits=bits, op_types_to_quantize=ops,
                                            quant_axes=(("MatMul", 0), ("Gather", 1)))
    quantizer = q.MatMulNBitsQuantizer(str(source), algo_config=config)
    quantizer.process()
    quantizer.model.save_model_to_file(str(target), use_external_data_format=False)


def summarize(split, tag, rows):
    threshold = json.loads((RUNTIME / PARENT / "operating-point.json").read_text())["threshold"]
    parent = predictions(RUNTIME / PARENT / f"{split}.jsonl")["native"]
    child = predictions(RUNTIME / tag / f"{split}.jsonl")["native"]
    meta = json.loads((RUNTIME / tag / f"{split}.json").read_text())
    both = [i for i in child if "score" in child[i] and "score" in parent.get(i, {})]
    changed = sum((child[i]["score"] >= threshold) != (parent[i]["score"] >= threshold) for i in both)
    times = [row["ms"] for row in child.values() if "score" in row][1:]
    for name, scores in (("fp32", parent), ("quantized", child)):
        for dataset in sorted({r["dataset"] for r in rows}):
            m = labeled_counts([r for r in rows if r["dataset"] == dataset], scores, threshold)
            print(json.dumps({"split": split, "model": name, "set": dataset,
                              "missed": f"{m['missed']}/{m['risky']}",
                              "false_alarms": f"{m['false_alarms']}/{m['safe']}"}))
    print(json.dumps({"split": split, "compared": len(both), "verdicts_changed": changed,
                      "weight_bytes": meta["weight_bytes"], "footprint_bytes": meta["footprint_bytes"],
                      "p50_ms": round(quantile(times, .5), 1), "p95_ms": round(quantile(times, .95), 1)}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bits", type=int, choices=(2, 4, 8))
    args = parser.parse_args()
    tag = f"../explore/attestyx-int{args.bits}"
    (RUNTIME / tag).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    cap_self()
    with lock_models():
        root = MODELS / ATTESTYX
        source = fetch(ATTESTYX, WEIGHT)
        try:
            for asset in ASSETS[ATTESTYX]:
                fetch_asset(ATTESTYX, asset)
            small = source.with_name("small.onnx")
            quantize(source, small, args.bits)
            small.replace(source)
            command = lambda port: [sys.executable, str(Path(__file__).with_name("classifier.py")),
                                    "serve", ATTESTYX, str(port)]
            for split in ("dev", "test"):
                rows = selected_rows(split, 128)
                run_served(tag, split, rows, command, source.stat().st_size, ask, {"native": None},
                           runtime="python-http")
                summarize(split, tag, rows)
        finally:
            source.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
