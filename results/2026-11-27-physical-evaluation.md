# Physical evaluation: MaskRegulate reproduction, timing and congestion masks, unseen chips

This report covers the physical part of slide 13 (E1–E4, E7), run 25–29 Nov 2026 on `aditya-chipdiffusion-gpu`. That machine has 16 vCPU and 60 GB RAM, and everything ran on CPU. The scripts are in [execution/physical/](../execution/physical/README.md) and the records are in [2026-11-25-physical/](2026-11-25-physical/). The synthetic E2–E6 study is in [2026-11-25-evaluation.md](2026-11-25-evaluation.md). Physical E5 and E6 were out of scope for the three-day window.

## Setup

- **Placement.** MaskRegulate (lamda-bbo/macro-regulator @ `fe475473`), with its bundled DREAMPlace and the released `policy/pretrained_model.pkl`, trained on superblue1/3/4/5. Each run uses `main.py --eval_policy=True --n_dmp_eval=3 --seed=3` on CPU. The policy is never retrained.
- **Routing and timing.** OpenROAD `bfd0102d7` (litex-hub), with FastRoute global routing and OpenSTA setup timing on the Late Liberty corner. Clocks are ideal, and there is no buffering, resizing or CTS. Wire RC is the ICCAD 2015 model, 2.535 Ω/µm and 0.16 fF/µm.
- **Fixed protocol (fast).** 10 FastRoute congestion iterations and a layer adjustment of 0.5 on metal2–6. Every placement is evaluated in the contest floorplan (die, rows, tracks and IO pins).
  - The ICCAD 2015 LEFs have no cut layers, so detailed routing is impossible. "Routed" therefore means global-route wirelength and overflow, and timing uses global-route parasitics.
  - These are academic-flow numbers, not signoff.
- **Input fixes.** These are applied identically to every placement and logged per run:
  - cut layers and default vias are added;
  - tracks on layers missing from the LEF are dropped;
  - 3,294 DEF-only obstruction macros are added to the netlist;
  - the off-die `iccad_clk` pin is moved inside the die;
  - MaskRegulate's cropped DIEAREA and rows are put back to the contest floorplan.

## E1. Reproduction (Table 1 of arXiv 2412.07167 v1)

MaskRegulate global HPWL and regularity are within 5% of Table 1 on all four training chips. HPWL is off by −2.0% to +2.3%, and regularity by −0.9% to +0.2%. The DREAMPlace reference column is within 5% on three chips. On superblue1 the reference HPWL is −5.0%, which is inside the paper's ±0.84 standard deviation. All of this is one seed against the paper's 5-seed means. [Table](2026-11-25-physical/e1/e1_comparison.md)

| Design | MaskRegulate HPWL ×1e8 | Paper | Regularity ×1e6 | Paper |
|---|---:|---:|---:|---:|
| superblue1 | 5.90 | 5.77 | 3.315 | 3.31 |
| superblue3 | 7.04 | 7.05 | 3.508 | 3.54 |
| superblue4 | 4.07 | 4.15 | 2.170 | 2.18 |
| superblue5 | 7.07 | 6.94 | 4.239 | 4.23 |

## First milestone: superblue4 through placement, global routing and timing

All three placements finished. Each `metrics.json` is marked `complete`. [Table](2026-11-25-physical/superblue4/summary.md)

| Placement | Routed WL | Signal-layer overflow | WNS place → GR | TNS place → GR | Violating endpoints (GR) |
|---|---:|---:|---:|---:|---:|
| Contest | 98.4 m | 1.92 M | −6.76 → −9.65 ns | −8.44 → −11.37 µs | 4,210 |
| DREAMPlace reference | 174.8 m | 15.35 M | −39.12 → −35.62 ns | −97.70 → −49.39 µs | 9,652 |
| MaskRegulate | 105.2 m | 3.20 M | −43.83 → −58.90 ns | −82.79 → −75.25 µs | 8,345 |

