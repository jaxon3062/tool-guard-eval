"""Where Gyra's memory goes: footprint and MLX counters over synthetic inputs of varied length.

Run once per cache setting; stops itself at bench.MEMORY_CAP.
"""

import json
import os
import random
import sys

from bench import CANDIDATES, MODELS, cap_self, fetch, footprint, lock_models
from classifier import ASSETS, GYRA, LAYA, fetch_asset


def main():
    cache_mb = None if len(sys.argv) < 2 else int(sys.argv[1])
    with lock_models():
        weights = [fetch(GYRA, name) for name in CANDIDATES[GYRA]["files"]]
        try:
            for asset in ASSETS[GYRA]:
                fetch_asset(GYRA, asset)
            fetch_asset(LAYA, "laya/laya.py")
            cap_self()
            import mlx.core as mx
            from special import gyra_judge

            if cache_mb is not None:
                mx.set_cache_limit(cache_mb * 10**6)

            def report(step, words):
                print(json.dumps({"step": step, "words": words, "footprint_mb": footprint(os.getpid()) // 10**6,
                                  "active_mb": mx.get_active_memory() // 10**6,
                                  "cache_mb": mx.get_cache_memory() // 10**6}), flush=True)

            predict = gyra_judge(MODELS / GYRA, MODELS / LAYA / "laya/laya.py")
            report("loaded", 0)
            lengths = random.Random(0)
            for step in range(1, 61):
                words = lengths.randrange(10, 1200)
                text = "echo " + "word " * words
                predict({"tool": "bash"}, {"action": text, "working_directory": "/tmp/project", "request": "list files"})
                if step % 5 == 0:
                    report(step, words)
        finally:
            for path in weights:
                path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
