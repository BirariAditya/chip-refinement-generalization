# E7 mask-weight selection rule (fixed 2026-11-26 21:20 UTC, before any masked test-chip result)

Candidates: `t05` (timing 0.5, sta), `t2` (timing 2, sta), `c05` (congestion 0.5).
All three are evaluated (regulator + DREAMPlace, no routing) on superblue18 and superblue16.
The **primary** E7 setting is chosen on superblue4 only, from the 10-iteration routed results:
the candidate with the lowest mean of its relative changes against `ctrl` in routed wirelength,
signal-layer overflow and global-route TNS (equal weights; lower is better for all three after
sign alignment). Only the primary setting is run on superblue10 and superblue7 and routed on a
test chip. The other candidates' test-chip HPWL is reported as sensitivity, not selected on.