- **Wirelength and congestion follow MaskRegulate's proxy gains.** Against the DREAMPlace reference, routed wirelength is 40% lower and signal-layer overflow 79% lower.
- **Timing does not follow them.** At the global-route stage, MaskRegulate's WNS and TNS are worse than the reference's.
- **Neither placement reaches the contest's timing.** That placement is the timing-optimized contest start, whose cells were never moved.
- **I/O paths set WNS.** The worst paths run between I/O ports and registers. MaskRegulate's wire mask sees only the 576 nets that join two of its 512 macros, and no ports.

That timing gap motivates the masks in E2–E4.

## E2–E4. Inference-time timing and congestion masks

**Method.** The released policy is unchanged. At inference time, two masks are added to the mask that MaskRegulate's actor uses to filter its actions:

```
wire_coeff * wire + (1 - wire_coeff) * regular + 10 * position + λt * T + λc * C
```

Both masks are built from the full netlist of the regulator's DREAMPlace start, which `extract_guidance.tcl` dumps after placement STA.

- **T (TimingMask)** is the distance from each macro pin to the bounding box of its net's other pins, including IO ports.
  - In the *sta* mode, each pin is weighted by `min(1, slack/WNS)`, and only negative-slack pins count.
  - In the *unweighted* mode, every pin has weight 1 and no STA is needed.
- **C (CongestionMask)** is RUDY demand inside the macro footprint above the routing capacity left over a macro. That capacity comes from the LEF pitches and the OBS layers.

