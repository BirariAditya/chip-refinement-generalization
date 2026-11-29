# Physical-flow baseline (checkpoint requirements 1, 2 and 4)

This directory holds the scripts for the first physical gate: one Superblue design through DREAMPlace placement, OpenROAD global routing and OpenSTA timing. It also holds the ChipDiffusion checkpoint check. Results go in `results/2026-11-25-physical/`.

| Script | Runs on | Status |
| --- | --- | --- |
| `audit_flow_inputs.py` | any Python 3.8+ | **Ran** on all eight designs from the official archive |
| `bootstrap_userspace.sh` | Linux without sudo or Docker | **Ran** on `aditya-chipdiffusion-gpu` (16 vCPU, 60 GB, T4): micromamba envs `dp` and `or23` |
| `run_baseline.sh` (build, place) | `dp` env | **Ran**: bundled DREAMPlace built; official MaskRegulate eval on superblue1/3/4/5 (E1) |
| `compare_e1.py`, `compare_e7.py` | any Python 3.8+ | **Ran**: `results/2026-11-25-physical/e1/e1_comparison.md` (Table 1, 4/4 within 5%) and `e7/e7_comparison.md` (Table 2, zero-shot on superblue7/10/16/18, 4/4 within 5%) |
| `prepare_openroad_inputs.py`, `flow_superblue.tcl`, `evaluate_placement.sh`, `collect_metrics.py` | `or23` env | **Ran** on superblue4 (10 iterations) for the contest, DREAMPlace-reference and MaskRegulate placements, all `complete` (`results/2026-11-25-physical/superblue4/summary.md`, from `summarize_runs.py`); 50-iteration runs still going |
| `extract_guidance.tcl` (via `evaluate_placement.sh` with `GUIDANCE_OUT`) | `or23` env | **Ran** on the superblue4 reference placement: nets.tsv (802,259 nets), macro_pins.tsv (33,100 pins, 11,832 with negative slack) |
| `regulator_guidance.py`, `make_regulator_ext.py`, `check_guidance.py`, `run_variants.sh`, `summarize_variants.py` | `dp` env | **Running** E2–E4 variants on superblue4 (`variants_sb4.tsv`; all seven placed, routing at 10 iterations) and repeated controls (`variants_sb4_repeat.tsv`) |
| `verify_chipdiffusion_checkpoint.py` | Python 3.10, torch 2.2.1 CPU, PyG 2.4.0 | **Ran** locally: strict load, parameter count matches, trained beats random weights on 3/3 netlists (`chipdiffusion_checkpoint.json`) |

## What the input audit found

`flow_input_audit.json` records the details. These findings hold for all eight designs and limit what any OpenROAD flow can report.

