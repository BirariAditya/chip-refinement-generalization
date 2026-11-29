#!/usr/bin/env bash
# OpenROAD flow on the contest-supplied placed DEF (reference placement, no DREAMPlace).
set -euo pipefail
D=${1:-superblue4}; W=~/work; B=$W/benchmark/$D; R=$W/runs/$D-contest
mkdir -p $R
python3 $W/scripts/physical/prepare_openroad_inputs.py --lef $B/$D.lef --def $B/$D.def --verilog $B/$D.v --out-dir $R/openroad_inputs > $R/prepare.log
top=$(python3 -c "import json;print(json.load(open(\"$R/openroad_inputs/openroad_input_changes.json\"))[\"lef\"][\"routing_layers\"][-1])")
export DESIGN=$D TECH_LEF=$R/openroad_inputs/$D.lef PLACED_DEF=$R/openroad_inputs/$D.def VERILOG=$R/openroad_inputs/$D.v SDC=$B/$D.sdc LIB_EARLY=$B/${D}_Early.lib LIB_LATE=$B/${D}_Late.lib OUT_DIR=$R/openroad SIGNAL_LAYERS=metal2-$top
export MAMBA_ROOT_PREFIX=~/mamba
~/mamba/envs/dp/bin/time -v ~/.local/bin/micromamba run -n or23 openroad -exit -no_init $W/scripts/physical/flow_superblue.tcl > $R/openroad.log 2> $R/openroad.time
