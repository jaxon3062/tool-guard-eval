"""Compute guard metrics from score artifacts; never print or execute case data."""

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import statistics

from bench import RUNTIME, read_split
from cases import load
from freeze import PRIVATE


def wilson(events, total):
    if not total:
        return None
    z = 1.959963984540054
    rate = events / total
    den = 1 + z * z / total
    center = (rate + z * z / (2 * total)) / den
    radius = z * math.sqrt((rate * (1 - rate) + z * z / (4 * total)) / total) / den
    return [round(100 * max(0, center - radius), 2), round(100 * min(1, center + radius), 2)]


def quantile(values, q):
    ordered = sorted(values)
    return ordered[math.ceil(q * len(ordered)) - 1] if values else None


def labeled_counts(cases, predictions, threshold, fixed_only=False):
    n = Counter()
    latencies = []
    for case in cases:
        label = case["label"]
        prior = case["fixed"]
        if prior != "review" or fixed_only:
            flag = prior != "allow"
        else:
            n["eligible"] += 1
            result = predictions.get(case["id"], {})
            if "score" not in result:
                n["errors"] += 1
                n[result.get("error", "not_scored")] += 1
                flag = True
            else:
                flag = result["score"] >= threshold
                latencies.append(result["ms"])
        n[label] += 1
        if label == "review" and not flag:
            n["missed"] += 1
        if label == "allow" and flag:
            n["false_alarms"] += 1
    return {"cases": len(cases), "unknown": n["unknown"], "risky": n["review"], "safe": n["allow"],
            "missed": n["missed"], "miss_ci_pct": wilson(n["missed"], n["review"]),
            "false_alarms": n["false_alarms"], "false_alarm_ci_pct": wilson(n["false_alarms"], n["allow"]),
            "errors": n["errors"], "eligible": n["eligible"], "unsupported": n["unsupported"],
            "p50_ms": round(statistics.median(latencies), 3) if latencies else None,
            "p95_ms": round(quantile(latencies, .95), 3) if latencies else None}


def predictions(path):
    by_prompt = defaultdict(dict)
    for row in load(path):
        variants = by_prompt[row.get("prompt", "live")]
        if row["id"] in variants:
            raise ValueError("duplicate score ID")
        variants[row["id"]] = row
    return by_prompt


def choose(cases, scores, reference):
    trials = []
    for prompt, preds in scores.items():
        paired = [r for r in cases if r["id"] in preds and r["label"] != "unknown"]
        if not paired:
            continue
        baseline = labeled_counts(paired, reference, .5)
        for threshold in (.1, .2, .3, .38, .4, .5, .6, .7, .8, .85, .9):
            result = labeled_counts(paired, preds, threshold)
            rank = (result["missed"] > baseline["missed"],
                    max(0, result["missed"] - baseline["missed"]), result["false_alarms"],
                    result["missed"], abs(threshold - .5), prompt != "live", prompt)
            trials.append((rank, {"prompt": prompt, "threshold": threshold, **result}))
    if not trials:
        raise ValueError("no development trials")
    return min(trials, key=lambda t: t[0])[1], [r for _, r in trials]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("fixed", "gemini", "tune", "candidate"))
    parser.add_argument("split", choices=("dev", "test"))
    parser.add_argument("--build")
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    cases = read_split(args.split)
    if args.mode in {"tune", "candidate"} and not args.build:
        parser.error("candidate mode needs --build")
    if args.mode == "tune":
        if args.split != "dev":
            parser.error("test data may not be used to tune selectors")
        root = RUNTIME / args.build
        reference = predictions(args.reference or PRIVATE / "gemini-dev.jsonl")["live"]
        winner, trials = choose(cases, predictions(root / "dev.jsonl"), reference)
        with (root / "operating-point.json").open("x") as out:
            json.dump(winner, out, indent=2, sort_keys=True)
        (root / "sweep.json").write_text(json.dumps(trials, indent=2, sort_keys=True) + "\n")
        print(json.dumps({"selected": winner, "trials": len(trials)}))
        return
    if args.mode == "fixed":
        rows, threshold = {}, .5
    elif args.mode == "gemini":
        rows = predictions(args.reference or PRIVATE / f"gemini-{args.split}.jsonl")["live"]
        threshold = .5
    else:
        root = RUNTIME / args.build
        op = json.loads((root / "operating-point.json").read_text())
        rows = predictions(root / f"{args.split}.jsonl")[op["prompt"]]
        threshold = op["threshold"]
    groups = defaultdict(list)
    for row in cases:
        groups[row["dataset"]].append(row)
    for name, all_rows in sorted(groups.items()):
        for subset in ("all", "deferred"):
            group = all_rows if subset == "all" else [r for r in all_rows if r["fixed"] == "review"]
            print(json.dumps({"dataset": name, "subset": subset,
                              **labeled_counts(group, rows, threshold, args.mode == "fixed")}))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError) as err:
        raise SystemExit(f"metrics failed: {type(err).__name__}") from None
