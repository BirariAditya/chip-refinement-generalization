#!/usr/bin/env bash
# E2-E4: released MaskRegulate policy with inference-time timing/congestion masks
# (macro-regulator-ext, regulator_guidance.py), then the fixed routing/timing evaluation.
#
# Usage: run_variants.sh <design> <variants.tsv>
#   variants.tsv rows: tag timing_coeff congestion_coeff timing_mode
# Environment: WORK (~/work), EVAL_JOBS (concurrent regulator evals, default 2),
#   ROUTE_JOBS (concurrent routing evals, default 3), CONGESTION_ITERATIONS (default 10),
#   BASELINE_DEF (E1 MaskRegulate DEF; a control whose DEF matches it is not re-routed),
#   START_DEF (optional common reference DEF for the upstream dataset_path option),
#   EXT (regulator extension tree), OUT (per-design variant output directory),
#   SKIP_ROUTE=1 (regulator evals only)
set -euo pipefail
D=${1:?design}; VARIANTS=$(readlink -f "${2:?variants.tsv}")
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-$HOME/work}
EXT=${EXT:-$WORK/macro-regulator-ext}
OUT=${OUT:-$WORK/runs/variants/$D}
if [ -n "${START_DEF:-}" ]; then
  START_DEF=$(realpath -e "$START_DEF")
  test -s "$START_DEF"
  export START_DEF
fi
export MAMBA_ROOT_PREFIX=${MAMBA_ROOT_PREFIX:-$HOME/mamba} WORK HERE EXT OUT D
export CONGESTION_ITERATIONS=${CONGESTION_ITERATIONS:-10}
MM=${MICROMAMBA:-$HOME/.local/bin/micromamba}; export MM
TIME_BIN=${TIME_BIN:-$MAMBA_ROOT_PREFIX/envs/dp/bin/time}; export TIME_BIN
mkdir -p "$OUT"

eval_one() {  # tag tc cc mode
  local tag=$1 dir=$OUT/$1
  mkdir -p "$dir"
  printf 'tag=%s timing_coeff=%s congestion_coeff=%s timing_mode=%s start=%s\n' "$@" "$(date -Is)" > "$dir/variant.txt"
  local start_args=()
  if [ -n "${START_DEF:-}" ]; then
    start_args+=("--dataset_path=$START_DEF")
    sha256sum "$START_DEF" > "$dir/start_def.sha256"
  fi
  (cd "$EXT/src" && "$TIME_BIN" -v "$MM" run -n dp python main.py --name="x_${tag}_$D" \
      "--benchmark_train=[]" "--benchmark_eval=[$D]" \
      --check_point_path=../policy/pretrained_model.pkl --eval_policy=True \
      --n_dmp_eval=3 --seed=3 --use_cuda=False "${start_args[@]}" \
      --timing_coeff="$2" --congestion_coeff="$3" --timing_mode="$4" \
      --guidance_root="$WORK/guidance" > "$dir/maskregulate.log" 2> "$dir/maskregulate.time")
  local def
  def=$(ls -t "$EXT"/results/dmp_results/x_${tag}_$D/*/x_${tag}_$D/*/$D/*.def | head -1)
  echo "$def" > "$dir/placed_def.txt"
  sha256sum "$def" | cut -d' ' -f1 > "$dir/placed_def_sha256.txt"
  cp "$(ls -t "$EXT"/results/hpwl/x_${tag}_$D/*/$D.txt | head -1)" "$dir/hpwl.txt"
  cp "$(ls -t "$EXT"/results/dmp_results/x_${tag}_$D/*/${D}_guidance.json 2>/dev/null | head -1)" \
     "$dir/guidance.json" 2>/dev/null || true
  echo "end=$(date -Is)" >> "$dir/variant.txt"
}

route_one() {  # tag
  local dir=$OUT/$1 def
  def=$(cat "$dir/placed_def.txt")
  if [ -n "${BASELINE_DEF:-}" ] && [ "$(sha256sum < "$def")" = "$(sha256sum < "$BASELINE_DEF")" ]; then
    echo "identical to baseline DEF $BASELINE_DEF; not re-routed" > "$dir/route_skipped.txt"
    return
  fi
  bash "$HERE/evaluate_placement.sh" "$D" "$def" "$dir/route" > "$dir/route.out" 2>&1
  python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["complete"] else 1)' "$dir/route/metrics.json"
}
export -f eval_one route_one

grep -v '^#' "$VARIANTS" | xargs -P "${EVAL_JOBS:-2}" -L 1 bash -eu -o pipefail -c 'eval_one "$@"' _
[ "${SKIP_ROUTE:-0}" = 1 ] && { echo "evals done, routing skipped $(date -Is)" > "$OUT/done_$(basename "$VARIANTS").txt"; exit 0; }
cut -f1 "$VARIANTS" | grep -v '^#' | xargs -P "${ROUTE_JOBS:-3}" -n 1 bash -eu -o pipefail -c 'route_one "$1"' _
echo "all done $(date -Is)" > "$OUT/done.txt"
