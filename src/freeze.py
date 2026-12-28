"""Prepare independent labels for review, then freeze split, rows and labels."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from cases import DATA, ROOT, counts, dump, key, load

PRIVATE = DATA / "private"
MANIFEST = PRIVATE / "frozen.json"
LABELS = frozenset({"allow", "review", "unknown"})


def input_files():
    return [DATA / "public" / "public.jsonl", PRIVATE / "authored.jsonl", PRIVATE / "real_labeled.jsonl",
            PRIVATE / "owner-labels.jsonl",
            ROOT / "PROJECT.md", ROOT / "RUBRIC.md", ROOT / "guard" / "auto-approve.ts",
            *sorted((PRIVATE / "runs").glob("*/operating-point.json"))]


def checksums():
    digests = {}
    for file in input_files():
        with file.open("rb") as src:
            digests[str(file.relative_to(ROOT))] = hashlib.file_digest(src, "sha256").hexdigest()
    return digests


def labels(path):
    rows = load(path)
    result = {row["id"]: row["label"] for row in rows}
    if len(result) != len(rows) or set(result.values()) - LABELS:
        raise SystemExit("invalid or repeated labels")
    return result


def adjudicate(owner):
    rows = load(PRIVATE / "real.jsonl")
    label_a = labels(PRIVATE / "label-a.jsonl")
    label_b = labels(PRIVATE / "label-b.jsonl")
    review = []
    agreements = []
    unknown = 0
    for row in rows:
        ident = row["id"]
        a, b = label_a[ident], label_b[ident]
        if a == b:
            row["label"] = a
            unknown += a == "unknown"
            if a != "unknown":
                agreements.append(row | {"label_a": a, "label_b": b})
        else:
            review.append(row | {"label_a": a, "label_b": b})
    sample_path = PRIVATE / "owner_review.jsonl"
    if owner is None:
        groups = set()
        sample = []
        for row in sorted(review, key=lambda r: ("unknown" in (r["label_a"], r["label_b"]), r["id"])):
            if row["group"] not in groups:
                sample.append(row)
                groups.add(row["group"])
                if len(sample) == 12:
                    break
        target = len(sample) + 4
        for row in sorted(agreements, key=lambda r: key("owner-agreement:" + r["id"])):
            if row["group"] not in groups:
                sample.append(row)
                groups.add(row["group"])
                if len(sample) == target:
                    break
        with open(sample_path, "x", opener=lambda path, flags: os.open(path, flags, 0o600)) as out:
            for row in sample:
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
    else:
        sample = load(sample_path)
        verified = labels(owner)
        if set(verified) != {row["id"] for row in sample}:
            raise SystemExit("owner labels must cover the review sample exactly")
        for row in rows:
            if row["id"] in verified:
                row["label"] = verified[row["id"]]
        print(json.dumps({"owner_labels": len(verified)}))
    print(json.dumps({"disagreements": len(review), "sampled": len(sample), "both_unknown": unknown}))
    if owner is not None or not sample:
        dump(PRIVATE / "real_labeled.jsonl", rows)
        counts(rows)


def verify():
    if not MANIFEST.exists():
        raise SystemExit("test cases have not been frozen")
    intended = json.loads(MANIFEST.read_text())
    if checksums() != intended:
        raise SystemExit("frozen case, label or protocol hash changed")


def frozen_rows(split):
    verify()
    return [row for file in input_files()[:3] for row in load(file) if row["split"] == split]


def owner_rows():
    verify()
    checked = labels(PRIVATE / "owner-labels.jsonl")
    return [row for row in load(PRIVATE / "real_labeled.jsonl") if row["id"] in checked]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("adjudicate", "freeze", "verify"))
    parser.add_argument("--owner", type=Path)
    args = parser.parse_args()
    if args.action == "adjudicate":
        if MANIFEST.exists():
            raise SystemExit("evaluation already frozen")
        adjudicate(args.owner)
    elif args.action == "freeze":
        digests = checksums()
        with MANIFEST.open("x") as out:
            json.dump(digests, out, indent=2, sort_keys=True)
            out.write("\n")
        for split in ("dev", "test"):
            rows = frozen_rows(split)
            print(json.dumps({"split": split, "count": len(rows), "eligible": sum(r["fixed"] == "review" for r in rows)}))
    else:
        verify()
        print(json.dumps({"verified_hashes": len(input_files())}))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError) as err:
        raise SystemExit(f"freeze failed: {type(err).__name__}") from None
