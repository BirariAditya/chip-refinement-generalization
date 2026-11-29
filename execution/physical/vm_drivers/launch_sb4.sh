#!/usr/bin/env bash
# Superblue4 fixed-protocol evaluations: contest floorplan restored for every placement.
set -u
W=$HOME/work; S=$W/scripts/physical_v2
DMP=$(sed -n s/placed_def=//p $W/runs/superblue4-dreamplace/provenance.txt)
MR=$(sed -n s/placed_def=//p $W/runs/superblue4-maskregulate/provenance.txt)
CON=$W/benchmark/superblue4/superblue4.def
launch() { # name def iters
  mkdir -p $W/runs/sb4/$1
  CONGESTION_ITERATIONS=$3 setsid nohup bash $S/evaluate_placement.sh superblue4 $2 $W/runs/sb4/$1 \
    > $W/runs/sb4/$1/evaluate.out 2>&1 < /dev/null &
  echo "$1 pid $!"
}
launch contest-it10 $CON 10
launch dreamplace-it10 $DMP 10
launch maskregulate-it10 $MR 10
launch dreamplace-it50 $DMP 50
launch maskregulate-it50 $MR 50
