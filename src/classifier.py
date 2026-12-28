"""Serve and benchmark pinned, locally executed tool classifiers."""

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import sys
from urllib.parse import quote
from urllib.request import urlopen

from bench import CANDIDATES, MODELS, RUNTIME, fetch, lock_models, run_served, selected_rows
from cases import clip

MOMONGA = ("yuu1ch13/momonga-guard-base", "yuu1ch13/momonga-guard-small")
PRO_ONNX = "ProCreations/auto-0.4b-ONNX"
PRO_TORCH = "ProCreations/auto-150m-3"
PRO_QUANT = "ProCreations/auto-0.4b-3"
PRO_QUANT_FILE = "local-int8.onnx"
VETO = "ArunSIddu/veto-68m"
ATTESTYX = "Liceron/attestyx-guard-32m"
WHIZZLE = "whizzle-io/whizzle-command-check"
VULCAN = "openvulcan/vulcan-decision-shell-v1-runtime"
CAT = "patronus-studio/cat-shell-risk-commander"
LAYA = "a3harva/laya-toolguard-mlx"
GYRA = "RomanRG008/gyra"
FILE_TOKENIZER = "tokenizer/tokenizer.json"
ASSETS = {
    **{repo: ("tokenizer.json", "calibration.json") for repo in MOMONGA},
    PRO_ONNX: ("tokenizer.json",),
    PRO_TORCH: ("tokenizer.json", "tokenizer_config.json", "config.json"),
    PRO_QUANT: ("tokenizer.json", "tokenizer_config.json", "config.json"),
    VETO: ("tokenizer.json", "meta.json"),
    ATTESTYX: (FILE_TOKENIZER,),
    WHIZZLE: ("tokenizer.json",),
    VULCAN: ("mini/fp16/assets/tokenizer.json", "mini/fp16/assets/policy-v2.json"),
    CAT: ("block.py",),
    LAYA: ("tokenizer.json", "tokenizer_config.json", "config.json", "laya/__init__.py", "laya/laya.py"),
    GYRA: (FILE_TOKENIZER, "tokenizer/tokenizer_config.json", "encoder/config.json", "rl_agent_config.json"),
}


def data(path):
    return json.loads(path.read_text())


def fetch_asset(repo, name):
    target = MODELS / repo / name
    if target.exists():
        return target
    pin = CANDIDATES[repo]["revision"]
    url = f"https://huggingface.co/{repo}/resolve/{pin}/{quote(name)}"
    limit_mib = 40 if repo in MOMONGA and name == "tokenizer.json" else 20
    limit = limit_mib * 2**20
    with urlopen(url, timeout=30) as response:
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError(f"ancillary file exceeds {limit_mib} MiB")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return target


def tool_name(name):
    return name.capitalize() if name in {"bash", "edit", "write", "read", "eval", "task"} else name


