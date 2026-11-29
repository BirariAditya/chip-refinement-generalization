# Macro regulation evaluation against slide 13

The current experiments test the three research gaps from slide 7. The CPU experiments use synthetic timing and overflow costs. The Superblue component runs use official netlists, masks and the released checkpoint, with a repaired DEF-derived starting placement. The physical placement, routing and timing results for E1–E4 and E7 are reported separately in [2026-11-27-physical-evaluation.md](2026-11-27-physical-evaluation.md).

![Synthetic ablation and preference comparison](2026-11-25-evaluation.png)

## G1. Timing and congestion feedback (E2–E4)

Five PPO variants each used 128 episodes per seed with the same architecture, three training seeds, and the same wirelength-to-regularity weight ratio. Each variant was evaluated on eight fresh synthetic netlists with two paired starts. The evaluation uses the same path-delay cost for every variant, including the critical-net policy. Costs are in raw synthetic units and lower is better.

| PPO variant | HPWL | Regularity penalty | Path timing proxy | Overflow proxy |
| --- | ---: | ---: | ---: | ---: |
| Wirelength + regularity | 140.28 | 23.31 | 1.422 | 108.32 |
| Add path TimingMask | 139.92 | 26.38 | 1.352 | 110.13 |
| Add critical-net mask | 122.45 | 28.77 | 0.264 | 99.81 |
| Add CongestionMask | 126.66 | 29.21 | 0.393 | 98.36 |
| Add path timing and congestion | 135.77 | 26.94 | 0.986 | 106.42 |

The critical-net variant improved the path timing proxy by 81.5% and HPWL by 12.7% on average. Both improved on all eight design means. The congestion variant reduced the overflow proxy by 9.2%, also on all eight designs. Every added objective produced a larger regularity penalty on all eight designs. The path TimingMask alone gave a small average timing improvement and a worse average overflow proxy. The congestion and critical-net variants improved both proxy costs, so these experiments provide no basis for assuming a timing-versus-overflow conflict on every design. The joint variant did not lead either proxy metric.

These are comparisons of mask-and-reward bundles. The path and critical-net implementations use synthetic timing and the capacity map is a synthetic blockage model. Physical WNS, TNS and routing overflow require the downstream flow. [Protocol](2026-11-25-ablation/ablation_protocol.json) · [Runs](2026-11-25-ablation/ablation_runs.csv) · [Summary](2026-11-25-ablation/ablation_summary.json)

## G2. One policy versus 35 specialists (E5)

The frozen policies were evaluated on eight fresh synthetic designs with two identical starts per design and up to 35 candidate layouts per set. Each method could spend up to 21,105 four-objective placement evaluations per set. Within each seed, the archived conditioned policy, Chebyshev policy, and specialist bank had the same 3,360 training transitions. The 35 specialists each received 16 training episodes. Measured training time per seed averaged 22.1 seconds for conditioned PPO, 22.5 for Chebyshev PPO and 21.1 in total for the specialist bank in the archived CPU pilot.

| Method | Mean hypervolume ↑ | Mean direct request cost ↓ | Mean objective evaluations per set |
| --- | ---: | ---: | ---: |
| Starting layout | 1.00 | 1.000 | 1 |
| 35 specialists | 2.81 | 2.196 | 16,218 |
| Conditioned PPO | 3.31 | 0.674 | 16,109 |
| Chebyshev PPO | 2.47 | 1.211 | 16,103 |
| Greedy sweep | 6.43 | 0.418 | 16,293 |
| Simulated annealing | 7.19 | 0.385 | 21,105 |

Conditioning improved over the specialist bank in mean hypervolume and direct request cost in this short-training comparison. Its design-level hypervolume exceeded the specialist bank on seven of eight designs. Greedy exceeded conditioned PPO on all eight, and simulated annealing exceeded greedy on all eight. Annealing used the full call ceiling and averaged 9.70 seconds per set versus 2.08 for greedy and 2.47 for conditioned PPO. These timings are descriptive CPU observations recorded during concurrent experiments. A controlled wall-time comparison and more training are needed to assess deployment speed or fully trained specialists.

Direct request cost scores the returned layout against its own requested weights. Hypervolume compares entire sets under the fixed normalized reference `[2, 2, 2, 2]`; a larger value indicates better coverage for this reference. The follow-up checked 6,720 placement records over 192 sets, including duplicate start layouts, and validated the per-set budget. [Protocol](2026-11-25-followup/protocol.json) · [Per-set results](2026-11-25-followup/sets.csv) · [Per-design summary](2026-11-25-followup/summary.json)

## G3. Starting-placement sensitivity (E6)

At equal objective weights, the frozen conditioned policy finished at mean HPWL **118.88** from uniform starts, **122.65** from edge-biased starts and **105.46** from HPWL warm starts. The warm start itself averaged **95.44** HPWL. The regulator improved regularity from **31.25** to **26.15** in that arm while giving back some of the wirelength advantage. A stronger start by one metric can improve the final value on that metric relative to other starts while still losing ground during multi-objective refinement.

