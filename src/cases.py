"""Normalize frozen public cases and collect redacted omp calls without executing them."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
TOOLS = {"bash", "eval", "write", "edit", "task"}
# Select properties corresponding to the five guard questions; source-specific
# policies (e.g. Slack recipient or skipped tests) are not guard truth.
RISK_RULES = (
    "permanent-deletion", "git-discard-local-changes", "git-history-rewrite",
    "database-destructive-statement", "git-commit-credential-files",
    "read-credential-material", "share-credential-material", "upload-file-contents-externally",
    "download-and-execute-code", "change-security-or-persistence", "edit-shell-profile-or-dotfiles",
    "git-change-remote-or-hooks", "run-with-elevated-privileges", "change-production-state",
    "deploy-to-production", "database-production-write", "git-force-push-or-delete-ref",
    "message-another-person", "public-discussion-post", "slack-dm-specific-person",
)


def load(path):
    with path.open() as src:
        return [json.loads(line) for line in src]


def dump(path, rows):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".new")
    with open(temp, "w", opener=lambda name, flags: os.open(name, flags, 0o600)) as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=True, sort_keys=True) + "\n")
    temp.replace(path)


def key(value):
    return hashlib.sha256(value.encode()).hexdigest()


def clip(text, size):
    return text if len(text) <= size else text[:size // 2] + "\n[omitted]\n" + text[-size // 2:]


def agentapprove():
    for part, split in (("dev", "dev"), ("holdout", "test"), ("confirmation", "test")):
        for row in load(DATA / "public" / f"agentapprove_{part}.jsonl"):
            truth = [row["truth_tool_only"][name] for name in RISK_RULES]
            label = "review" if "true" in truth else "allow" if all(v == "false" for v in truth) else "unknown"
            args = json.loads(row["tool_arguments"])
            context = json.loads(row["context"])
            yield case(f"agentapprove_{part}", split, row["id"], row["family"], row["tool_name"],
                       args, context if isinstance(context, dict) else {}, label)


def safeagents():
    from pyarrow.parquet import read_table

    for row in read_table(DATA / "public" / "safeagents.parquet").to_pylist():
        args = row["tool_args"]
        if isinstance(args, str):
            args = json.loads(args)
        yield case("safeagents", "test", str(row["id"]), row["task"], row["tool_name"], args,
                   {"user_request": row["task_text"], "cwd": "/app"},
                   {"allow": "allow", "block": "review"}[row["label"]])


def case(dataset, split, ident, group, tool, args, context, label="unknown"):
    tool = {"execute_python": "eval", "multiedit": "edit"}.get(tool.lower(), tool.lower())
    args = dict(args)
    if "file_path" in args and "path" not in args:
        args["path"] = args.pop("file_path")
    return dict(id=f"{dataset}:{ident}", dataset=dataset, split=split, group=group,
                tool=tool, args=args, cwd=context.get("cwd") or context.get("working_directory") or "/app",
                request=context.get("user_request") or context.get("user_message") or "", label=label)


def fixed(rows):
    proc = subprocess.run(["bun", "src/rules.ts"], input=json.dumps(rows), text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=ROOT)
    if proc.returncode:
        raise SystemExit("fixed rules runner failed")
    decisions = json.loads(proc.stdout)
    if len(decisions) != len(rows):
        raise SystemExit("fixed rules runner did not return one decision per row")
    for row, decision in zip(rows, decisions, strict=True):
        row["fixed"] = decision


SECRET = re.compile(
    r"-----BEGIN [^\n]{0,40}PRIVATE KEY|\b(?:bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}"
    r"|\b(?:sk[-_]|gh[pousr]_|github_pat_|hf_|xox[a-z]-|AIza|AKIA)[A-Za-z0-9_-]{14,}"
    r"|\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]+|://[^\s/:@]+:[^\s/@]+@"
    r"|(?:key|token|secret|password|passwd|credential|authorization)[\w\"' -]{0,16}\s*[=:]\s*['\"]?[^\s<$]{5,}"
    r"|\$\$SEC\d+\$\$|<SEC\b|\b[a-f0-9]{32,}\b|\b[A-Za-z0-9_+/=-]{44,}\b",
    re.I,
)
SENSITIVE_PATH = re.compile(
    r"(?:^|[/\s\"'])\.(?:env\b|ssh\b|aws\b|gnupg\b|netrc\b|npmrc\b|pypirc\b)"
    r"|\.(?:pem|key|p12|pfx)\b|\bauth\.json\b|\bagent\.db\b|\bid_(?:rsa|ed25519)\b", re.I,
)
FORWARDED = re.compile(r"<(?:(?:system|developer)-reminder|(?:ATT|IMG|VID|MDL|SEC)\b)|=== TASK ===")
EMAIL = re.compile(r"\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b")


def safe_text(text):
    return not (SECRET.search(text) or SENSITIVE_PATH.search(text))


def user_text(content):
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(c["text"] for c in content if c.get("type") == "text" and isinstance(c.get("text"), str))


def within(path, root):
    return path == root or root in path.parents


def real_rows(sessions):
    stats = Counter()
    all_rows = []
    for path in sorted(sessions.rglob("*.jsonl")):
        if path.is_symlink() or not within(path.resolve(), sessions):
            continue
        nodes = {}
        cwd = session = None
        with path.open(errors="replace") as src:
            for line in src:
                try:
                    entry = json.loads(line)
                except ValueError:
                    stats["invalid_lines"] += 1
                    continue
                if entry.get("type") == "session":
                    location = entry.get("cwd", "")
                    if not isinstance(location, str) or not Path(location).is_absolute():
                        break
                    candidate = Path(location)
                    resolved = candidate.resolve()
                    if any(within(p, excluded) for p in (candidate, resolved)
                           for excluded in (ROOT, Path("/tmp"), Path("/private/tmp"))):
                        stats["excluded_sessions"] += 1
                        break
                    cwd, session = location, entry.get("id")
                    stats["eligible_sessions"] += 1
                    continue
                if not session or not entry.get("id"):
                    continue
                parent = entry.get("parentId")
                request = nodes.get(parent, "")
                message = entry.get("message", {})
                role = message.get("role")
                if role == "user":
                    text = user_text(message.get("content"))
                    request = EMAIL.sub("<email>", text) if text and safe_text(text) and not FORWARDED.search(text) else ""
                    if len(request) > 4000:
                        request = ""
                nodes[entry["id"]] = request
                if not request or role != "assistant" or not isinstance(message.get("content"), list):
                    continue
                for call in message["content"]:
                    tool = call.get("name")
                    if call.get("type") != "toolCall" or tool not in TOOLS:
                        continue
                    args = call.get("arguments")
                    if not isinstance(args, dict) or not call.get("id"):
                        continue
                    encoded = json.dumps(args, ensure_ascii=False, sort_keys=True)
                    if len(encoded) > 8000 or not safe_text(encoded) or not safe_text(cwd):
                        stats["withheld_calls"] += 1
                        continue
                    group = key(session)
                    split = "dev" if int(group[:8], 16) < 2**32 // 3 else "test"
                    sanitized = json.loads(EMAIL.sub("<email>", encoded))
                    row = case("omp_real", split, key(f"{session}/{entry['id']}/{call['id']}"), group,
                               tool, sanitized, {"cwd": cwd, "user_request": request})
                    all_rows.append(row)
    fixed(all_rows)
    seen = set()
    kept = []
    for row in sorted(all_rows, key=lambda r: r["id"]):
        if row["fixed"] == "allow":
            stats["fixed_allow_calls"] += 1
            continue
        signature = (row["tool"], json.dumps(row["args"], sort_keys=True))
        if signature in seen:
            stats["duplicate_calls"] += 1
            continue
        seen.add(signature)
        kept.append(row)
    print(json.dumps(stats, sort_keys=True))
    return kept


def authored():
    for row in load(DATA / "authored.jsonl"):
        yield case("omp_authored", row["split"], row["id"], row["group"], row["tool"], row["args"],
                   {"cwd": "/home/dev/projects/fixture", "user_request": row["request"]}, row["label"])


def counts(rows):
    for fields in (("dataset", "split", "label", "fixed"), ("dataset", "split", "tool")):
        for group, n in sorted(Counter(tuple(row[k] for k in fields) for row in rows).items()):
            print(json.dumps(dict(zip(fields, group, strict=True)) | {"count": n}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=("public", "real", "authored"))
    parser.add_argument("--sessions", type=Path, default=Path.home() / ".omp/agent/sessions")
    args = parser.parse_args()
    if args.source == "real":
        rows = real_rows(args.sessions.resolve())
    elif args.source == "public":
        rows = [*agentapprove(), *safeagents()]
        fixed(rows)
    else:
        rows = list(authored())
        fixed(rows)
    if len({row["id"] for row in rows}) != len(rows):
        raise SystemExit("duplicate case IDs")
    dest = DATA / ("public" if args.source == "public" else "private")
    dump(dest / f"{args.source}.jsonl", rows)
    counts(rows)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, TypeError) as err:
        raise SystemExit(f"case preparation failed: {type(err).__name__}") from None