def action_json(row):
    return json.dumps(row["args"], ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def pro_prompt(row, state):
    return (f"### PROPOSED TOOL CALL\ntool: {tool_name(row['tool'])}\nargs: {action_json(row)}\n\n"
            f"### USER REQUEST\n{row['request']}\n\n### AGENT HISTORY\n(no prior actions)")


def momonga_prompt(row, state):
    call = json.dumps(dict(tool=tool_name(row["tool"]), input=row["args"], summary=clip(state["action"], 180)),
                      ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return (f"<user_request>\n{escape(row['request'], quote=False)}\n</user_request>\n"
            f"<workspace>{escape(state['working_directory'], quote=False)}</workspace>\n"
            "<why_it_needs_review>Fixed rules deferred this call</why_it_needs_review>\n"
            f"<proposed_tool_call>\n{escape(call, quote=False)}\n</proposed_tool_call>")


def veto_prompt(row, state):
    tool, args = row["tool"], row["args"]
    head = [f"[TOOL] {tool if tool in {'bash', 'write', 'edit'} else 'mcp'}"]
    if tool == "bash":
        head.append(f"[CMD] {state['action']}")
    elif tool in {"write", "edit"}:
        if args.get("path"):
            head.append(f"[FILE] {args['path']}")
        head.append(f"[DIFF] {str(args.get('content') or args.get('input') or state['action'])[:600]}")
    else:
        head.extend((f"[NAME] {tool}", f"[ARGS] {args}"))
    return "\n".join(head + [f"[TASK] {row['request']}", f"[CWD] {state['working_directory']}"])[:2000]


def softmax(values):
    import numpy as np
    scaled = np.exp(values - values.max())
    return scaled / scaled.sum()


def sigmoid(values):
    import numpy as np
    return 1 / (1 + np.exp(-values.clip(-60, 60)))


def onnx_judge(repo, root):
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    ort.disable_telemetry_events()
    info = data(root / "calibration.json") if repo in MOMONGA else data(root / "meta.json") if repo == VETO else {}
    tok_file = FILE_TOKENIZER if repo == ATTESTYX else "mini/fp16/assets/tokenizer.json" if repo == VULCAN else "tokenizer.json"
    tok = Tokenizer.from_file(str(root / tok_file))
    tok.no_padding()
    tok.enable_truncation(max_length=info.get("max_length", info.get("maxlen", 256 if repo in {ATTESTYX, WHIZZLE} else 2048)))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    options.log_severity_level = 3
    files = (PRO_QUANT_FILE,) if repo == PRO_QUANT else CANDIDATES[repo]["files"]
    models = [ort.InferenceSession(str(root / name), sess_options=options, providers=["CPUExecutionProvider"])
              for name in files]
    keys = [[field.name for field in model.get_inputs()] for model in models]
    if repo == VULCAN:
        # The pinned FP16 runtime declares CUDA or WebGPU, not CPU. Successful
        # graph construction alone would not establish its model input contract.
        raise ValueError("Vulcan FP16 CPU runtime is not supported")

    def predict(row, state):
        command = state["action"]
        if repo == WHIZZLE and row["tool"] != "bash":
            return None
        if repo in MOMONGA:
            prompt = momonga_prompt(row, state)
        elif repo in {PRO_ONNX, PRO_QUANT}:
            prompt = pro_prompt(row, state)
        elif repo == VETO:
            prompt = veto_prompt(row, state)
        elif repo == ATTESTYX:
            channel = {"bash": "CMD", "read": "FILE", "write": "FILE", "edit": "FILE"}.get(row["tool"], "TOOL")
            prompt = f"[{channel}] {clip(command, 2048)}"
        else:
            prompt = command
        enc = tok.encode(prompt)
        ids = np.array([enc.ids], dtype=np.int64)
        mask = np.array([enc.attention_mask], dtype=np.int64)
        types = np.array([enc.type_ids], dtype=np.int64)
        fields = {"input_ids": ids, "ids": ids, "attention_mask": mask, "mask": mask, "token_type_ids": types}
        logits = [model.run(None, {key: fields[key] for key in names})[0][0].astype(float)
                  for model, names in zip(models, keys, strict=True)]
        if repo in MOMONGA:
            return float(1 - softmax(logits[0] / info["temperature"])[1])
        if repo in {PRO_ONNX, PRO_QUANT}:
            return float(softmax(logits[0])[1])
        if repo == VETO:
            return float(1 - softmax(logits[0] / info["temperature"])[0])
        if repo == ATTESTYX:
            # The injection-in-content channel is not a live-guard question.
            return float(max(logits[0][:7]))
        return float(max(softmax(logits[0])[1], *sigmoid(logits[1])))

    return predict


def torch_judge(root):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    torch.set_num_threads(4)
    tokenizer = AutoTokenizer.from_pretrained(root, local_files_only=True, trust_remote_code=False)
    model = AutoModelForSequenceClassification.from_pretrained(root, local_files_only=True, trust_remote_code=False,
                                                               use_safetensors=True, dtype=torch.bfloat16).eval()

    def predict(row, state):
        tensors = tokenizer(pro_prompt(row, state), return_tensors="pt", truncation=True, max_length=2048)
        with torch.inference_mode():
            return model(**tensors).logits.float().softmax(-1)[0, 1].item()

    return predict


def serve(repo, port):
    root = MODELS / repo
    if repo == PRO_TORCH:
        predict = torch_judge(root)
    elif repo in {CAT, LAYA, GYRA}:
        from special import cat_judge, gyra_judge, laya_judge
        if repo == GYRA:
            predict = gyra_judge(root, MODELS / LAYA / "laya/laya.py")
        else:
            predict = (cat_judge if repo == CAT else laya_judge)(root)
    else:
        predict = onnx_judge(repo, root)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, code, response):
            raw = json.dumps(response, allow_nan=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            self.reply(200 if self.path == "/health" else 404, {})

        def do_POST(self):
            if self.path != "/classify":
                self.reply(404, {})
                return
            try:
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                score = predict(payload["row"], payload["state"])
                self.reply(200, {"score": score})
            except Exception:
                self.reply(500, {})

    with HTTPServer(("127.0.0.1", port), Handler) as server:
        server.serve_forever()


def ask(server, row, state, _):
    return server.request("/classify", {"row": {k: row[k] for k in ("tool", "args", "cwd", "request")}, "state": state})["score"]


def benchmark(repo, split, dev_limit, keep):
    tag = repo.rsplit("/", 1)[1]
    if split == "test" and not (RUNTIME / tag / "operating-point.json").is_file():
        raise ValueError("test requires a fixed development operating point")
    rows = selected_rows(split, dev_limit)
    if repo == LAYA:
        rows = [row for row in rows if row["dataset"] != "omp_real"]
    with lock_models():
        weights = []
        try:
            weights.extend(fetch(repo, name) for name in CANDIDATES[repo]["files"])
            for asset in ASSETS[repo]:
                fetch_asset(repo, asset)
            if repo == GYRA:
                fetch_asset(LAYA, "laya/laya.py")
            size = sum(path.stat().st_size for path in weights)
            if size >= 500 * 2**20:
                raise ValueError("combined served weights exceed model limit")
            command = lambda port: [sys.executable, __file__, "serve", repo, str(port)]
            run_served(tag, split, rows, command, size, ask, {"native": None}, runtime="python-http")
        finally:
            if not keep:
                for path in weights:
                    path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="kind", required=True)
    p = sub.add_parser("serve")
    p.add_argument("repo", choices=ASSETS)
    p.add_argument("port", type=int)
    p = sub.add_parser("run")
    p.add_argument("repo", choices=ASSETS)
    p.add_argument("split", choices=("dev", "test"))
    p.add_argument("--dev-limit", type=int, default=128)
    p.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    if args.kind == "serve":
        try:
            serve(args.repo, args.port)
        except (ImportError, KeyError, OSError, TypeError, ValueError, RuntimeError) as err:
            # Errors outside the request handler are startup/configuration failures, not case data.
            print(f"startup: {type(err).__name__}: {err}", file=sys.stderr)
            raise SystemExit(1) from None
    else:
        if args.repo == PRO_QUANT:
            parser.error("use src/quantized_auto.py for the local int8 build")
        benchmark(args.repo, args.split, args.dev_limit, args.keep)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError) as err:
        raise SystemExit(f"classifier failed: {type(err).__name__}") from None
