# E1: MaskRegulate reproduction against arXiv 2412.07167 v1 Table 1

One seed (3) per design, CPU, `--eval_policy=True --n_dmp_eval=3` with the released `pretrained_model.pkl`. Paper values are 5-seed means. HPWL x1e8, regularity x1e6.

| Design | Method | HPWL | Paper HPWL | Diff | Within paper std | Regularity | Paper | Diff | Within 5% |
|---|---|---|---|---|---|---|---|---|---|
| superblue1 | DREAMPlace | 8.51 | 8.96 ± 0.84 | -5.0% | yes | 4.111 | 4.15 | -0.9% | no |
| superblue1 | MaskRegulate | 5.90 | 5.77 ± 0.05 | +2.3% | no | 3.315 | 3.31 | +0.2% | yes |
| superblue3 | DREAMPlace | 12.72 | 12.87 ± 1.73 | -1.2% | yes | 4.445 | 4.43 | +0.3% | yes |
| superblue3 | MaskRegulate | 7.04 | 7.05 ± 0.03 | -0.1% | yes | 3.508 | 3.54 | -0.9% | yes |
| superblue4 | DREAMPlace | 6.67 | 6.81 ± 0.23 | -2.0% | yes | 3.051 | 3.06 | -0.3% | yes |
| superblue4 | MaskRegulate | 4.07 | 4.15 ± 0.06 | -2.0% | no | 2.170 | 2.18 | -0.5% | yes |
| superblue5 | DREAMPlace | 9.20 | 8.78 ± 1.47 | +4.8% | yes | 4.815 | 4.84 | -0.5% | yes |
| superblue5 | MaskRegulate | 7.07 | 6.94 | +1.8% | n/a | 4.239 | 4.23 | +0.2% | yes |

MaskRegulate rows within 5% on both metrics: 4/4. All rows: 7/8.
