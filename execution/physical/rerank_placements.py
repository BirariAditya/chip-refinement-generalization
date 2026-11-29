"""Run placement STA on the three saved DREAMPlace outputs of one regulator pass."""
import argparse
import concurrent.futures
import hashlib
import json
import math
import os
import re
import subprocess
from pathlib import Path

from prepare_openroad_inputs import sha256


def single(paths):
    paths = list(paths)
    if len(paths) != 1:
        raise ValueError(f"Expected one source, found {paths}")
    return paths[0]


def fixed_macros(path):
    # Read COMPONENTS only. Fixed IO pins also occur later in the DEF.
    inside = False
    fixed = []
    for line in path.read_text().splitlines():
        if line.startswith("COMPONENTS "):
            inside = True
        elif line.startswith("END COMPONENTS"):
            break
        elif inside:
            fields = line.split()
            if fields and fields[0] == "-":
                name, master = fields[1:3]
            match = re.search(r"\+\s+FIXED\s+\(\s*(-?\d+)\s+(-?\d+)\s*\)\s*(\w+)", line)
            if match:
                fixed.append((name, master, *match.groups()))
    if len(fixed) != 512 or len({f[0] for f in fixed}) != 512:
        raise ValueError(f"{path}: expected 512 distinct fixed macro components")
    return hashlib.sha256(json.dumps(sorted(fixed)).encode()).hexdigest()


def measure(candidate, design, out):
    run = out / str(candidate["id"])
    run.mkdir()
    flow = Path(__file__).with_name("evaluate_placement.sh").resolve()
    env = dict(os.environ, PLACEMENT_STA_ONLY="1", CONGESTION_ITERATIONS="10")
    with (run / "evaluate.log").open("w") as log:
        subprocess.run(["bash", str(flow), design, candidate["def"], str(run)],
                       env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    metrics = json.loads((run / "metrics.json").read_text())
    stage = metrics["stages"]["sta_placement_parasitics"]
    settings = metrics["openroad_settings"]
    if (settings["status"] != "placement_sta_complete" or settings["design.unplaced_instances"] != 0
            or metrics["stages"]["global_route"]["exit_status"] != 0
            or not all(math.isfinite(stage[k]) for k in ("wns_ps", "tns_ps", "violating_endpoints"))):
        raise ValueError(f"Failed or incomplete placement STA in {run}")
    return dict(candidate, wns_ns=stage["wns_ps"] / 1000, tns_us=stage["tns_ps"] / 1e6,
                endpoints=int(stage["violating_endpoints"]),
                sta_wall_s=metrics["stages"]["global_route"]["wall_seconds"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("design")
    p.add_argument("--source", required=True, type=Path, help="regulator tree containing saved placements")
    p.add_argument("--name", required=True, help="regulator run name, e.g. e1_superblue4")
    p.add_argument("--output", required=True, type=Path, help="fresh per-chip output directory")
    p.add_argument("--jobs", type=int, default=3)
    args = p.parse_args()
    root, name, design = args.source.resolve(), args.name, args.design
    seed = single((root / "dmp_temp_placement" / name).glob("seed_*"))
    records = root / "results"
    table = records / "n_dmp_eval" / name / seed.name / name / seed.name / (design + ".txt")
    header, row = table.read_text().splitlines()
    if header.split() != [f"dmp_{i}_hpwl" for i in (1, 2, 3)]:
        raise ValueError(f"Unexpected candidate columns in {table}")
    hpwls = [float(value) for value in row.split()]
    if len(hpwls) != 3 or not all(math.isfinite(h) and h > 0 for h in hpwls):
        raise ValueError(f"Invalid candidate wirelengths in {table}")
    candidates = []
    for i, hpwl in enumerate(hpwls):
        path = seed / design / f"{i}.def"
        candidates.append(dict(id=i, hpwl=hpwl, **{"def": str(path)}, sha256=sha256(path),
                               macro_sha256=fixed_macros(path)))
    if len({c["macro_sha256"] for c in candidates}) != 1:
        raise ValueError("Fixed macro placements differ between candidates")
    baseline = min(range(3), key=hpwls.__getitem__)
    original = single((records / "dmp_results" / name / seed.name / name / seed.name / design).glob("*.def"))
    if sha256(original) != candidates[baseline]["sha256"]:
        raise ValueError("HPWL control differs from the archived regulator output")

    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as workers:
        futures = [workers.submit(measure, c, design, out) for c in candidates]
        measured = [f.result() for f in futures]
    control = measured[baseline]
    eligible = [c for c in measured if c["hpwl"] <= control["hpwl"] * 1.005 and c["wns_ns"] >= control["wns_ns"]]
    best = min(eligible, key=lambda c: (-c["tns_us"], c["id"] != baseline, c["hpwl"], c["id"]))
    result = dict(design=design, run=name, seed=seed.name, stage="placement_parasitics",
                  original=baseline, selected=best["id"], candidates=measured)
    (out / "comparison.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"{design}: {baseline} -> {best['id']}, TNS {control['tns_us']:.3f} -> {best['tns_us']:.3f} us")


if __name__ == "__main__":
    main()
