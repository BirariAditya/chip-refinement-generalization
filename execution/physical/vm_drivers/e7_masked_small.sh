#!/usr/bin/env bash
cd ~/work
for d in superblue18 superblue16; do
  echo "$(date -Is) start $d"
  SKIP_ROUTE=1 EVAL_JOBS=1 bash scripts/physical_v4/run_variants.sh $d scripts/physical_v4/variants_e7_candidates.tsv
  echo "$(date -Is) end $d rc=$?"
done