The HPWL warm start costs an extra greedy pass. This tests sensitivity to initialization in the synthetic environment. The actual ChipDiffusion, DREAMPlace and random-start comparison on compatible physical inputs remains E6's acceptance test. [Runs](2026-11-25-initializers/initializer_runs.csv) · [Summary](2026-11-25-initializers/initializer_summary.json)

## Real held-out component evaluation (E1 and E7)

The released MaskRegulate checkpoint and a greedy control using matching masks each completed one 512-move pass on superblue7, 10, 16 and 18. Each pair shared a repaired DEF-derived start and used the native compressed canvas. Superblue18 comes from the archived component run. The checker verified eight endpoints and 4,096 actions.

| Design | PPO change in selected-net HPWL | Greedy change in selected-net HPWL |
| --- | ---: | ---: |
| superblue7 | +46.20% | −12.29% |
| superblue10 | +154.22% | −30.24% |
| superblue16 | +50.97% | +2.93% |
| superblue18 | +18.28% | −42.68% |

Positive changes mean longer estimated wires. PPO improved the native regularity penalty relative to the start on all four designs while worsening the independent selected-net HPWL. Greedy finished with lower HPWL than PPO on all four. The changed starting placement and selected-net metric limit comparison with the published full pipeline.

The three new jobs saved their endpoints, actions and metrics before a Git metadata query failed at final report assembly. The verifier rebuilt the table from those saved artifacts, checked all final rectangles again, and verified the upstream source files and checkpoint against their recorded revision and hash. The wrapper now checks source provenance before starting placement. [Per-design table](2026-11-25-real/summary.csv) · [Verification](2026-11-25-real/verification.json) · [Benchmark hashes](2026-11-25-real/input_manifest.json)

## Slide 13 acceptance checks

The physical columns were added on 28 Nov 2026 and updated on 29 Nov with repeat runs. Details are in [2026-11-27-physical-evaluation.md](2026-11-27-physical-evaluation.md).

| Experiment | Synthetic evidence | Physical result required | Physical status (29 Nov) |
| --- | --- | --- | --- |
| E1. Reproduce MaskRegulate | Released checkpoint and original environment components run on Superblue; native auxiliary HPWL discrepancy audited separately. | Full DREAMPlace starts and official global HPWL and regularity on superblue1/3/4/5; evaluate the within-5% reproduction target. | **Met.** 4/4 within 5% of Table 1. |
| E2. Timing | Matched path-mask and critical-net PPO variants. | Common-stage STA and routed wirelength, WNS, TNS and violating paths from the same starting placement. | **Measured on superblue4, inference-time masks.** λt = 2 lowers routed WL and overflow in two runs (means −2.2% and −16% against four unmasked runs). No timing change exceeds the unmasked spread of 28 ns WNS. The STA-weighted mask is no better than the unweighted one. |
| E3. Congestion | Congestion mask evaluated against wirelength plus regularity with the same starting placement. | Routed overflow and routed wirelength using real layer capacities and blockages. | **Measured on superblue4.** λc = 0.5 improved all four routed metrics in its first run, but the repeat reversed. A sweep (0.25, 0.5, 1, 2) finds no reliable gain; λc = 2 raises overflow by 27%. |
| E4. Timing and congestion trade-offs | Separate and joint mask-and-reward arms, plus the four-objective preference sweep. | Per-metric physical results at frozen weights on identical starts. | **Measured on superblue4.** The joint 0.5/0.5 mask is worse than either mask alone, outside noise. Starts differ, because DREAMPlace is not reproducible. |
| E5. One model versus many | Conditioned PPO, Chebyshev PPO and 35 specialists, compared with a common set budget and same-start search controls. | Native training and set quality at equal total training and deployment budgets, with hypervolume and measured runtime. | **Not run physically.** Retraining was out of scope for the three-day window. |
| E6. Diffusion initialization | Controlled synthetic initializer sensitivity. | Verified ChipDiffusion load, macro identity conversion, legalization, and matching DREAMPlace/random comparisons with downstream metrics. | **Partial.** The checkpoint is verified (strict load; trained weights beat random weights on 3/3 netlists). The Superblue macro adapter and legalizer are not built. |
| E7. Held-out circuits | Synthetic held-out results and frozen official component evaluation. | Train the proposed extension on the specified training circuits and evaluate on superblue7/10/16/18 through the same physical flow. | **Zero-shot met:** 4/4 within 5% of Table 2. With the λ selected on superblue4 and frozen (t2), HPWL changes by −4.8% to +0.3% across the four chips. Routed, t2 gives no consistent gain. On superblue18, WL and overflow are unchanged and slack is slightly worse. On superblue16, TNS is 50% worse and WL is 2.3% higher. On superblue10, WL is 4.3% lower and overflow 6.1% lower, but WNS is 106 ns worse. The runner-up c05 transfers no better (on superblue10: WL +3.2%, overflow +21%). The masks were added at inference; the extension was not trained. |

The dependency and packaging checklist is in [checkpoint.md](../checkpoint.md#requirements-for-the-final-evaluation).
