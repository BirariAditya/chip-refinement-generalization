# VM launch wrappers

These are the thin shell wrappers that started the runs on `aditya-chipdiffusion-gpu`, copied as they were used. They hard-code that host's layout (`~/work`, `~/mamba`, `~/work/scripts/physical_v*`). The `physical_v*` directories were snapshots of `execution/physical/` taken at launch time; the scripts in `execution/physical/` are the current versions and keep the older behaviour by default.

| Wrapper | What it ran |
|---|---|
| `run_e1.sh`, `run_e1_rest.sh` | E1: released MaskRegulate checkpoint on superblue1/3/4/5 |
| `run_contest_flow.sh`, `launch_sb4.sh` | First milestone: contest, DREAMPlace and MaskRegulate placements of superblue4 through route and STA |
| `run_e7.sh`, `run_e7_chain.sh` | E7 zero-shot evaluation on superblue7/10/16/18 |
| `guidance_e7.sh` | Timing and congestion guidance extraction on the E7 starts |
| `e7_masked_small.sh` | Frozen-mask variants on superblue16/18 |
| `chain_extra.sh` | 29 Nov follow-up: c05 on superblue10, the superblue4 congestion sweep |
| `def_compare.py` | Compares component locations of placed DEFs against the contest DEF |

The variant tables they reference are in `execution/physical/variants_*.tsv`.
