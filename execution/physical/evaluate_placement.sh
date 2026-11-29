#!/usr/bin/env bash
# Evaluate one placed Superblue DEF with fixed settings:
#   prepare_openroad_inputs.py (cut layers/vias, undefined tracks, out-of-die IO pins,
#   DEF-only obstruction macros) -> flow_superblue.tcl (STA at placement parasitics,
#   global route, STA at global-route parasitics) -> collect_metrics.py.
#
# Usage: evaluate_placement.sh <design> <placed.def> <run_dir>
# Environment: WORK (default ~/work), OPENROAD_ENV (micromamba env, default or23),
#   CONGESTION_ITERATIONS (FastRoute rip-up iterations, default 50),
#   GUIDANCE_OUT (dump regulator mask inputs after placement STA and stop; see
#   extract_guidance.tcl)
set -euo pipefail
DESIGN=${1:?design}
PLACED=$(readlink -f "${2:?placed DEF}")
RUN=${3:?run dir}
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-$HOME/work}
B=$WORK/benchmark/$DESIGN
export MAMBA_ROOT_PREFIX=${MAMBA_ROOT_PREFIX:-$HOME/mamba}
MM=${MICROMAMBA:-$HOME/.local/bin/micromamba}
OPENROAD_ENV=${OPENROAD_ENV:-or23}
TIME_BIN=${TIME_BIN:-$( [ -x /usr/bin/time ] && echo /usr/bin/time || echo "$MAMBA_ROOT_PREFIX/envs/dp/bin/time")}

mkdir -p "$RUN"
{
  echo "design=$DESIGN"
  echo "placed_def=$PLACED"
  echo "placed_def_sha256=$(sha256sum "$PLACED" | cut -d' ' -f1)"
  echo "date=$(date -Is) host=$(hostname) nproc=$(nproc)"
  echo "research_repo=$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo unknown)"
  echo "openroad_env=$OPENROAD_ENV $("$MM" list -n "$OPENROAD_ENV" openroad | awk '/openroad/{print $2}')"
} > "$RUN/provenance.txt"

# Every placement is evaluated in the contest floorplan (die, rows, tracks, IO pins), so
# MaskRegulate's cropped-canvas DEFs and the contest DEF see the same chip.
python3 "$HERE/prepare_openroad_inputs.py" --lef "$B/$DESIGN.lef" --def "$PLACED" \
  --verilog "$B/$DESIGN.v" --floorplan-def "$B/$DESIGN.def" \
  --out-dir "$RUN/openroad_inputs" > "$RUN/prepare.log"
top=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['lef']['routing_layers'][-1])" \
  "$RUN/openroad_inputs/openroad_input_changes.json")

DESIGN=$DESIGN TECH_LEF="$RUN/openroad_inputs/$DESIGN.lef" \
PLACED_DEF="$RUN/openroad_inputs/$(basename "$PLACED")" \
VERILOG="$RUN/openroad_inputs/$DESIGN.v" SDC="$B/$DESIGN.sdc" \
LIB_EARLY="$B/${DESIGN}_Early.lib" LIB_LATE="$B/${DESIGN}_Late.lib" \
OUT_DIR="$RUN/openroad" SIGNAL_LAYERS="metal2-$top" FLOW_DIR="$HERE" \
  "$TIME_BIN" -v "$MM" run -n "$OPENROAD_ENV" openroad -exit -no_init "$HERE/flow_superblue.tcl" \
  > "$RUN/openroad.log" 2> "$RUN/openroad.time" || echo "openroad exited non-zero" >&2

python3 "$HERE/collect_metrics.py" --run "$RUN" --design "$DESIGN"
