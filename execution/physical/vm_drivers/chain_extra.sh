#!/usr/bin/env bash
# Extra tests (29 Nov): c05 on superblue10 (eval, then route once memory frees) and a
# congestion-weight sweep on superblue4. Waits on files so peak memory stays under ~50 GB.
set -u; cd ~/work; S=scripts/physical_v5; V=runs/variants
waitfor() { while :; do ok=1; for f in "$@"; do [ -e "$f" ] || ok=0; done; [ $ok = 1 ] && return; sleep 120; done; }
log() { echo "$(date -Is) $*"; }
waitfor $V/superblue4/c05_r2/hpwl.txt; log "sb4 repeat evals done"
log "start sb10 c05 eval"; SKIP_ROUTE=1 EVAL_JOBS=1 bash $S/run_variants.sh superblue10 $S/variants_c05.tsv; log "end sb10 c05 eval"
log "start sb4 csweep"; EVAL_JOBS=1 ROUTE_JOBS=2 bash $S/run_variants.sh superblue4 $S/variants_sb4_csweep.tsv &
waitfor $V/superblue4/ctrl_r2/route/metrics.json $V/superblue4/ctrl_r3/route/metrics.json $V/superblue16/c05/route/metrics.json $V/superblue18/c05/route/metrics.json
log "start sb10 c05 route"; CONGESTION_ITERATIONS=10 bash $S/evaluate_placement.sh superblue10 $(cat $V/superblue10/c05/placed_def.txt) $V/superblue10/c05/route > $V/superblue10/c05/route.out 2>&1; log "end sb10 c05 route"
wait; log "chain done"
