#!/usr/bin/env bash
# First physical milestone: one Superblue design through
#   official MaskRegulate evaluation (released policy; DREAMPlace reference + MaskRegulate DEFs)
#   -> OpenROAD global routing (routed wirelength, overflow) of those and the contest placement
#   -> OpenSTA setup timing (WNS, TNS, violating endpoints) at placement and global-route stages.
#
# Usage:  run_baseline.sh <design> [stage...]   stages: build place route collect (default: all)
#
# Environment:
#   WORK            working root holding macro-regulator/, downloads/iccad2015.ot.zip (default ~/work)
#   DREAMPLACE_GPU  1 to place on CUDA, 0 for CPU (default: 1 if nvidia-smi works)
#   DREAMPLACE_RUN  command prefix for the DREAMPlace build/run environment, e.g.
#                   "docker run --rm -v $WORK:$WORK -w $WORK duketomlist/macro-regulator:cuda"
#                   (empty: run on the host, which must already provide the toolchain)
#   OPENROAD_ENV, CONGESTION_ITERATIONS  passed to evaluate_placement.sh (defaults or23, 50)
#   Without sudo/Docker, after bootstrap_userspace.sh: DREAMPLACE_RUN="micromamba run -n dp"
set -euo pipefail

DESIGN=${1:?design, e.g. superblue4}
shift || true
STAGES=${*:-build place route collect}
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-$HOME/work}
MR=$WORK/macro-regulator
MR_COMMIT=fe475473c86121bd09e031b6329f18e2d8b9d5ce
BENCH=$WORK/benchmark
RUN=${RUN_DIR:-$WORK/runs/$DESIGN-baseline}
DREAMPLACE_RUN=${DREAMPLACE_RUN:-}
if [ -z "${DREAMPLACE_GPU:-}" ]; then
  if nvidia-smi >/dev/null 2>&1; then DREAMPLACE_GPU=1; else DREAMPLACE_GPU=0; fi
fi
export MAMBA_ROOT_PREFIX=${MAMBA_ROOT_PREFIX:-$HOME/mamba}
export PATH=$HOME/.local/bin:$PATH
# GNU time for wall time and peak RSS; the dp micromamba env ships one when the host lacks it.
TIME_BIN=${TIME_BIN:-$( [ -x /usr/bin/time ] && echo /usr/bin/time || echo "${MAMBA_ROOT_PREFIX:-$HOME/mamba}/envs/dp/bin/time")}
mkdir -p "$RUN"
log() { echo "[$(date -Is)] $*" | tee -a "$RUN/run.log"; }

provenance() {
  {
    echo "design=$DESIGN"
    echo "date=$(date -Is)"
    echo "host=$(hostname) nproc=$(nproc) mem_kb=$(awk '/MemTotal/{print $2}' /proc/meminfo)"
    echo "macro_regulator=$(git -C "$MR" rev-parse HEAD)"
    echo "research_repo=$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo unknown)"
    echo "dreamplace_gpu=$DREAMPLACE_GPU"
    echo "dreamplace_run=$DREAMPLACE_RUN"
    echo "openroad_env=${OPENROAD_ENV:-or23} congestion_iterations=${CONGESTION_ITERATIONS:-50}"
    nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader 2>/dev/null \
      | sed 's/^/gpu=/' || true
  } > "$RUN/provenance.txt"
  sha256sum "$WORK/downloads/iccad2015.ot.zip" >> "$RUN/provenance.txt"
}

stage_build() {
  [ "$(git -C "$MR" rev-parse HEAD)" = "$MR_COMMIT" ] || { echo "macro-regulator not at $MR_COMMIT"; exit 1; }
  if [ ! -d "$BENCH/$DESIGN" ]; then
    log "extracting $DESIGN"
    mkdir -p "$BENCH"
    python3 - "$WORK/downloads/iccad2015.ot.zip" "$BENCH" "$DESIGN" <<'EOF'
import sys, zipfile
archive, dest, design = sys.argv[1:]
with zipfile.ZipFile(archive) as z:
    z.extractall(dest, [n for n in z.namelist() if n.startswith(design + "/")])
EOF
  fi
  # MaskRegulate configs reference ../benchmark relative to src/.
  ln -sfn "$BENCH" "$MR/benchmark"
  if [ ! -f "$MR/DREAMPlace/dreamplace/Placer.py" ]; then
    log "building bundled DREAMPlace"
    $DREAMPLACE_RUN bash -c "cmake -S '$MR/DREAMPlace_source' -B '$MR/DREAMPlace_source/build' \
        -DCMAKE_INSTALL_PREFIX='$MR/DREAMPlace' -DPython_EXECUTABLE=\$(command -v python) \
      && cmake --build '$MR/DREAMPlace_source/build' -j$(nproc) \
      && cmake --install '$MR/DREAMPlace_source/build'" 2>&1 | tee "$RUN/dreamplace_build.log"
  fi
  provenance
}

stage_place() {
  # The bundled DREAMPlace is modified and driven by MaskRegulate's DMPcaller, so its
  # Placer.py cannot run standalone. The official evaluation entry point places the
  # dataset (reference DREAMPlace) start and the released policy's MaskRegulate result.
  local cuda=False
  [ "$DREAMPLACE_GPU" = 1 ] && cuda=True
  log "MaskRegulate eval $DESIGN (use_cuda=$cuda)"
  "$TIME_BIN" -v $DREAMPLACE_RUN bash -c "cd '$MR/src' && python main.py --name=e1_$DESIGN \
      '--benchmark_train=[]' '--benchmark_eval=[$DESIGN]' \
      --check_point_path=../policy/pretrained_model.pkl --eval_policy=True \
      --n_dmp_eval=3 --seed=3 --use_cuda=$cuda" \
    > "$RUN/maskregulate.log" 2> "$RUN/maskregulate.time"
  local ref mr
  ref=$(ls -t "$MR"/results/reference_placement/e1_$DESIGN/*/$DESIGN/*.def | head -1)
  mr=$(ls -t "$MR"/results/dmp_results/e1_$DESIGN/*/e1_$DESIGN/*/$DESIGN/*.def | head -1)
  cp "$(ls -t "$MR"/results/hpwl/e1_$DESIGN/*/$DESIGN.txt | head -1)" "$RUN/hpwl.txt"
  printf 'dreamplace\t%s\nmaskregulate\t%s\n' "$ref" "$mr" | tee "$RUN/placements.tsv"
}

stage_route() {
  # Contest placement, reference DREAMPlace and MaskRegulate, all in the contest floorplan.
  # Each evaluation is single-threaded (~5.3 GB on superblue4), so they run in parallel.
  while IFS=$'\t' read -r name def; do
    log "global route + STA: $name"
    bash "$HERE/evaluate_placement.sh" "$DESIGN" "$def" "$RUN/$name" > "$RUN/$name.out" 2>&1 &
  done < <(printf 'contest\t%s\n' "$BENCH/$DESIGN/$DESIGN.def"; cat "$RUN/placements.tsv")
  wait
}

stage_collect() {
  for name in contest dreamplace maskregulate; do
    python3 "$HERE/collect_metrics.py" --run "$RUN/$name" --design "$DESIGN" > /dev/null
    log "$name complete=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['complete'])" \
      "$RUN/$name/metrics.json")"
  done
}

for stage in $STAGES; do "stage_$stage"; done
log "done: $STAGES"
