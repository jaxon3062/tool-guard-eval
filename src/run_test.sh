#!/bin/sh
# Run the shortlisted builds on the frozen test split, one model at a time.
# Builds with a finished result are skipped. Requires `freeze.py verify` to pass.
cd "$(dirname "$0")/.." || exit 1
python3 src/freeze.py verify || exit 1

run() {
    tag=$1
    shift
    [ -f "data/private/runs/$tag/test.json" ] && return 0
    printf '== %s\n' "$tag"
    "$@"
    printf '== %s exit=%s free_gb=%s\n' "$tag" "$?" "$(df -g . | awk 'NR==2 {print $4}')"
}

py() {
    uv --no-progress run --python 3.12 "$@"
}

onnx() {
    run "${1##*/}" py --with 'onnxruntime==1.24.3' --with 'tokenizers==0.22.2' python src/classifier.py run "$1" test
}

for repo in Liceron/attestyx-guard-32m yuu1ch13/momonga-guard-small ArunSIddu/veto-68m \
    yuu1ch13/momonga-guard-base whizzle-io/whizzle-command-check ProCreations/auto-0.4b-ONNX; do
    onnx "$repo"
done

run auto-150m-3 py --with 'torch==2.9.1' --with 'transformers==5.16.1' python src/classifier.py run ProCreations/auto-150m-3 test
run auto-0.4b-3-local-int8 py --with 'torch==2.9.1' --with 'transformers==5.16.1' --with 'onnx==1.20.1' \
    --with 'onnxruntime==1.24.3' python src/quantized_auto.py test
run cat-shell-risk-commander py --with 'cedarpy>=4.12,<5' --with 'scikit-learn==1.9.0' --with 'safetensors==0.7.0' \
    python src/classifier.py run patronus-studio/cat-shell-risk-commander test
# Gyra (12.5 GB) and native Laya (12.3 GB) are not run on test: both failed the
# 648 MB memory limit in development and nearly fill a 16 GB Mac. The GGUF
# builds (Julia, D1, Laya, Shellkeeper, Dark Arbor) failed quality on development
# and were dropped when the owner narrowed the comparison.

echo ALL_DONE
