# E7 with frozen masks

`t2` was selected on superblue4 by `execution/physical/e7_selection_rule.md`. Changes are against the zero-shot run on the same chip. HPWL x1e8, regularity x1e6. One run each.

| Design | Zero-shot HPWL | Zero-shot regularity | t2 HPWL / regularity | c05 HPWL / regularity | t05 HPWL / regularity |
|---|---|---|---|---|---|
| superblue7 | 7.995 | 3.042 | -4.8% / -0.4% | not run | not run |
| superblue10 | 11.108 | 3.255 | -1.4% / -0.1% | +7.2% / -0.0% | not run |
| superblue16 | 5.070 | 1.884 | -0.5% / +2.0% | +0.5% / -0.8% | +1.3% / -0.5% |
| superblue18 | 3.017 | 1.546 | +0.3% / -0.4% | +0.2% / -0.2% | +1.2% / -0.3% |

Routed pairs (10 congestion iterations; slack changes signed, positive = better):

| Design | Placement | Routed WL (m) | Signal overflow | GR WNS (ns) | GR TNS (µs) | GR violating endpoints |
|---|---|---|---|---|---|---|
| superblue7 | zero-shot | not routed | | | | |
| superblue7 | t2 | not routed | | | | |
| superblue10 | zero-shot | 278.7 | 13,285,114 | -77.37 | -175.96 | 12,598 |
| superblue10 | t2 | 266.8 (-4.3%) | 12,477,105 (-6.1%) | -182.91 (-105.55) | -281.94 (-105.98) | 13,106 |
| superblue10 | c05 | 287.7 (+3.2%) | 16,066,471 (+20.9%) | -73.79 (+3.58) | -196.47 (-20.51) | 11,753 |
| superblue16 | zero-shot | 127.7 | 6,178,002 | -43.68 | -56.85 | 14,085 |
| superblue16 | t2 | 130.6 (+2.3%) | 6,135,938 (-0.7%) | -38.28 (+5.40) | -85.42 (-28.57) | 15,442 |
| superblue16 | c05 | 130.3 (+2.1%) | 6,166,920 (-0.2%) | -36.96 (+6.72) | -70.95 (-14.11) | 14,573 |
| superblue18 | zero-shot | 79.8 | 7,467,126 | -7.17 | -2.31 | 1,449 |
| superblue18 | t2 | 79.5 (-0.3%) | 7,463,842 (-0.0%) | -10.22 (-3.05) | -2.86 (-0.55) | 1,023 |
| superblue18 | c05 | 80.2 (+0.5%) | 7,468,211 (+0.0%) | -10.28 (-3.11) | -3.08 (-0.78) | 1,451 |
