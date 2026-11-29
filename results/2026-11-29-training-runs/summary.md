# Training-chip timing pilots (29 Nov 2026)

Placement-stage STA (placement parasitics) unless marked routed. Slack changes are signed: positive is better.

## Same macros, three cell placements (rerank-pilot-v1)

| Design | WNS range (ns) | TNS range (µs) | HPWL range | Timing-selected vs HPWL-selected: WNS / TNS / HPWL |
|---|---|---|---|---|
| superblue1 | 2.91 | 0.16 | 0.08% | +0.00 / +0.00 / +0.00% |
| superblue3 | 1.76 | 2.98 | 0.18% | +0.00 / +0.00 / +0.00% |
| superblue4 | 0.99 | 2.10 | 0.03% | +0.53 / +0.06 / +0.03% |
| superblue5 | 14.12 | 0.46 | 0.19% | +9.82 / +0.00 / +0.16% |

## Critical inverter rebalancing (repeater-pilot-v1)

| Start | WNS before (ns) | TNS before (µs) | Geometric: moved, ΔWNS, ΔTNS | Elmore: moved, ΔWNS, ΔTNS |
|---|---|---|---|---|
| superblue1 | -119.85 | -92.86 | 143, +0.92, +1.15 (+1.2%) | 162, +0.03, +0.41 (+0.4%) |
| superblue3 | -145.87 | -70.02 | 231, +0.00, -0.30 (-0.4%) | 170, +0.00, +0.15 (+0.2%) |
| superblue4 (E1) | -43.83 | -82.79 | 161, -3.02, -0.77 (-0.9%) | 134, -2.20, -0.43 (-0.5%) |
| superblue4 (t2) | -34.50 | -67.99 | 159, -0.26, +1.25 (+1.8%) | 123, +0.00, +0.83 (+1.2%) |
| superblue5 | -140.51 | -69.74 | 393, +0.21, +0.20 (+0.3%) | 321, +0.04, +0.51 (+0.7%) |

Percentages are the relative TNS improvement. Two repeated 'before' runs gave identical STA, so placement-stage STA is deterministic here.

## Paired timing-weight arms, superblue4, routed (peak-pilot-r1)

| Arm | Routed WL (m) | Signal overflow | GR WNS (ns) | GR TNS (µs) | GR violating endpoints |
|---|---|---|---|---|---|
| paired_t2 | 102.8 | 3,118,699 | -44.09 | -65.00 | 8,011 |
| paired_mean | 102.5 | 2,940,499 | -55.53 | -76.91 | 8,073 |
| paired_peak | 101.7 | 2,907,077 | -65.15 | -83.29 | 8,309 |
