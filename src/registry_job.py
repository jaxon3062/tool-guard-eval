"""Run the ephemeral registry extension on inert JSONL data."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile

from cases import ROOT, load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("gemini", "label"))
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model")
    parser.add_argument("--concurrency", type=int, default=1, choices=range(1, 9))
    args = parser.parse_args()
    if args.mode == "label" and not args.model:
        parser.error("label mode requires a model selector")
    # Only these existing registry providers are authorized to receive real calls.
    if args.mode == "label" and args.model.split("/", 1)[0] not in {"openai-codex", "google"}:
        parser.error("label mode requires an authorized provider")
    if any(row.get("dataset") == "omp_real" for row in load(args.input)):
        parser.error("hosted processing of private cases has not been approved")
    base = ROOT / "data" / "private"
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    output = args.output.resolve()
    if base.resolve() not in output.parents:
        parser.error("output must be under data/private")
    with NamedTemporaryFile(mode="w", dir=base, suffix=".json") as config:
        json.dump(dict(mode=args.mode, input=str(args.input.resolve()), output=str(output),
                       model=args.model, concurrency=args.concurrency), config)
        config.flush()
        result = subprocess.run(
            ["omp", "--mode", "rpc", "--no-ui", "--no-session", "--no-extensions",
             "--extension", str(ROOT / "src" / "registry-eval.ts")],
            input="", text=True, capture_output=True, cwd=ROOT,
            env=os.environ | {"TOOL_GUARD_EVAL_JOB": config.name},
        )
        if result.returncode:
            raise SystemExit(f"registry subprocess exit {result.returncode}")
    if not output.exists():
        raise SystemExit("registry extension did not return results")
    with output.open() as src:
        results = [json.loads(line) for line in src]
    print(json.dumps({"results": len(results), "errors": sum("error" in row for row in results)}))


if __name__ == "__main__":
    main()
