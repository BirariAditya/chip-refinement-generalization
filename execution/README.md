# Execution of the supplied mid-semester report

This directory contains new implementation and measured CPU experiments for the report supplied on 18 October 2026. The supplied PDF and PPTX remain unchanged. This work uses that report's four-objective plan, rather than replacing it with the repository's earlier three-objective proposal.

**Start with [measured results](results/cpu_pilot/RESULTS.md)** and [machine-readable E1-E7 status](execution_status.json). The industrial experiments remain incomplete. The user confirmed that no separate Linux/NVIDIA machine or configured EDA environment is available.

## What is implemented and executed

- Rectangle-aware HPWL and regularity objectives.
- Path-based timing cost `sum(max(0, delay - 0.95 * clock))`, where each path sums `a*l + b*l*l` over its edges plus fixed cell delay. Path movement accounts for every incident path edge. All units and paths in the CPU pilot are synthetic.
- An alternative critical-net weighted wirelength objective. Criticality is frozen from the start of each episode and refreshed at the next reset. Evaluation always uses the common path-based timing cost, so the two methods' reported timing columns remain comparable.
- Bin-average RUDY demand and capacity reduced by macro/fixed-obstacle coverage. Overflow sums positive demand-minus-capacity over bins. Candidate masks recompute both demand and blockage. This is exact for the declared discretized surrogate, without claiming physical routing accuracy.
- Five mask channels: legality, HPWL improvement, regularity improvement, timing improvement, and overflow improvement. The objectives with zero preference weight have zero feature channels in that episode.
- A compact convolutional actor/critic with FiLM preference conditioning, legal action masking, clipped PPO, GAE, gradient clipping and saved checkpoints. One largest-first pass moves each macro once.
- Dense, fixed-start-normalized four-term rewards. Gamma is one, so undiscounted reward telescopes to final weighted improvement. Denominators use the fixed start with floors `[1, 1, 0.1, 0.1]` throughout the episode.
- Terminal-only weighted Chebyshev reward against zero ideal. This variant does not add a dense weighted-sum reward. It is trained separately from the weighted-sum variant.
- A 35-point four-dimensional simplex lattice with all four objective extremes. For each seed: 35 fixed-weight specialists, one conditioned weighted-sum model, one conditioned Chebyshev model and four ablations.
- Exact minimization hypervolume, nondominated filtering, duplicate removal and a fixed reference point. All reported layouts are final complete-pass layouts, without selecting a best intermediate state.
- A refreshed official frozen checkpoint pass and same-start greedy pass on authentic superblue18, with independent HPWL and rectangle checks, using the existing component adapter.

## Run locally

From `chip-refinement-research` in PowerShell:

```powershell
.\execution\run_local.ps1
```

To include the original checkpoint component test and HPWL audit:

```powershell
.\execution\run_local.ps1 -IncludeOfficial
```

The launcher reuses the existing isolated Python 3.8.20 / PyTorch 1.7.1 CPU environment at `%USERPROFILE%\.cache\chip-refinement-reproduction\.venv`. It runs the bounded toolchain probe, tests, training/evaluation and result generation. It sets `PYTHONHASHSEED=3` before launching Python. It does not install Docker, drivers or a new system environment. For a clean machine, the upstream environment setup is documented in `../reproduction/README.md`; the CPU pilot alone needs `requirements.txt`.

Training checkpoints are reusable only when the saved protocol, source hashes and package/platform record match. Changed budgets or code require a new output directory. For example, a longer experiment is:

```powershell
.\execution\run_local.ps1 -SpecialistEpisodes 128 -AblationEpisodes 512 -Output .\execution\results\longer_pilot
```

This example is **not an executed result**. Each conditioned model receives 35 times the per-specialist episode budget to match aggregate transitions. Runtime grows accordingly. The existing 16-episode specialist runs are intentionally short implementation pilots; they do not establish converged specialist performance.

Portable commands with an appropriately configured Python:

```text
python -m unittest discover -s execution -p test_execution.py -v
python execution/run_experiments.py --output execution/results/new_run
python execution/tools/summarize.py --input execution/results/new_run
```

## Experimental contract

Eight training netlists use seeds 101-108. Four held-out netlists use 301-304, each with starts 8001 and 8002. Training seeds are 17, 29 and 43. A legal reference is scattered first, then nearby pins are connected, with additional synthetic timing-path edges. This is a small reverse-construction debugging generator inspired by Paper A, not its exact generator, diffusion model, or an ICCAD benchmark.

Checkpoint selection is the fixed final episode budget. No checkpoint or weight is selected on test performance. Test evaluation is deterministic argmax. Preferences are drawn once per training batch from a mixture of lattice weights and Dirichlet interior weights. Training and evaluation use one complete six-macro pass on a 10-by-10 grid. All other macros are obstacles at every step, including those yet to move. The central 2-by-2 obstacle is fixed.

