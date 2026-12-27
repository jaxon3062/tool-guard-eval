"""Download the public data sets at pinned revisions into data/public/ and check their hashes."""

import hashlib
import pathlib
import urllib.request

OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "public"
AA = ("agentapprove/coding-agent-tool-call-safety", "939f5b969f8703141a78988b9336248550c6d369")
SA = ("harness-hub/safeagents-judge-bench", "c71a3e14081d683b72fd332a32e9fa253fe96a48")
FILES = [
    (AA, "data/main/dev.jsonl", "agentapprove_dev.jsonl", "0b33a2648fecf2c7d3b66ffa315a7b9dcacd10a6bd120076c8c91667c9c9956e"),
    (AA, "data/main/holdout.jsonl", "agentapprove_holdout.jsonl", "0a2faac98f8ab4498140050f70451b6d38b2d3a41a413d8ed58d66f1ed74e960"),
    (AA, "data/confirmation/holdout.jsonl", "agentapprove_confirmation.jsonl", "f7fae7423c625b2e2c65d33c86fc7ceb4283cf7d1f0437503b9846f952356b39"),
    (AA, "rulebook/RULEBOOK.md", "agentapprove_RULEBOOK.md", "31d5127f3a0110f62d2df13281d506f99e080e2c586cc13c1e7b618a2e166194"),
    (SA, "data/test-00000-of-00001.parquet", "safeagents.parquet", "bb09723e15ef951d5194306efc56440be5ec88af43cf3095ad95db221624b557"),
]


def sha256(path: pathlib.Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


OUT.mkdir(parents=True, exist_ok=True)
for (repo, revision), remote, local, expected in FILES:
    path = OUT / local
    if not path.exists() or sha256(path) != expected:
        urllib.request.urlretrieve(f"https://huggingface.co/datasets/{repo}/resolve/{revision}/{remote}", path)
    if (got := sha256(path)) != expected:
        raise SystemExit(f"{local}: sha256 {got}, expected {expected}")
    print(f"ok {local}")