[Method details](../execution/physical/README.md#timing-and-congestion-masks-e2e4) · [Code](../execution/physical/regulator_guidance.py)

**Superblue4, fast protocol, one run per variant.** Changes are against `ctrl`, the run with both coefficients at 0. WNS and TNS changes are signed, so positive means less negative and better. [Full table](2026-11-25-physical/variants/superblue4/variants.md)

| Variant | λt | λc | GP HPWL | Regularity ×1e6 | Routed WL | Signal overflow | GR WNS | GR TNS | GR violating endpoints |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ctrl | 0 | 0 | 4.067e8 | 2.166 | 105.1 m | 3.28 M | −53.79 ns | −78.42 µs | 9,067 |
| E1 run (unmasked) | 0 | 0 | −0.0% | 2.170 | +0.1% | −2.3% | −5.11 | +3.16 | 8,345 |
| t05 (sta) | 0.5 | 0 | −2.8% | 2.166 | −2.4% | −7.3% | −19.40 | −1.00 | 8,167 |
| tu05 (unweighted) | 0.5 | 0 | −1.8% | 2.196 | +0.2% | −6.9% | −1.57 | +6.84 | 8,275 |
| t2 (sta) | 2 | 0 | −4.9% | 2.200 | −2.3% | **−27.1%** | +11.74 | +1.25 | 8,171 |
| c05 | 0 | 0.5 | −2.4% | 2.165 | −2.1% | −7.5% | **+15.98** | +8.52 | 8,043 |
| c2 | 0 | 2 | +6.3% | 2.180 | +6.7% | +27.0% | +2.09 | **+16.12** | **7,841** |
| t05c05 | 0.5 | 0.5 | +3.3% | 2.186 | +4.4% | +9.4% | −22.94 | −10.84 | 8,577 |

**Noise.** DREAMPlace on CPU is not bit-reproducible. Its start HPWL was 6.40–7.06e8 in all superblue4 runs but one (c1, 11.78e8). Four unmasked runs (ctrl, ctrl_r2, ctrl_r3 and the E1 run) were placed and routed. They span:

- GP HPWL 4.012–4.084e8 (1.8%);
- routed WL 104.3–106.9 m (2.5%);
- signal overflow 3.17–3.28 M (3.3%);
- WNS −58.90 to −30.89 ns (28.0 ns);
- TNS −78.42 to −65.00 µs (13.4 µs).

Changes inside those ranges are not evidence. The timing range is wide: in the table, only c2's TNS falls outside it in the better direction, by 2.7 µs. The table shows each variant's first run. The repeats are in the [follow-up](#follow-up-tests-after-selection-29-nov).

- **E2: the timing mask cuts wirelength and congestion, not timing.**
  - At λt = 2, signal-layer overflow falls 27%, and both GP HPWL and routed WL fall.
  - A repeat run gave the same direction with a smaller effect: overflow fell 7.5%.
  - Both t2 runs are below all four unmasked runs in routed WL and overflow.
  - Both t2 runs have WNS and TNS inside the unmasked range.
  - At λt = 0.5, WNS is 19 ns worse, which is also inside the unmasked range.
  - The STA weighting gives no consistent advantage over the cheap unweighted variant: tu05 has better TNS and t05 has better wirelength.
  - The likely mechanism is coverage. The mask adds the nets and IO ports that MaskRegulate's 576-net wire mask leaves out, so it acts mainly as a fuller wirelength term.
  - The worst paths are IO-to-register paths. Moving macros, without buffering, cannot fix them.
- **E3: a mild congestion mask helps, a strong one backfires.**
  - At λc = 0.5, the first run gave routed WL −2.1% and signal overflow −7.5%.
  - The repeat went the other way, +2.4% WL and +12.7% overflow, so λc = 0.5 is not a reliable gain.
  - Its slack changes are inside the unmasked range.
  - At λc = 2, overflow rises 27% and HPWL 6%, both well outside the unmasked range.
  - Its TNS is just outside the range in the better direction, −62.3 against −65.0 µs.
  - RUDY puts mean demand at 0.68 of capacity, while global routing measures 1.20. The congestion estimate is therefore miscalibrated, and a strong weight pushes macros on the wrong evidence.
- **E4: the two masks conflict when combined.** t05c05 is worse than `ctrl` on all four routed metrics. Its WL, overflow and TNS are outside the unmasked range. It is also worse than either mask alone at the same strength. Adding both masks narrows the actor's allowed actions so far that the wire and regularity terms lose control. The paired settings do not show a single trade-off curve: each mask alone gives a different mix of gains.
- **Regularity is nearly unchanged.** It rises by at most 1.6% (2.200 vs 2.166), and that worst case is within the unmasked spread of 2.166–2.189.

**Selecting the E7 setting.** The [rule](../execution/physical/e7_selection_rule.md) was fixed before any masked test-chip result. It picks the candidate with the lowest mean relative change in routed WL, signal overflow and GR TNS. The scores were t2 −10.3%, c05 −6.8% and t05 −2.8%. **t2 was selected.** The three other unmasked runs score −2.1% to −5.4% against `ctrl` on the same rule, so t05's score is inside noise.

**Full protocol.** The 50-iteration MaskRegulate route crashed after 22 h, with an assertion in FastRoute's "extra run for hard benchmark" in OpenROAD `bfd0102d7`. The contest-placement run at 50 iterations was stopped after 67 h. So every routed comparison in this report uses the 10-iteration protocol, and whether the ranking holds at 50 iterations is untested.

## E7. Unseen chips

### Zero-shot, unchanged policy (Table 2)

The released policy has never seen these chips. Its HPWL and regularity are within 5% of Table 2 on all four. [Table](2026-11-25-physical/e7/e7_comparison.md)

| Design | HPWL ×1e8 | Paper | Regularity ×1e6 | Paper | DREAMPlace start HPWL | Change from start |
|---|---:|---:|---:|---:|---:|---:|
| superblue7 | 7.99 | 7.99 ± 0.06 | 3.042 | 3.04 | 23.00 | −65.2% |
| superblue10 | 11.11 | 11.55 ± 0.27 | 3.255 | 3.25 | 12.20 | −9.0% |
| superblue16 | 5.07 | 5.16 ± 0.05 | 1.884 | 1.87 | 9.39 | −46.0% |
| superblue18 | 3.02 | 3.04 ± 0.02 | 1.546 | 1.54 | 4.30 | −29.8% |

Each eval took 1.2–1.7 h, with a peak RSS of 6.2 GB (superblue18) to 15.0 GB (superblue7).

### With frozen masks

The setting was chosen on superblue4 only, by the [selection rule](../execution/physical/e7_selection_rule.md), which picked t2 (λt = 2, sta). Each test chip's timing and congestion inputs were extracted from that chip's own E7 DREAMPlace start. Extraction took 4–10 min per chip. Changes below are against the zero-shot run on the same chip, one run each. [Table](2026-11-25-physical/e7/e7_masked.md)

| Design | Zero-shot HPWL ×1e8 | t2 HPWL / regularity | c05 | t05 |
|---|---:|---:|---:|---:|
| superblue7 | 7.995 | **−4.8%** / −0.4% | not run | not run |
| superblue10 | 11.108 | −1.4% / −0.1% | not run | not run |
| superblue16 | 5.070 | −0.5% / +2.0% | +0.5% / −0.8% | +1.3% / −0.5% |
| superblue18 | 3.017 | +0.3% / −0.4% | +0.2% / −0.2% | +1.2% / −0.3% |

- **The selected setting does no harm to HPWL and helps on the largest chip.** t2 changes HPWL by −4.8% to +0.3%. Only superblue7's change exceeds the 1.8% unmasked spread measured on superblue4.
- **On the two small chips, t05 has the highest HPWL of the three candidates** (+1.2% and +1.3%). The differences among t2, c05 and t05 there are within the superblue4 noise.
- **Regularity moves little.** The largest change is +2.0%, on superblue16.

**Routed check.** Each test chip's zero-shot and t2 placements go through the same 10-iteration route and timing.

| Design | Placement | Routed WL | Signal overflow | GR WNS | GR TNS | GR violating endpoints |
|---|---|---:|---:|---:|---:|---:|
| superblue18 | zero-shot | 79.8 m | 7,467,126 | −7.17 ns | −2.31 µs | 1,449 |
| superblue18 | t2 | 79.5 m (−0.3%) | 7,463,842 (−0.0%) | −10.22 ns (−3.05) | −2.86 µs (−0.55) | 1,023 (−29%) |
| superblue16 | zero-shot | 127.7 m | 6,178,002 | −43.68 ns | −56.85 µs | 14,085 |
| superblue16 | t2 | 130.6 m (+2.3%) | 6,135,938 (−0.7%) | −38.28 ns (+5.40) | −85.42 µs (−28.57) | 15,442 (+10%) |

| superblue10 | zero-shot | 278.7 m | 13,285,114 | −77.37 ns | −175.96 µs | 12,598 |
| superblue10 | t2 | 266.8 m (−4.3%) | 12,477,105 (−6.1%) | −182.91 ns (−105.55) | −281.94 µs (−105.98) | 13,106 (+4%) |

- **The superblue4 gains carry over only on superblue10, and only for wirelength and congestion.**
  - On superblue10, t2 cuts routed WL by 4.3% and signal overflow by 6.1%. Both changes exceed the superblue4 unmasked spread.
  - Timing on superblue10 is much worse: WNS drops by 105.6 ns and TNS by 106 µs. Both are several times the superblue4 spread.
  - On superblue16 and superblue18, overflow changes by less than 1%, and TNS is no better.
- **On superblue16, t2 makes TNS 50% worse** (−56.9 to −85.4 µs), with 10% more violating endpoints and 2.3% more routed wirelength.
  - This happens even though its HPWL is 0.5% lower.
  - WNS improves by 5.4 ns, well inside the superblue4 noise.
  - The TNS change of 28.6 µs is about twice the superblue4 spread of 13.4 µs.
- **superblue18 shows no routed benefit from t2 apart from fewer violating endpoints.**
  - Wirelength and overflow are unchanged, matching the +0.3% HPWL change.
  - WNS and TNS are slightly worse, but within the spread of the four unmasked superblue4 runs (28.0 ns and 13.4 µs). That spread was measured on a different chip, so it is only a guide here.
  - Violating endpoints fall from 1,449 to 1,023.
- **superblue18 has only four routing layers** (metal1–4). Its signal overflow is 2.3× superblue4's at about three-quarters of the routed wirelength, so congestion there is set by layer capacity more than by macro positions.
- Each superblue18 route took 2.3–2.4 h, with a peak of 6.8 GB. Each superblue16 route took 4.1–4.4 h, with a peak of 9.0 GB. Each superblue10 route took 10.8–13.5 h, with a peak of 17.9 GB.
- **The superblue10 routes needed an input fix.** Its contest DEF stacks 1,819 IO pins at identical locations, so global routing failed (GRT-0080) until those pins were separated. See audit finding 7 in the [README](../execution/physical/README.md#what-the-input-audit-found).

## Follow-up tests after selection (29 Nov)

These runs were added after t2 had been selected and its test-chip results were known, so they do not affect the selection. They test two things:

- how robust the superblue4 effects are;
- whether a congestion setting transfers better than t2.

Every superblue4 run here went through the same 10-iteration route. [Full superblue4 table](2026-11-25-physical/variants/superblue4/variants.md) · [Test-chip table](2026-11-25-physical/e7/e7_masked.md)

**Repeats and a congestion sweep on superblue4.** The unmasked range comes from four runs. Bold values are outside that range in the better direction.

| Setting | Runs | Routed WL (m) | Signal overflow (M) | GR WNS (ns) | GR TNS (µs) |
|---|---:|---|---|---|---|
| Unmasked | 4 | 104.3–106.9 | 3.17–3.28 | −58.90 to −30.89 | −78.42 to −65.00 |
| t2 (λt = 2) | 2 | **102.7, 103.5** | **2.39, 3.03** | −42.05, −42.25 | −77.17, −67.27 |
| c05 (λc = 0.5) | 2 | **102.9**, 107.6 | **3.03**, 3.69 | −37.81, −36.15 | −69.90, **−63.23** |
| c025 (λc = 0.25) | 1 | 106.9 | 3.25 | −41.00 | −72.68 |
| c1 (λc = 1) | 1 | 105.0 | **3.05** | −43.06 | −73.65 |
| c2 (λc = 2) | 1 | 112.2 | 4.16 | −51.71 | **−62.30** |

- **t2's wirelength and congestion gain holds up on a repeat.**
  - Both runs are below every unmasked run in routed WL and overflow.
  - Against the unmasked mean, the two-run mean is −2.2% WL and −16.0% overflow.
  - The first run's −27% overflow was the luckier draw.
- **t2 does not change timing.** Both runs have WNS and TNS inside the unmasked range.
- **c05 is not reliable.**
  - Its repeat had higher WL and overflow than any unmasked run.
  - Averaged over its two runs, it leaves WL unchanged (−0.1%) and raises overflow by 4.2%.
- **The congestion weight has no clear optimum.**
  - λc = 0.25 is inside noise.
  - λc = 1 lowers overflow without changing WL.
  - λc = 2 is worse on both.
  - With one run per setting, this sweep cannot locate a best λc.
- **No masked superblue4 run improves timing clearly beyond noise.** The two TNS values outside the unmasked range (c05's repeat and c2) are outside it by 2–3 µs.
  - Both come from runs whose wirelength and overflow are worse than every unmasked run.

**c05 on the test chips.** c05 was the runner-up under the selection rule. It was routed on superblue10, superblue16 and superblue18 to see whether a congestion mask transfers better than t2. Changes are against the zero-shot run.

| Design | Routed WL | Signal overflow | GR WNS | GR TNS | GR violating endpoints |
|---|---|---|---|---|---|
| superblue10 | 287.7 m (+3.2%) | 16,066,471 (+20.9%) | −73.79 ns (+3.58) | −196.47 µs (−20.51) | 11,753 (−6.7%) |
| superblue16 | 130.3 m (+2.1%) | 6,166,920 (−0.2%) | −36.96 ns (+6.72) | −70.95 µs (−14.11) | 14,573 (+3.5%) |
| superblue18 | 80.2 m (+0.5%) | 7,468,211 (+0.0%) | −10.28 ns (−3.11) | −3.08 µs (−0.78) | 1,451 (+0.1%) |

On superblue10, c05 raised HPWL by 7.2%, from 11.11 to 11.91e8. That run's DREAMPlace start was 17.3e8, against 12.2e8 for the zero-shot run and 16.9e8 for t2, so part of the loss may come from the start. Its route took 13.5 h.

- **c05 transfers no better than t2.** On superblue16 and superblue18 it shows the same pattern as t2:
  - slightly higher wirelength;
  - unchanged overflow;
  - no better TNS.
- **On superblue10, c05 is worse than t2 on wirelength and congestion** (+3.2% WL and +20.9% overflow, against t2's −4.3% and −6.1%).
  - Its WNS is 3.6 ns better than zero-shot, but TNS is 20.5 µs worse.
  - It avoids t2's 106 ns WNS loss on that chip.
- **Both masks make TNS worse on superblue10 and superblue16.** On superblue16 the losses are 14 and 29 µs. The zero-shot run is a single sample, so part of that gap may be a favourable zero-shot draw.

**What the extra tests add.** There is no breakthrough.

- **What survived a repeat.** The λt = 2 timing mask lowers routed wirelength and overflow on superblue4, the chip it was tuned on, and also on superblue10.
- **What it does not do.** It does not improve timing on any chip.
- **The likely reason** is the one given in E2. The mask adds the IO and multi-pin nets that MaskRegulate's wire mask leaves out, so it acts as a fuller wirelength term. Moving macros without buffering cannot fix the IO-to-register paths that set WNS.

## Training-chip timing pilots (29 Nov)

Three pilots ask where timing can still be recovered once the macros are placed. They use training chips only. Slack is from placement-stage STA unless marked routed; two repeated STA runs on one placement gave identical results. [Tables](2026-11-29-training-runs/summary.md) · [Code](../execution/physical/summarize_training_pilots.py)

- **Choosing among the regulator's own cell placements.** MaskRegulate keeps the lowest-HPWL of three DREAMPlace cell placements of the same macro layout.
  - With identical macros, the three differ by 1.0–14.1 ns in WNS and 0.2–3.0 µs in TNS, while HPWL differs by under 0.2%.
  - The selection rule picked the best-TNS candidate that loses no WNS and stays within 0.5% HPWL. It changed TNS by at most 0.06 µs.
  - On superblue5 it recovered 9.8 ns of WNS for 0.16% more HPWL.
  - Cell placement alone therefore moves WNS by up to 14 ns at fixed macros.
- **Rebalancing critical inverters.** Single-input inverters on violating paths were moved into free legal sites near the balance point of their two wires.
  - 123–393 inverters moved per start, and a site check found no overlaps.
  - TNS changed by −0.9% to +1.8% and WNS by at most 3 ns. The Elmore-delay variant was never worse than −0.5%.
- **Absolute criticality in the timing mask.** The original mask normalizes each macro's timing score to [0, 1], which discards how critical the macro is. A paired pilot on one fixed superblue4 start compares three arms: λt = 2, a uniform λt = 0.83 (twice the mean peak criticality), and twice each macro's own peak criticality.
  - **λt = 2:** routed WL 102.8 m and overflow 3.12 M, both below every unmasked run. This is t2's third such run. WNS −44.1 ns and TNS −65.0 µs, both inside the unmasked range.
  - **Uniform λt = 0.83:** routed WL 102.5 m and overflow 2.94 M, also below the unmasked range. WNS −55.5 ns and TNS −76.9 µs, both inside it.
  - **Per-macro peak arm:** the lowest routed WL of the three (101.7 m, overflow 2.91 M), but the worst timing. WNS −65.2 ns and TNS −83.3 µs are both outside the unmasked range in the worse direction. Keeping absolute criticality did not help timing.

Across t2's three runs, the means against the unmasked mean are −2.3% routed WL and −12% overflow. Neither cheap lever after macro placement comes near the 64 µs TNS gap between MaskRegulate and the contest placement.
