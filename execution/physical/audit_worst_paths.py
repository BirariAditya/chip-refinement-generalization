"""Identify the endpoints of each run's reported global-route WNS (OpenSTA, ps)."""
import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path


def endpoint(report, label):
    # OpenSTA wraps the parenthesised description to a second line for long names.
    match = re.search(rf"^{label}:\s+(\S+)\s+\(([^)]+)\)", report, re.M)
    if match is None:
        raise ValueError(f"Missing {label} description")
    name, description = match.groups()
    if "input port" in description:
        return name, "input"
    if "output port" in description:
        return name, "output"
    if "flip-flop" in description:
        return name, "register"
    return name, description.strip()


def audit(run):
    metrics = json.loads((run / "metrics.json").read_text())
    if not metrics["complete"]:
        raise ValueError(f"Incomplete route: {run}")
    wns = metrics["stages"]["sta_global_route_parasitics"]["wns_ps"]
    report = (run / "openroad/global_route_parasitics.worst_paths.rpt").read_text()
    paths = re.split(r"(?=^Startpoint:)", report, flags=re.M)[1:]
    rows = []
    for path in paths:
        match = re.search(r"^\s*([-\d.]+)\s+slack \((?:VIOLATED|MET)\)", path, re.M)
        if match is None:
            raise ValueError(f"Missing path slack: {run}")
        if math.isclose(float(match.group(1)), wns, abs_tol=0.0051, rel_tol=0):
            start, start_type = endpoint(path, "Startpoint")
            end, end_type = endpoint(path, "Endpoint")
            rows.append((run.as_posix(), metrics["design"], wns / 1000, start, start_type,
                         end, end_type))
    if not rows:
        raise ValueError(f"No reported path matches WNS {wns} ps in {run}")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+")
    sys.stdout.reconfigure(encoding="utf-8")
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(("run", "design", "wns_ns", "start", "start_type", "end", "end_type"))
    for run in parser.parse_args().runs:
        writer.writerows(audit(run))
