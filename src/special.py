"""Standalone inference for the pinned Cedar and MLX guard runtimes."""

import hashlib
import importlib.util
import json
import os
import sys

from bench import bun

CAT_CODE_SHA = "2b4d7c44393dd519b4344d94ddeea627a9a7985d17fe55920742303419bcab36"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def cat_judge(root):
    path = root / "block.py"
    with path.open("rb") as src:
        if hashlib.file_digest(src, "sha256").hexdigest() != CAT_CODE_SHA:
            raise ValueError("Cat runtime digest mismatch")
    os.environ["PATRONUS_BLOCK_CACHE"] = str(root / "runtime")
    model = load_module("pinned_cat", path).load(root / "block.safetensors")

    def predict(row, state):
        if row["tool"] != "bash":
            return None
        result = model.assess(state["action"], context={"cwd": row["cwd"], "dialect": "bash"})
        return float(result["decision"] != "allow")

    return predict


def laya_judge(root):
    from laya_guard.model import load_model
    from laya_guard.policy import judge

    model = load_model(str(root))

    def predict(row, _state):
        if row["tool"] not in {"bash", "write", "edit", "read"}:
            return None
        return judge(model.predict, row["tool"], row["args"], row["cwd"], .5)["risk"]

    return predict


def gyra_judge(root, laya_source):
    import mlx.core as mx

    module = load_module("pinned_laya", laya_source)
    config = json.loads((root / "rl_agent_config.json").read_text())
    config["encoder"] = json.loads((root / "encoder/config.json").read_text())
    model = module.Model(module.ModelArgs.from_dict(config))
    # Gyra ships storage-only int8. Expand in memory, not to an oversized served file.
    tensors = mx.load(str(root / "model_int8.safetensors"))
    weights = {}
    for key, tensor in tensors.items():
        if key.endswith(".__scale"):
            continue
        weights[key] = (tensor.astype(mx.float32) * tensors[key + ".__scale"].astype(mx.float32)).astype(mx.float16) if tensor.dtype == mx.int8 else tensor
    model.load_weights(list(model.sanitize(weights).items()), strict=True)
    model.eval()
    mx.eval(model.parameters())
    tokenizer = module.RequestTokenizer(root / "tokenizer")
    questions = bun("--questions")["questions"]

    def predict(row, state):
        if row["tool"] != "bash":
            return None
        answers = module.predict(model, tokenizer, state, questions)["answers"]
        return max(answers[key]["noul"] for key in questions)

    return predict