1. **No cut layers or vias in the LEF.** Detailed routing is impossible with these inputs, so the routed metrics are **global-route** wirelength and overflow. `prepare_openroad_inputs.py` adds one cut layer and one default via between adjacent metals. It leaves routing layers, pitches and widths unchanged, so routing capacity stays the same. The script records every inserted object.
2. **Only six routing layers (four on superblue18).** The DEF declares `TRACKS` on metal7–9 (metal5–9 on superblue18). Those layers do not exist in the LEF, so their track lines are dropped and logged. Routing therefore uses metal2–metal6 (metal2–metal4 on superblue18), with metal1 left for pins.
3. **No per-layer RC and no SPEF except superblue18.** Timing uses the ICCAD 2015 wire model from the pinned MaskRegulate DREAMPlace configs: 2.535 Ω/µm and 0.16 fF/µm. In Liberty units (kΩ, fF) that is 0.002535 and 0.16 per µm. It is applied to every layer, and vias are given zero resistance. superblue18's `rc.spef` describes the contest's original placement, not ours, so it is not used.
4. **The DEFs have no `NETS` section.** Connectivity comes from the Verilog. The flow links the Verilog first, then reads the DEF for die, rows, tracks, pins and component locations (`read_def -floorplan_initialize` followed by `read_def -incremental`). It stops if any instance is left unplaced.
5. **The DEFs list pinless obstruction macros (`block_*_0`) that the Verilog lacks** (3,294 on superblue4). OpenROAD would skip them, so `prepare_openroad_inputs.py --verilog` adds them to a copy of the netlist as unconnected instances. They then act as placement and routing blockages.
6. **One IO pin's shape lies entirely outside the die** (`iccad_clk` on superblue4), and the router rejects it (GRT-0209). The script moves such pins by the smallest shift that puts the shape inside, and logs each move.
7. **superblue7 and superblue10 stack IO pins.** Their contest DEFs place 313 and 1,819 IO pins at the same location and layer as an earlier pin. OpenROAD reports each as GRT-0031 and then stops global routing with GRT-0080. `prepare_openroad_inputs.py` nudges each stacked pin along its nearest die edge, by twice its shape (0.38–0.76 µm), to the first free spot inside the die, and logs it under `separated_pins`. superblue4, 16 and 18 have no stacked pins, so their inputs are unchanged. The GRT-0036 "outside die area" warnings, for pins centred on the die edge, appear on every design and do not stop routing.
8. **Liberty and SDC are usable.** Liberty units are ps, fF and kΩ, with Early/Late corners and identical cell sets. Every non-block DEF cell has a Liberty model. The SDC defines one clock (`iccad_clk`, period 5.5–10 ns by design) plus I/O delays and loads.

**MaskRegulate crops the die.** Its `write_def`, and the DREAMPlace runs it drives, keep the original coordinates but cut DIEAREA and ROWs down to the compressed placement canvas. On superblue4 the die becomes 10,452,000 × 5,822,000 instead of 11,336,920 × 6,299,640, with 1,700 of 1,840 rows. That leaves 4,681 of the 6,623 IO pins outside the die, which makes the router stop with GRT-0080. Every component still lies inside the contest die. MaskRegulate's protocol also makes the contest-FIXED cells movable: all of the superblue4 ones move. `evaluate_placement.sh` therefore always passes `--floorplan-def` with the contest DEF, so each placement's COMPONENTS are evaluated in the contest die, rows, tracks and IO pins. Running the contest DEF through the same step changes nothing.

**Fixed settings for every candidate placement:** ideal clocks; no buffering, resizing, CTS or detailed routing; global-route capacity adjustment 0.5 on signal layers; setup timing with the Late Liberty only (both corners declare library `contest`, so OpenSTA rejects loading both; hold is not reported); FastRoute congestion iterations `CONGESTION_ITERATIONS`, either 50 (the OpenROAD default, the full protocol) or 10 (the fast protocol). Each superblue4 iteration takes about 25 min, single-threaded. Past iteration 20, FastRoute starts an extra "hard benchmark" run, so the full protocol takes more than a day per placement. Compare placements only within one protocol. Timing is reported twice: with placement-estimated parasitics and with global-route parasitics. These are academic-flow metrics, not signoff.

## Timing and congestion masks (E2–E4)

The released policy is not retrained. `make_regulator_ext.py` copies the pinned checkout to `macro-regulator-ext` and adds three hooks: the environment hands the actor an extra mask for the macro being placed, and the actor adds it to the mask that filters its actions:

```
wire_coeff * wire + (1 - wire_coeff) * regular + 10 * position + timing_coeff * T + congestion_coeff * C
```

With both coefficients at 0, the hooks follow the upstream path exactly. The `ctrl` variant checks this by DEF hash against E1. MaskRegulate's own wire mask sees only nets that join two of its 512 macros (576 nets on superblue4) and no IO ports, so it cannot see the paths that set WNS. Both new masks therefore come from the full netlist on the regulator's start, the DREAMPlace reference placement, as dumped by `extract_guidance.tcl` after placement STA:

