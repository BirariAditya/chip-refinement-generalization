# Macro regulation research checkpoint

**Research folder:** `C:\Users\adity\OneDrive\文件\New project\chip-refinement-research`

**Evaluation source:** slide 13 of [RL_Circuits.pptx](RL_Project_AdityaBirari%20and%20Pratyush%20Mohata/RL_Circuits.pptx) and E1–E7 in [report/main.tex](report/main.tex#L522). The active scope is the four-objective evaluation: wirelength, regularity, timing and congestion. The three-objective proposal in `PROJECT_PROPOSAL.md` is earlier context. The submitted mid-semester ZIP and its extracted files are separate from this research continuation.

**Current deliverables:**
- [Physical evaluation: E1–E4 and E7 on Superblue](results/2026-11-27-physical-evaluation.md)
- [Synthetic evaluation with E1–E7 acceptance checks](results/2026-11-25-evaluation.md)

## Evidence and entry points

| Area | Where to look |
| --- | --- |
| Existing CPU pilot | `execution/results/cpu_pilot/`. Contains 123 models, 3,176 evaluated placements, 35 requested preferences per set, and the archived protocol. Local `.pt` checkpoints are excluded from Git. |
| Timing and congestion ablation | [ablate.py](execution/followup/ablate.py), `results/2026-11-25-ablation/`. Same wirelength-to-regularity ratio across arms, same training budget, separate timing and congestion arms, a joint arm, and a cheaper critical-net arm. Scores every arm using the same raw path and overflow proxies. |
| Preference and baseline comparison | [run.py](execution/followup/run.py), `results/2026-11-25-followup/`. Evaluates frozen weights on eight fresh synthetic designs with two starts each. Compares 35 specialists, conditioned PPO, Chebyshev PPO, one-pass greedy, and simulated annealing under a common objective-call ceiling. |
| Initializer sensitivity | [initializers.py](execution/followup/initializers.py), `results/2026-11-25-initializers/`. Uniform, edge-biased, and a synthetic HPWL warm start evaluated at one shared preference. The HPWL warm start pays for an extra greedy pass. |
| Real held-out component runs | [native_cases.py](execution/followup/native_cases.py), [summary.csv](results/2026-11-25-real/summary.csv) and [verification](results/2026-11-25-real/verification.json). Eight complete passes on all four held-out Superblue designs, including the archived superblue18 run. |

The saved CPU pilot predates revisions to `objectives.py`, `ppo.py` and `run_experiments.py`, so its archived training source hashes differ. The follow-up records both versions and replayed 315 original frozen-policy placements exactly on one archived design/start before running new evaluation. For a new training claim, produce and preserve a fresh protocol and checkpoint set under the current sources.

The real runs on superblue7, 10 and 16 completed both passes before hitting a Git worktree query error during final report assembly. Their endpoint, trace and metric files were already saved. `summarize_native.py` verified and recovered the comparison. The wrapper now obtains source provenance before beginning placement.

## How to reproduce

Run from the repository root. The tested local runtime uses CPython 3.8.20, PyTorch 1.7.1 CPU and NumPy 1.21.2. The system Python outputs a different version. Use the cached runtime below or prepare the legacy dependencies using [execution/requirements.txt](execution/requirements.txt) and [reproduction setup](reproduction/README.md). Use new output directories for reruns.

```powershell
$cache = Join-Path $env:USERPROFILE '.cache/chip-refinement-reproduction'
$python = Join-Path $cache '.venv/Scripts/python.exe'
$pilot = 'execution/results/cpu_pilot'
& $python -m unittest discover -s execution -p test_execution.py -v
& $python execution/followup/ablate.py --output execution/results/rerun-ablation
& $python execution/followup/run.py --pilot $pilot --output execution/results/rerun-preferences
& $python execution/followup/initializers.py --pilot $pilot --output execution/results/rerun-starts
& $python execution/followup/native_cases.py --source (Join-Path $cache 'macro-regulator') --archive (Join-Path $cache 'downloads/iccad2015.ot.zip') --benchmark-root benchmarks/superblue --output execution/results/rerun-native
& $python execution/followup/summarize_native.py --source (Join-Path $cache 'macro-regulator') --results execution/results/rerun-native
& $python execution/followup/plot_results.py --ablation execution/results/rerun-ablation/ablation_summary.json --preferences execution/results/rerun-preferences/summary.json --output execution/results/rerun-evaluation.png
```

If the frozen pilot checkpoints are unavailable, regenerate an equivalent current-source pilot with `execution/run_experiments.py --output <fresh-pilot-directory>`. This trains new checkpoints. AWS, cluster access and external credentials are unnecessary for these CPU experiments. Keep third-party benchmark inputs and checkpoint binaries outside the submission package. The native runner takes the ICCAD 2015 archive and the pinned MaskRegulate checkout described in the reproduction guide.

## Physical-gate progress (25 Nov 2026)

Scripts are in [execution/physical/](execution/physical/README.md) and results in `results/2026-11-25-physical/`.

- **Flow inputs audited (requirement 2).** [flow_input_audit.md](results/2026-11-25-physical/flow_input_audit.md) covers all eight designs, streamed from the official archive. None of the LEFs has cut layers or vias. They define six routing layers (four on superblue18), while the DEFs declare tracks on metal7–9. Only superblue18 has a SPEF, the DEFs have no `NETS` section, and per-layer RC is missing. Detailed routing is therefore impossible with these inputs, so "routed" metrics mean global-route wirelength and overflow. Timing uses the ICCAD 2015 wire model from the pinned DREAMPlace configs: 2.535 Ω/µm and 0.16 fF/µm. `prepare_openroad_inputs.py` adds cut layers and default vias without changing routing capacity, drops tracks on undefined layers, and logs every change. OpenROAD now reads its superblue4 output (see below).
- **ChipDiffusion checkpoint verified (requirement 4, first part).** Large+v2 `large-v2.ckpt` has SHA-256 `6e6c268e…0d739` and its `config.yaml` has `f1f7cf1f…e8f9`. It loads into the upstream model at commit `6973e90e` with `strict=True`, with no missing or unexpected keys and 6,285,058 parameters, matching the count in the config. Sampling ran unguided, unlegalized, with 100 steps on CPU, on 3 fresh upstream v2 netlists capped at 400 vertices. Against identically seeded random weights, the trained weights gave lower HPWL on 3 of 3 netlists (mean 0.88× vs 2.55× the generator's reference placement) and mean legality 0.998 vs 0.627. Those netlists had no ports, so fixed-port preservation is still untested. The Superblue macro adapter and legalizer are not built yet. [Record](results/2026-11-25-physical/chipdiffusion_checkpoint.json).
- **Linux host.** `aditya-chipdiffusion-gpu` (GCP project `aditya-linux-avd-261125`, over IAP as `aditya.birari121@gmail.com`; 16 vCPU, 60 GB RAM, one T4, Ubuntu 24.04, no sudo needed). `bootstrap_userspace.sh` builds two micromamba envs. `dp` has Python 3.8, torch 1.7.1 CPU and the MaskRegulate pins, and the bundled DREAMPlace builds in it. `or23` has OpenROAD `bfd0102d7` from litex-hub. The default litex-hub build segfaults on these netlists. The VM stops on 10 Jan 2027, 11:01 IST, so copy results off before then. The small records (metrics, logs, reports, tables) are under `results/2026-11-25-physical/`. All 33 placed DEFs and the mask guidance were copied on 28 Nov to `C:\Users\adity\chip-refinement-vm-export\placements_and_guidance.tar.xz`: 485 MB, SHA-256 `80a25a2c…83175`, contents listed in `placements_manifest.txt`. It sits outside the repository and OneDrive. The earlier e2-micro `aditya-linux` is too small and is no longer used.
- **E1 reproduced (requirement 1).** The official `main.py --eval_policy=True --n_dmp_eval=3` run used the released `pretrained_model.pkl`, seed 3, on CPU. Wall time was 23–47 min per design, with a peak RSS of 9.6 GB. MaskRegulate global HPWL and regularity are within 5% of Table 1 of arXiv 2412.07167 v1 on all four designs: HPWL −2.0% to +2.3%, regularity −0.9% to +0.2%. The DREAMPlace reference column is within 5% on three designs. superblue1's reference HPWL is −5.03%, just outside the band but inside the paper's ±0.84 standard deviation. All of this is one seed against the paper's 5-seed means. [Table](results/2026-11-25-physical/e1/e1_comparison.md).
- **Physical flow runs (requirement 2).** OpenROAD reads all three superblue4 placements (contest, DREAMPlace reference, MaskRegulate), with 795,645 instances, 802,513 nets and 0 unplaced. Three input fixes were needed, each applied identically to every placement and logged:
  - 3,294 DEF-only obstruction macros are added to the netlist copy.
  - The off-die `iccad_clk` pin is moved inside.
  - MaskRegulate's cropped die is put back into the contest floorplan. Its DEFs keep the original coordinates but shrink DIEAREA to the placement canvas, which strands 4,681 of the 6,623 IO pins.

  Placement-parasitics setup timing (Late corner, ideal clocks):

  | Placement | WNS | TNS | Violating endpoints |
  |---|---|---|---|
  | Contest | −6.76 ns | −8.44 µs | 3,707 |
  | DREAMPlace | −39.1 ns | −97.7 µs | 15,344 |
  | MaskRegulate | −43.8 ns | −82.8 µs | 8,678 |

  Global routing is slow: about 25 min per FastRoute congestion iteration, single-threaded. Two fixed protocols therefore run in parallel: 10 iterations (fast) and the default 50 (full).
- **First milestone met under the fast protocol (26 Nov 2026).** All three superblue4 placements went through placement, global routing and setup timing, and each `metrics.json` is marked `complete`. Settings: 10 congestion iterations, layer adjustment 0.5 on metal2–6, Late corner, ideal clocks, no buffering. [Records](results/2026-11-25-physical/superblue4/summary.md).

  | Placement | Routed WL | Overflow (all / signal layers) | WNS place → GR | TNS place → GR | Violating endpoints place → GR | OpenROAD wall |
  |---|---|---|---|---|---|---|
  | Contest | 98.4 m | 2.24 M / 1.92 M | −6.76 → −9.65 ns | −8.44 → −11.37 µs | 3,707 → 4,210 | 2.4 h |
  | DREAMPlace reference | 174.8 m | 17.90 M / 15.35 M | −39.12 → −35.62 ns | −97.70 → −49.39 µs | 15,344 → 9,652 | 5.3 h |
  | MaskRegulate | 105.2 m | 3.47 M / 3.20 M | −43.83 → −58.90 ns | −82.79 → −75.25 µs | 8,678 → 8,345 | 3.3 h |

  What the table shows:
  - **Wirelength and overflow follow the E1 ordering.** Against the DREAMPlace reference, MaskRegulate cuts routed wirelength by 40% and signal-layer overflow by 79%. The routed-WL ratio, 0.60, matches the global-HPWL ratio, 0.61.
  - **Timing is mixed.** At the global-route stage, MaskRegulate has 14% fewer violating endpoints than the reference, but worse WNS (−58.9 vs −35.6 ns) and worse TNS (−75.3 vs −49.4 µs). At the placement stage its TNS is better.
  - **I/O paths decide WNS.** The worst paths run between I/O ports and registers. MaskRegulate's protocol packs every cell into the cropped lower-left canvas, while the I/O pins stay on the full die edge, and nothing buffers those long wires.
  - **The contest placement is far better on timing.** It is the timing-optimized contest start, and its cells were never moved.

  Caveats:
  - All results are global-route only, not signoff.
  - Overflow on metal1 is pin-access demand on a layer with no signal capacity.

  **The full protocol could not be run.** The 50-iteration MaskRegulate route crashed after 22 h. It hit a `std::vector` assertion in FastRoute's "extra run for hard benchmark" in OpenROAD `bfd0102d7`. The contest run at 50 iterations was stopped after 67 h. All routed comparisons therefore use the 10-iteration protocol, and whether it ranks placements the same way as the full protocol is untested.

## Physical E2–E4 and E7 (26–29 Nov 2026)

Write-up: [2026-11-27-physical-evaluation.md](results/2026-11-27-physical-evaluation.md). Slides: the "Macro Regulation: Physical Evaluation" deck (claude.ai artifact `3GRuNvzSjeFXUwXFHstCVC`).

- **E2–E4 on superblue4.** The released policy was not retrained. Inference-time timing (T) and congestion (C) masks were added to its action filter. Seven variants were each placed once, then global-routed and timed at 10 iterations. [Table](results/2026-11-25-physical/variants/superblue4/variants.md)
  - **Timing mask, λt = 2 (t2):** signal overflow −27%, routed WL −2.3% in the first run. The repeat gave −7.5% and −1.5%. Both runs are below all four unmasked runs in WL and overflow. Timing is inside noise.
  - **Congestion mask, λc = 0.5 (c05):** the first run was better than the control on all four routed metrics. The repeat reversed (+2.4% WL, +12.7% overflow). A λc sweep (0.25, 1) found no reliable gain.
  - **Congestion mask, λc = 2 (c2):** overflow +27%. RUDY, the congestion estimate behind the mask, underestimates measured routing demand.
  - **Both masks, 0.5 each:** worse than either mask alone.
  - **Noise:** DREAMPlace on CPU is not bit-reproducible. Four unmasked runs, all routed, span GP HPWL 4.012–4.084e8, routed WL 104.3–106.9 m, overflow 3.17–3.28 M, WNS −58.9 to −30.9 ns and TNS −78.4 to −65.0 µs.
- **E7 zero-shot.** The released policy is within 5% of Table 2 on HPWL and regularity on all four test chips (superblue7/10/16/18). [Table](results/2026-11-25-physical/e7/e7_comparison.md)
- **E7 with frozen masks.** t2 was chosen on superblue4 by [a rule fixed before any test-chip result](execution/physical/e7_selection_rule.md).
  - t2 changes HPWL by −4.8% (superblue7), −1.4% (superblue10), −0.5% (superblue16) and +0.3% (superblue18). [Table](results/2026-11-25-physical/e7/e7_masked.md)
  - **superblue18 routed:** WL −0.3% and overflow unchanged. WNS is 3.1 ns worse and TNS 0.6 µs worse. Violating endpoints fall from 1,449 to 1,023.
  - **superblue16 routed:** WL +2.3%, overflow −0.7%, WNS 5.4 ns better. TNS is 28.6 µs worse (−56.9 to −85.4 µs), with 10% more violating endpoints. The superblue4 routed gains do not carry over to the routed test chips.
  - **superblue10 routed:** WL −4.3%, overflow −6.1%, but WNS −77.4 → −182.9 ns and TNS −176 → −282 µs. superblue10 first needed 1,819 stacked IO pins separated (GRT-0080; README audit finding 7). superblue7 is not routed.
  - **c05 (runner-up) routed on superblue16 and superblue18:** the same pattern as t2 (WL +2.1% and +0.5%, overflow unchanged, TNS 14.1 and 0.8 µs worse). On superblue10, c05 raised HPWL by 7.2%; routed, WL +3.2%, overflow +20.9%, WNS +3.6 ns, TNS 20.5 µs worse.
  - Follow-up runs (29 Nov, after selection) are in the write-up's last section.
- **Training-chip timing pilots (29 Nov).** [Tables](results/2026-11-29-training-runs/summary.md)
  - Choosing among the regulator's three cell placements by timing changed TNS by at most 0.06 µs. Those placements share the same macros, yet differ by up to 14 ns of WNS.
  - Moving 123–393 critical inverters per start changed TNS by −0.9% to +1.8%.
  - A third t2 run (paired pilot, fixed start) was again below the unmasked range in WL and overflow.
  - The per-macro peak-criticality arm gave the lowest routed WL (101.7 m) but the worst timing: WNS −65.2 ns and TNS −83.3 µs, outside the unmasked range.

## Follow-up on absolute timing criticality (29 Nov 2026)

A [three-arm superblue4 pilot](execution/physical/peak_pilot.md) is running in
`~/work/peak-pilot-r1` on the prepared Linux VM. It replays the same E1 reference DEF in all arms.
The original timing mask discards any common scale factor on a macro's pin weights. The new arm
restores its peak criticality. A uniform control isolates the effect of lowering the mean weight.
The [input statistics](results/2026-11-29-timing-pilot/superblue4_guidance.json) cover 365 macros
and 10,938 pin terms. The primary comparison is global-route TNS against both controls.
The [native mask check](results/2026-11-29-timing-pilot/peak_mask_check.json) evaluated all 512
macros and produced nonzero timing guidance on 365. This verifies the implementation on real
Superblue4 inputs. The three prospective routes supply the performance comparison.

The [path audit](results/2026-11-29-timing-pilot/unmasked_worst_paths.tsv) matches each of the four
unmasked routes to the timing report entry with its measured WNS. Three paths start at an input port
and one starts at a register. The discussion in the paper reflects this distinction.

## Requirements for the final evaluation

1. Build the pinned, full MaskRegulate/DREAMPlace backend in a compatible Linux environment. Use its original starts and run E1 on superblue1/3/4/5 with a recorded configuration and reference numbers. Validate global HPWL and regularity against the report's within-5% target. The local upstream entry point fails at `DREAMPlace.dreamplace.Placer`; the earlier Windows configure log shows missing Boost, and this session found no usable Docker or WSL runtime.
2. Get a compatible physical flow using OpenROAD/OpenSTA or a licensed Innovus installation. Confirm each design's technology LEF and layer capacities, design LEF/DEF, Verilog netlist, Liberty corners, SDC constraints, and RC data at the chosen evaluation stage. Run one routed and timed baseline end to end before integrating rewards. Record routed wirelength, overflow, WNS, TNS and violating paths under consistent settings. The archived benchmark provides some of these inputs and their flow compatibility still needs checking.
3. Integrate the timing and congestion masks into the native regulator. Derive path or critical-net weights from STA and calibrate demand against real routing capacity. Compare reward variants on identical legal starts. Preserve native pass semantics and independently check exported endpoint constraints. The current reward experiment runs only in the synthetic six-macro environment.
4. Authenticate and load the ChipDiffusion checkpoint, resolve macro/pin identity and coordinate conversion, legalize its outputs, and compare it with real DREAMPlace and seeded random starts through the same frozen regulator. Include initializer time and repair in the total cost. Add deck baselines AutoDMP and MaskPlace where the task and data are compatible, with ISPD 2005 as a separate benchmark when supported.
5. Train the extensions on the declared training designs. Freeze policy selection, seeds, weights, reference, data splits and total budgets before evaluating superblue7/10/16/18. Report per-chip outcomes, online runtime, training cost, legality and paired differences. Candidate budget is counted in the synthetic experiment and real deployment also needs a wall-time comparison.
6. Package source, pinned dependencies and run commands, checkpoint/data identifiers, validated results tables, representative layout/learning plots, report and slides. Distinguish component-only HPWL, synthetic proxy metrics and routed physical metrics. Preserve negative results and failures.

The first physical gate is one successful end-to-end baseline with captured global placement, routing and timing outputs. University or lab access to a prepared Linux EDA environment would unblock this. GPU access is useful for native training once the backend and smoke run work.
