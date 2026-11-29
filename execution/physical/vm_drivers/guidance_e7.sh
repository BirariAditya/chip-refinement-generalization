#!/usr/bin/env bash
# Timing/congestion mask inputs for the E7 test chips, from each chip's E7 DREAMPlace reference placement.
set -u
cd ~/work
for d in superblue18 superblue16 superblue10 superblue7; do
  ref=$(ls -t macro-regulator/results/reference_placement/e7_$d/*/$d/${d}_*.def | head -1)
  echo "$(date -Is) start $d $ref"
  GUIDANCE_OUT=$HOME/work/guidance/$d bash scripts/physical_v4/evaluate_placement.sh $d $ref runs/guidance/$d > runs/guidance/$d.out 2>&1
  echo "$(date -Is) end $d rc=$?"
done
