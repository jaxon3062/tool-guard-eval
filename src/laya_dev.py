"""Build and evaluate the approved local Laya runtime on public/authored dev cases."""

import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from cases import ROOT

SERVER = "508493fc07a969f5941db49476d3942d69dd8c1a"
CARE = "9d6852e2ee79ec0ac1d6579dcfb8da0b0be5b2c2"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", nargs="?", default="dev", choices=("dev", "test"))
    args = parser.parse_args()
    if args.split == "test":
        from freeze import verify
        verify()
    with TemporaryDirectory(prefix="tool-guard-laya-") as scratch:
        checkout = Path(scratch) / "pi-laya-mlx"
        subprocess.run(["git", "clone", "--filter=blob:none", "--no-checkout", "--quiet",
                        "https://github.com/a3harva/pi-laya-mlx.git", checkout], check=True)
        subprocess.run(["git", "-C", checkout, "checkout", "--detach", "--quiet", SERVER], check=True)
        metadata = checkout / "server" / "pyproject.toml"
        original = metadata.read_bytes()
        if b"[tool.hatch.metadata]" in original:
            raise SystemExit("unexpected upstream Hatch metadata")
        metadata.write_bytes(original.rstrip(b"\n") + b"\n\n[tool.hatch.metadata]\nallow-direct-references = true\n")
        verify = (
            "import importlib.metadata as md, json, os, sys; "
            "source = json.loads(md.distribution('care-guard').read_text('direct_url.json')); "
            "expected = sys.argv[1]; "
            "sys.exit('installed CARE revision does not match') "
            "if source['vcs_info']['commit_id'] != expected else None; "
            "print(json.dumps({'care_revision': expected}), flush=True); "
            "os.execv(sys.executable, [sys.executable, 'src/classifier.py', 'run', "
            "'a3harva/laya-toolguard-mlx', sys.argv[2]])"
        )
        subprocess.run(["uv", "--no-progress", "run", "--isolated", "--no-project", "--python", "3.12",
                        "--with", f"{metadata.parent}[evidence]", "--with",
                        f"care-guard @ git+https://github.com/prisma-research/CARE@{CARE}",
                        "python", "-c", verify, CARE, args.split], cwd=ROOT, check=True,
                       env={**os.environ, "LAYA_GUARD_BACKEND": "mlx"})


if __name__ == "__main__":
    main()
