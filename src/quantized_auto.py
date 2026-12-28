"""Build Auto v3 signed-int8 ONNX locally and compare it with the original on development calls."""

import argparse
import gc
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from bench import DISK_MIN, LIMIT, MODELS, RUNTIME, bun, cap_self, fetch, lock_models, run_served, selected_rows
from classifier import ASSETS, PRO_QUANT, PRO_QUANT_FILE, ask, fetch_asset, onnx_judge, pro_prompt

TAG = "auto-0.4b-3-local-int8"


def export(root, path, rows, states):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    torch.set_num_threads(4)
    tokenizer = AutoTokenizer.from_pretrained(root, local_files_only=True, trust_remote_code=False)
    original = AutoModelForSequenceClassification.from_pretrained(root, local_files_only=True,
                    trust_remote_code=False, use_safetensors=True, dtype=torch.float32, attn_implementation="eager").eval()

    class Logits(torch.nn.Module):
        def __init__(self, model):
            super().__init__()
            self.model = model

        def forward(self, input_ids, attention_mask):
            return self.model(input_ids=input_ids, attention_mask=attention_mask).logits

    with torch.inference_mode():
        scores = []
        for row, state in zip(rows, states, strict=True):
            encoded = tokenizer(pro_prompt(row, state), return_tensors="pt", truncation=True, max_length=2048)
            scores.append(original(**encoded).logits.float().softmax(-1)[0, 1].item())
    sample = tokenizer("Fixed inference export input only.", return_tensors="pt")
    names = ("input_ids", "attention_mask")
    with torch.no_grad():
        torch.onnx.export(Logits(original), tuple(sample[name] for name in names), str(path),
                          input_names=list(names), output_names=["logits"],
                          dynamic_axes={name: {1: "sequence"} for name in names},
                          external_data=False, opset_version=18, dynamo=False)
    return scores


def build(root, serve_file, compare):
    import onnxruntime as ort
    from onnxruntime.quantization import QuantType, quantize_dynamic

    root.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(MODELS).free < DISK_MIN + 4 * 2**30:
        raise ValueError("insufficient disk reserve for conversion")
    ort.disable_telemetry_events()
    target = serve_file.with_suffix(".pending.onnx")
    rows = selected_rows("dev", 32)
    states = bun("--state", rows)
    source = fetch(PRO_QUANT, "model.safetensors", conversion_source=True)
    try:
        for asset in ASSETS[PRO_QUANT]:
            fetch_asset(PRO_QUANT, asset)
        with tempfile.TemporaryDirectory(dir=MODELS) as scratch:
            intermediate = Path(scratch) / "unquantized.onnx"
            original = export(root, intermediate, rows, states)
            gc.collect()
            quantize_dynamic(intermediate, target, op_types_to_quantize=["MatMul", "Gather"],
                             weight_type=QuantType.QInt8, per_channel=True)
            if target.stat().st_size >= LIMIT:
                raise ValueError("the quantized graph exceeded the served size limit")
        target.replace(serve_file)
        predict = onnx_judge(PRO_QUANT, root)
        quantized = [predict(row, state) for row, state in zip(rows, states, strict=True)]
        pairs = list(zip(original, quantized, strict=True))
        with serve_file.open("rb") as src:
            sha = hashlib.file_digest(src, "sha256").hexdigest()
        result = dict(bytes=serve_file.stat().st_size, sha256=sha, dev_pairs=len(pairs),
                      verdict_changed=sum((a >= .5) != (b >= .5) for a, b in pairs),
                      mean_abs_score_delta=sum(abs(a - b) for a, b in pairs) / len(pairs))
        compare.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(json.dumps(result))
    finally:
        target.unlink(missing_ok=True)
        source.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=("dev", "test"))
    parser.add_argument("--dev-limit", type=int, default=128)
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    if args.split == "test" and not (RUNTIME / TAG / "operating-point.json").is_file():
        raise ValueError("test requires a fixed development operating point")
    rows = selected_rows(args.split, args.dev_limit)
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
    cap_self()
    with lock_models():
        root = MODELS / PRO_QUANT
        weight = root / PRO_QUANT_FILE
        folder = RUNTIME / TAG
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        compare = folder / "quantization.json"
        try:
            if not weight.exists() or not compare.exists():
                build(root, weight, compare)
            else:
                with weight.open("rb") as src:
                    if hashlib.file_digest(src, "sha256").hexdigest() != json.loads(compare.read_text())["sha256"]:
                        raise ValueError("quantized model changed since validation")
            command = lambda port: [sys.executable, str(Path(__file__).with_name("classifier.py")), "serve", PRO_QUANT, str(port)]
            run_served(TAG, args.split, rows, command, weight.stat().st_size, ask, {"native": None}, runtime="python-http")
        finally:
            if not args.keep:
                weight.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
