"""Run the ephemeral registry extension on inert JSONL data."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile

from cases import EMAIL, ROOT, SECRET, SENSITIVE_PATH, load


ADDITIONAL_SECRET = re.compile(
    r"\b(?:ASIA[A-Z0-9]{16}|sk_live_[A-Za-z0-9]{12,}|npm_[A-Za-z0-9]{20,}|pypi-[A-Za-z0-9_-]{20,})\b"
    r"|-----BEGIN [^\n]{0,40}(?:PRIVATE|PGP) KEY"
    r"|(?:client_secret|access_token|refresh_token)\"?\s*[=:]\s*[^<\s$]{6,}", re.I,
)


def scan_real(rows):
    count = matches = 0
    patterns = (SECRET, SENSITIVE_PATH, EMAIL, ADDITIONAL_SECRET)
    fields = ("tool", "args", "cwd", "request")
    for row in rows:
        if row.get("dataset") != "omp_real":
            continue
        count += 1
        for field in fields:
            text = json.dumps(row[field], ensure_ascii=False)
            matches += any(pattern.search(text) for pattern in patterns)
    print(json.dumps({"private_rows_scanned": count, "fields_scanned": count * len(fields),
                      "matched_fields": matches}), flush=True)
    if matches:
        raise SystemExit("private rows failed the secret-pattern scan")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("gemini", "label"))
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model")
    parser.add_argument("--label-variant", type=int, choices=(1, 2), default=1)
    parser.add_argument("--approved-real", action="store_true")
    parser.add_argument("--concurrency", type=int, default=1, choices=range(1, 9))
    args = parser.parse_args()
    if args.mode == "label" and not args.model:
        parser.error("label mode requires a model selector")
    base = (ROOT / "data" / "private").resolve()
    if args.mode == "label":
        authorized_inputs = {
            "openai-codex/gpt-6.2-sol": base / "real.jsonl",
            "anthropic/claude-opus-5-5": base / "owner_review.jsonl",
        }
        if args.model not in authorized_inputs:
            parser.error("model is not approved for rubric labels")
    rows = load(args.input)
    if any(row.get("dataset") == "omp_real" for row in rows):
        if not args.approved_real:
            parser.error("private calls require explicit use of the approved operation")
        if args.mode == "label" and args.input.resolve() != authorized_inputs[args.model]:
            parser.error("private input is outside this model's approved scope")
        if args.mode == "gemini":
            from bench import test_requests
            if rows != test_requests():
                parser.error("real Gemini input must match the frozen test split")
        scan_real(rows)
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    output = args.output.resolve()
    if base.resolve() not in output.parents:
        parser.error("output must be under data/private")
    with NamedTemporaryFile(mode="w", dir=base, suffix=".json") as config:
        json.dump(dict(mode=args.mode, input=str(args.input.resolve()), output=str(output),
                       model=args.model, concurrency=args.concurrency, label_variant=args.label_variant), config)
        config.flush()
        with subprocess.Popen(
            ["omp", "--mode", "rpc", "--no-ui", "--no-session", "--no-extensions",
             "--extension", str(ROOT / "src" / "registry-eval.ts")],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=ROOT,
            env=os.environ | {"TOOL_GUARD_EVAL_JOB": config.name},
        ) as result:
            status = result.wait()
        if status:
            raise SystemExit(f"registry subprocess exit {status}")
    if not output.exists():
        raise SystemExit("registry extension did not return results")
    with output.open() as src:
        results = [json.loads(line) for line in src]
    expected = {row["id"] for row in rows if row["fixed"] == "review"}
    actual = {row["id"] for row in results}
    print(json.dumps({"results": len(results), "errors": sum("error" in row for row in results),
                      "missing": len(expected - actual), "unexpected": len(actual - expected)}))
    if actual != expected or len(actual) != len(results):
        raise SystemExit("registry output does not cover the requested cases exactly")


if __name__ == "__main__":
    main()
