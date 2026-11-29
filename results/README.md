# Results policy

The [November evaluation](2026-11-25-evaluation.md) reports synthetic experiments and real-circuit component measurements. Physical placement, global-routing and STA results are in [2026-11-27-physical-evaluation.md](2026-11-27-physical-evaluation.md), and the training-chip timing pilots in [2026-11-29-training-runs/summary.md](2026-11-29-training-runs/summary.md). Keep missing physical values explicit.

For every future run save `result_type` (`pilot`, `validation`, `final_test`, or `illustrative`), design/family/split, source hashes, initializer artifact hash, method/config/checkpoint, training seed and evaluation seed, hardware/thread limits, phase durations, objective calls, complete passes, pre/post feasibility, metrics with units/stages, failure reason and output hashes. Missing values are `null` or `not_measured`, never zero.

Keep paper-reported findings in the literature documents. Synthetic toy output is illustrative. Save large real placement files, datasets and checkpoints outside Git, with acquisition instructions and content hashes. Freeze the test configuration before final runs; preserve failed runs and regression cases.
