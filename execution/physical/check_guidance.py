"""Build the timing and congestion masks for every macro of one design and report
coverage, calibration and cost. Run from macro-regulator-ext/src in the dp env:
    python check_guidance.py <design> <guidance_root> [timing_mode]
"""
import json
import os
import sys
import time

sys.path.insert(0, "..")
import numpy as np
from problem_instance import ProblemInstance
from regulator_guidance import Guidance


class Args:
    grid, grid_soft_coeff, n_macro = 224, 4, 512
    BENCHMARK_DIR = os.path.abspath("../benchmark")


def main():
    design, root = sys.argv[1], sys.argv[2]
    mode = sys.argv[3] if len(sys.argv) > 3 else "sta"
    t0 = time.time()
    problem = ProblemInstance(args=Args(), benchmark=design)
    t1 = time.time()
    g = Guidance(problem, 224, os.path.join(root, design),
                 os.path.join(Args.BENCHMARK_DIR, design, f"{design}.lef"),
                 timing_coeff=1.0, congestion_coeff=1.0, timing_mode=mode)
    t2 = time.time()
    spreads, nonzero_t = [], 0
    for macro, (x, y, sx, sy) in problem.macro_pos.items():
        m = g.mask(macro, sx, sy)
        t = g.timing_mask(macro)
        nonzero_t += t is not None and t.max() > 0
        # Where does the reference position sit within this macro's mask (0 best, 1 worst)?
        spreads.append(float(m[x, y] / m.max()) if m.max() > 0 else 0.0)
    t3 = time.time()
    g.record.update({"design": design, "load_s": round(t1 - t0, 1), "guidance_s": round(t2 - t1, 1),
                     "masks_s": round(t3 - t2, 1), "macros": len(problem.macro_pos),
                     "macros_with_nonzero_timing_mask": int(nonzero_t),
                     "reference_position_mask_quantile_mean": float(np.mean(spreads))})
    print(json.dumps(g.record, indent=1))


if __name__ == "__main__":
    main()