- **T (TimingMask).** For each macro pin, the distance from the pin, with the macro at the candidate position, to the bounding box of the net's other pins (cells, macros, IO ports). It has two variants:
  - *sta:* each pin is weighted by `min(1, slack / WNS)`, and only negative-slack pins count.
  - *unweighted:* each pin is weighted by 1, with no STA. This is the cheap variant.

  Nets with more than 64 pins are skipped.
- **C (CongestionMask).** It starts from RUDY demand of all signal nets, then counts the demand inside the macro footprint that exceeds the capacity left over a macro. Capacity comes from the LEF: 1/pitch summed over signal layers, derated by the 0.5 layer adjustment. Over a macro, only the layers outside the block macros' OBS remain (metal5–6). On superblue4 that is 10.5 µm/µm² in total and 3.5 µm/µm² over a macro. RUDY averages 0.68 of capacity, while measured global-route usage for this placement is 1.20, so RUDY underestimates demand.

Both masks are scaled to [0, 1] for each macro.

The follow-up [absolute-criticality pilot](peak_pilot.md) keeps the original `sta` mode as a control.
Two additional timing modes apply a coefficient after normalization. `sta_peak` uses the macro's
maximum retained pin criticality and `sta_mean` uses their mean across covered macros. The pilot
passes a common reference DEF through `START_DEF` and records its hash in each arm's directory.

```bash
GUIDANCE_OUT=$WORK/guidance/superblue4 bash execution/physical/evaluate_placement.sh superblue4 <reference.def> $WORK/runs/guidance/superblue4
python3 execution/physical/make_regulator_ext.py $WORK/macro-regulator $WORK/macro-regulator-ext
BASELINE_DEF=<E1 MaskRegulate DEF> bash execution/physical/run_variants.sh superblue4 execution/physical/variants_sb4.tsv
SKIP_ROUTE=1 EVAL_JOBS=1 bash execution/physical/run_variants.sh superblue4 execution/physical/variants_sb4_repeat.tsv
python execution/physical/summarize_variants.py <copied runs/variants/superblue4> results/2026-11-25-physical/superblue4
```

**DREAMPlace is not bit-reproducible on CPU.** Each regulator eval first reruns DREAMPlace for its start, and with the same seed that reference varied from 6.41e8 to 7.05e8 HPWL across the eight superblue4 runs. The unmasked `ctrl` DEF differs from E1's (SHA-256 `041114a3…` vs `b2ebc0d5…`), although its HPWL is within 0.05%. `ctrl` is therefore routed like any other variant. The E1 placement and the repeated controls give the unmasked spread that every variant delta is read against.

## Running the first milestone

```bash
# Linux host without sudo/Docker; ~16 GB RAM per concurrent superblue4 job is ample (peak ~9.6 GB in E1, ~5.3 GB in routing)
bash execution/physical/bootstrap_userspace.sh            # micromamba envs dp + or23, pinned checkouts, benchmark zip
export WORK=~/work DREAMPLACE_RUN="micromamba run -n dp" DREAMPLACE_GPU=0
bash execution/physical/run_baseline.sh superblue4 build place     # E1 eval: ~23 min on 16 vCPU (CPU)
CONGESTION_ITERATIONS=10 bash execution/physical/run_baseline.sh superblue4 route collect
cat $WORK/runs/superblue4-baseline/{contest,dreamplace,maskregulate}/metrics.json
```

Use `evaluate_placement.sh <design> <placed.def> <run_dir>` to evaluate any other placed DEF with the same settings. OpenROAD comes from the `or23` env (litex-hub build `bfd0102d7`, July 2023). The default litex-hub build (`f12e2f474`) segfaults in `VerilogReader::makeModuleInst` on these netlists. The flow reads Liberty before LEF, because bfd0102d7 segfaults at the first DFF instance otherwise. `metrics.json` writes missing values as `not_measured`, never zero. Its `complete` field is true only when global route and global-route STA both finished.
