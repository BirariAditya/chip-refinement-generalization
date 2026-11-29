# E7: zero-shot MaskRegulate on unseen chips against arXiv 2412.07167 v1 Table 2

Released `pretrained_model.pkl` (trained on superblue1/3/4/5), one seed (3), CPU, `--eval_policy=True --n_dmp_eval=3`. Paper values are 5-seed means. HPWL x1e8, regularity x1e6. The reference is the DREAMPlace placement the regulator starts from (not in Table 2).

| Design | HPWL | Paper HPWL | Diff | Regularity | Paper | Diff | Within 5% | Reference HPWL | vs reference |
|---|---|---|---|---|---|---|---|---|---|
| superblue7 | 7.99 | 7.99 ± 0.06 | +0.1% | 3.042 | 3.04 | +0.1% | yes | 23.00 | -65.2% |
| superblue10 | 11.11 | 11.55 ± 0.27 | -3.8% | 3.255 | 3.25 | +0.1% | yes | 12.20 | -9.0% |
| superblue16 | 5.07 | 5.16 ± 0.05 | -1.7% | 1.884 | 1.87 | +0.7% | yes | 9.39 | -46.0% |
| superblue18 | 3.02 | 3.04 ± 0.02 | -0.7% | 1.546 | 1.54 | +0.4% | yes | 4.30 | -29.8% |

Rows within 5% on both metrics: 4/4.
