#!/usr/bin/env bash
# Placement-stage paired experiment. Route balanced.def under the ordinary
# evaluate_placement.sh protocol for an independent global-route outcome.
set -euo pipefail
design=${1:?design}
source_def=$(realpath -e "${2:?source DEF}")
out=$(realpath -m "${3:?fresh output directory}")
here=$(cd "$(dirname "$0")" && pwd)
work=${WORK:-$HOME/work}
export MAMBA_ROOT_PREFIX=${MAMBA_ROOT_PREFIX:-$HOME/mamba} CONGESTION_ITERATIONS=10
mkdir -p "$(dirname "$out")"
mkdir "$out"
cd "$out"
EXTRACT_REPEATERS=1 bash "$here/evaluate_placement.sh" "$design" "$source_def" before > before.log 2>&1
grep -qx $'status\trepeater_extraction_complete' before/openroad/metrics.tcl.txt
pins=$out/before/openroad/repeaters.tsv
python3 "$here/balance_repeaters.py" "$source_def" "$work/benchmark/$design/$design.lef" "$pins" balanced.def
PLACEMENT_STA_ONLY=1 bash "$here/evaluate_placement.sh" "$design" "$out/balanced.def" after > after.log 2>&1
grep -qx $'status\tplacement_sta_complete' after/openroad/metrics.tcl.txt
EXPECTED_MOVES=$(python3 -c 'import json; print(json.load(open("balanced.json"))["moved"])')
export EXPECTED_MOVES
TECH_LEF="$out/after/openroad_inputs/$design.lef" PLACED_DEF="$out/after/openroad_inputs/balanced.def" \
  REPEATER_PINS="$pins" "${MICROMAMBA:-$HOME/.local/bin/micromamba}" run -n "${OPENROAD_ENV:-or23}" \
  openroad -exit -no_init "$here/check_repeater_sites.tcl" > sites.log 2>&1
grep '^verified_instances=' sites.log
