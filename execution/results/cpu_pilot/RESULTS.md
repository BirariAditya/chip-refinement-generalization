# Report execution results

Executed on 18 October 2026. The local implementation and pilot are complete. The report's industrial E1-E7 evaluation is incomplete because this PC has no working DREAMPlace/routing/STA flow and no configured alternative host.

## Measured CPU pilot

**123 trained models, 5808 training episodes, 3176 evaluated episodes; all evaluated placements pass rectangle legality.**
Training seeds: 17, 29, 43. Eight training netlists, four disjoint test netlists and two starts per test netlist. Each model is saved at a predeclared final training budget without test-based selection.

Each specialist received 16 episodes; the union of 35 specialists and each conditioned variant received 560 episodes per seed. The four ablation variants each received 64 episodes per seed. Total measured training time: 226.8 seconds.

| Method | Mean hypervolume | SD across design means | Mean nondominated count |
|---|---:|---:|---:|
| Start | 1.1250 | 0.2500 | 1.00 |
| Greedy sweep | 6.3948 | 0.8084 | 15.50 |
| 35 specialists | 3.0523 | 0.8907 | 6.75 |
| Conditioned PPO | 3.5484 | 0.4785 | 7.08 |
| Chebyshev PPO | 3.1022 | 0.4519 | 5.71 |

At this budget, conditioned PPO scores above the short-trained specialist union, but the greedy sweep scores substantially higher. The timing ablation fails to improve the common timing proxy over the base model. These results demonstrate execution, not validation of the proposed research advantage.

Hypervolume uses fixed start-normalization and reference [2,2,2,2], frozen before evaluation. Points outside the reference box contribute zero volume. Duplicate objective vectors are removed from nondominated counts. The reported count describes the sampled set, not the true Pareto frontier. The reference box and toy objective scaling affect numerical values. No confidence or industrial generalization claim is made.

| Ablation | HPWL / start | Regularity / start | Timing proxy / start | Overflow proxy / start |
|---|---:|---:|---:|---:|
| base | 0.9906 | 1.0598 | 3.7726 | 0.9858 |
| timing | 1.1172 | 1.0367 | 9.2438 | 1.0870 |
| critical_net | 0.8179 | 1.3889 | 1.5280 | 0.8270 |
| congestion | 0.9291 | 1.2409 | 5.3261 | 0.9218 |

Near-zero starting timing costs can amplify normalized ratios despite the fixed 0.1 denominator floor. For transparency, raw averages in the declared synthetic units are also shown:

| Ablation | Mean raw HPWL | Mean raw regularity | Mean raw timing cost | Mean raw overflow |
|---|---:|---:|---:|---:|
| base | 162.4167 | 21.0000 | 2.8168 | 124.4418 |
| timing | 181.4167 | 19.8333 | 4.8290 | 136.8552 |
| critical_net | 132.8750 | 26.9583 | 0.6808 | 104.1650 |
| congestion | 151.4583 | 24.4583 | 2.4965 | 116.0994 |

These short runs are implementation pilots. The 16-episode specialists are particularly undertrained. Equal total transitions do not establish equal runtime, equal tuning effort, or converged specialist performance. Greedy has direct access to the same candidate cost masks and is a demanding control; any learned-policy shortfall remains visible.

![Measured pilot results](results_overview.png)

## Refreshed original-checkpoint component experiment

Superblue18, 512 selected modules, 322 selected nets, native 194-square canvas, hash seed 3. The start comes from nearest-reference grid repair. DREAMPlace, standard-cell placement, routing and STA did not run.

| Placement | Independent selected-net HPWL | Pass seconds |
|---|---:|---:|
| legal_start | 174465.330625 | n/a |
| official_pretrained | 206362.421339 | 69.82 |
| matched_mask_greedy | 100005.499375 | 29.82 |

All three have zero rectangle bounds/overlap violations. The checkpoint changes independent HPWL by -18.28% (positive means improvement), while the matched greedy pass changes it by 42.68%.
These are selected macro/port-net measurements, not global HPWL or published PPA reproduction. The separate hash-seed-unset diagnostic is retained in `results/official_superblue18/` and excluded from this comparison.

## Status against the report

| Report experiment | Executed locally | Remaining |
|---|---|---|
| E1 | Official checkpoint and same-start greedy component pass on superblue18 | Compiled DREAMPlace, official starts and global HPWL/regularity on sb1/3/4/5; within-5% comparison |
| E2 | Path-delay and critical-net variants implemented and trained on synthetic netlists | STA path extraction/refresh, technology-calibrated delay, routed WNS/TNS/NVP |
| E3 | Full RUDY demand plus macro-blocked capacity mask/reward and synthetic PPO ablation | Integration with full native regulator, real routing capacity and overflow comparison |
| E4 | Four-objective synthetic weights sweep and per-objective results | Physical timing/congestion trade-offs under routed evaluation |
| E5 | 35 specialists, FiLM-conditioned PPO and terminal Chebyshev PPO; matched aggregate training transitions; exact 4D hypervolume | Converged industrial-scale training with native ResNet and routing metrics |
| E6 | Verified official diffusion code/checkpoint documentation | Obtain checkpoint, compatible runtime, circuit identity/coordinate adapter and legalization; compare real DREAMPlace/diffusion/random starts |
| E7 | Frozen synthetic policies evaluated on four held-out netlists; released policy component rerun on sb18 | Train extensions on sb1/3/4/5 and evaluate all sb7/10/16/18 through the full flow |

## Reproducibility and evidence

- `protocol.json`: frozen splits, budgets, preference weights, reference point, environment versions and source hashes.
- `training.json` and `seed_*/`: all training logs and 123 checkpoints.
- `runs.json`: every final placement, preference, objective vector, initial cost, legality, candidate count and measured decision time.
- `sets.json`, `sets.csv`, `summary.json`: exact set metrics and summaries.
- `../preflight/`: current upstream failure (`No module named DREAMPlace`) and executable probes.
- `../../README.md`: equations, assumptions, known limitations and rerun command.
