# Superblue4 timing-weight ablation

This exploratory pilot uses one archived training-chip start. All arms read the same E1 DREAMPlace reference DEF (SHA-256 `3c2ed2f808facbe0303c8cb219f5cfcd469d6b99c75223d186b3945b73ccbdcb`) through the released regulator's `dataset_path` option. Pin slacks and reference pin locations come from placement STA on that reference. The random seed and Python hash seed are both 3. Each arm gets the released policy, the same 512 macros, three final DREAMPlace evaluations and one 10-iteration global route of its selected DEF. Final multithreaded cell placement can still vary.

| Arm | Coefficient multiplying each macro's normalized timing mask |
| --- | --- |
| paired_t2 | 2 for every covered macro |
| paired_mean | Twice the mean peak pin criticality across covered macros |
| paired_peak | Twice this macro's peak pin criticality |

Pin criticality is the retained pin's negative setup slack divided by the design's negative WNS, capped at 1. Coverage requires at least one eligible negative-slack pin. Uncovered macros get zero in all arms. The mean arm matches the average coefficient of the peak arm, so it tests whether any gain comes from assigning stronger weights to particular macros or from weakening timing guidance overall.

The primary comparison is global-route TNS for paired_peak against both controls. Report WNS, violating endpoints, routed wirelength and signal-layer overflow alongside TNS. Lower wirelength or overflow alone does not establish a timing benefit. A single start can motivate replication only. Keep the original E7 selection fixed. Before a transfer claim, repeat on training-design starts, fix the weights and acceptance criteria, and use a fresh evaluation set given the prior inspection of E7.

Run from the project root on the prepared Linux host. Use fresh paths for the extension and output.

```bash
export WORK=~/work EXT=~/work/peak-pilot-r1/ext OUT=~/work/peak-pilot-r1/runs
export START_DEF=$WORK/macro-regulator/results/reference_placement/e1_superblue4/seed_3_2026-11-25_10-59-52/superblue4/superblue4_66.7198.def
export PYTHONHASHSEED=3 CONGESTION_ITERATIONS=10 EVAL_JOBS=2 ROUTE_JOBS=2
printf '%s  %s\n' 3c2ed2f808facbe0303c8cb219f5cfcd469d6b99c75223d186b3945b73ccbdcb "$START_DEF" | sha256sum -c -
test ! -e "$EXT" && test ! -e "$OUT" || exit 1
python3 execution/physical/make_regulator_ext.py "$WORK/macro-regulator" "$EXT"
bash execution/physical/run_variants.sh superblue4 execution/physical/variants_sb4_peak.tsv
```

## Other experiments supported by the literature

- **Path-directed macro guidance.** Extract critical pin-to-pin connections from reference STA, then score moves using the delay-sensitive connections incident on the movable macro. Compare against the same pin-slack mask with the same reference and routing budget. The archived Superblue4 paths include both port and internal register starts. Shi et al. apply path extraction to analytical global placement; transferring it to a frozen macro regulator is an open experiment. [Shi et al., DATE 2025](https://doi.org/10.23919/DATE64628.2025.10993273)
- **Timing-driven standard-cell placement.** Hold the exported macros fixed and compare the current downstream cell placer with a timing-driven placer. Evaluate each on identical floorplan, liberty, RC and routing settings, and charge placement time to the method. This isolates how much timing can be recovered after macro decisions. DREAMPlace 4.0 reports results on the ICCAD 2015 suite. [Liao et al., IEEE TCAD 2023](https://doi.org/10.1109/TCAD.2023.3240132)
- **Spatial congestion calibration.** Compare the existing RUDY footprint score with a per-region estimate calibrated on training placements' routed demand and capacity. Evaluate on separate placements and report routed overflow. A design-wide usage ratio cannot identify which candidate macro sites are congested. RePlAce provides a precedent for using local overflow in placement and evaluating routability. [Cheng et al., IEEE TCAD](https://doi.org/10.1109/TCAD.2018.2859220)