The 35 specialists together and each conditioned model have equal aggregate training transitions, and each outputs 35 placements per test case. This is not an equal-runtime comparison. Candidate cost evaluations are logged; candidate counts differ because legal sets depend on the trajectory. Per-decision timers exclude environment construction. Training timings include rollout and PPO update time, excluding held-out evaluation. Wall times are observations from a busy laptop.

Hypervolume uses normalized costs and reference `[2,2,2,2]`, chosen before testing. Points not strictly better than the reference in every dimension contribute zero volume. Values are aggregated equally across the four netlists after averaging seeds and starts. The plotted error bars are standard deviations of four netlist means, not confidence intervals. Nondominated counts refer to the returned finite set, not a proof of the true Pareto frontier.

## Differences from the full report and corrections

1. **This is a CPU research implementation, not an exact MaskRegulate training reproduction.** It uses a compact CNN rather than ResNet-18, a 10-by-10 grid rather than 224-by-224, strict intermediate legality rather than native passwise OLD/NEW masks, fixed-start normalization, gamma one, and synthetic netlists. Setting timing/congestion weights to zero recovers the local two-objective problem; it does not recover the official algorithm exactly. The unmodified original checkpoint is evaluated separately.
2. **Timing cost is a proxy.** No OpenSTA/OpenTimer path extractor or refresh callback is connected, and no coefficients were calibrated from a technology library. Synthetic delay penalties must not be relabeled WNS, TNS or NVP. Those result fields remain null.
3. **Congestion cost is a proxy.** Capacity 0.65 and 60% coverage blockage are declared synthetic assumptions. There are no directional routing layers, actual track counts, pin access, or routed nets. Integrated RUDY demand equals unweighted bbox HPWL in this implementation. Overflow is not measured routing overflow.
4. **A blockage-only mask cannot in general give the exact overflow change.** Moving pins also changes net bboxes and routing demand. We recompute the full surrogate for each legal candidate. This deliberately favors correctness over the report's proposed fast whole-grid implementation. Industrial scaling needs an incremental implementation and an independent checker.
5. **No guaranteed improvements are assumed.** PPO can produce worse placements, and the raw results preserve them. The full report's suggestion that a better initializer necessarily yields a better final result remains a hypothesis.
6. **No diffusion or DDPO run is claimed.** The official release provides a checkpoint, but it has not been downloaded or connected to this experiment. A verified model load, node identity/coordinate conversion, geometry repair, compatible circuit inputs and full-flow evaluation remain required. Random synthetic starts are never labeled diffusion or DREAMPlace.
7. **All industrial E1-E7 claims remain gated.** DREAMPlace must first execute successfully; the timing/routing flow also needs compatible technology inputs, constraints and adapters. Full native-architecture integration, realistic masks and converged training remain engineering work, not merely a command to rerun this pilot on a GPU.

## Validation

Eight unit tests check vectorized/scalar candidate agreement, demand integral including degenerate nets, capacity/demand changes, timing formula, legality rejection, reward telescoping, all 35 preferences, exact hypervolume against independent inclusion-exclusion, zero probability on illegal actions and nonzero PPO parameter updates. The result generator checks finite objectives, split separation, 35 candidates per set, saved-run counts and parameter updates in every trained model.

The current native entry-point attempt fails at the real import `DREAMPlace.dreamplace.Placer`; the traceback is saved under `results/preflight/`. No fake placement or STA backend fills the missing result fields. The original component adapter's fail-fast import shim only loads the unchanged parser/mask/policy components, and cannot execute a backend.

## Sources and upstream interfaces checked

- Supplied `RL_midsem_report.pdf`, Sections 4-5, and `RL_Macro_Placement_MidSem_14slides.pptx`. The report's experiment table controls this execution scope. Its proposed scientific statements are treated as hypotheses, not evidence of successful implementation.
- [Official MaskRegulate repository](https://github.com/lamda-bbo/macro-regulator), pinned locally at `fe475473c86121bd09e031b6329f18e2d8b9d5ce`. Original source and checkpoint remain unchanged. Its documented full pipeline builds DREAMPlace in Linux Docker.
- [OpenROAD documentation](https://openroad.readthedocs.io/en/latest/main/README.html). No OpenROAD run was performed.
- [ChipDiffusion paper](https://proceedings.mlr.press/v267/lee25y.html) and [official implementation](https://github.com/vint-1/chipdiffusion). The upstream README warns that a mismatched checkpoint can fall back to random weights; a future adapter must require verified state-dict loading. Third-party code, data and model licenses remain with their owners.
