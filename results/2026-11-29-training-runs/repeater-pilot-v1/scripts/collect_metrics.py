"""Collect one baseline run's placement, global-route and timing metrics into metrics.json.

Missing values are written as "not_measured", never as zero, and every value names the
log it came from.
"""
import argparse
import json
import re
from pathlib import Path

NOT_MEASURED = "not_measured"


def last_match(pattern, text, cast=float):
    found = re.findall(pattern, text, re.M)
    return cast(found[-1]) if found else NOT_MEASURED


def time_metrics(path):
    if not path.exists():
        return {}
    text = path.read_text(errors="replace")
    out = {"max_rss_kb": last_match(r"Maximum resident set size \(kbytes\): (\d+)", text, int),
           "exit_status": last_match(r"Exit status: (\d+)", text, int)}
    wall = re.findall(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): ([\d:.]+)", text)
    if wall:
        parts = [float(p) for p in wall[-1].split(":")]
        out["wall_seconds"] = sum(p * 60 ** i for i, p in enumerate(reversed(parts)))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True)
    parser.add_argument("--design", required=True)
    args = parser.parse_args()
    run = Path(args.run)

    metrics = {"design": args.design, "stages": {}}

    dp_log = run / "dreamplace.log"
    if dp_log.exists():
        text = dp_log.read_text(errors="replace")
        metrics["stages"]["dreamplace"] = {
            "source": dp_log.name,
            # DREAMPlace prints HPWL in database units after each evaluation; the last one
            # follows legalization.
            "hpwl_dbu": last_match(r"HPWL\s*[=:]?\s*([0-9.]+E[+-]\d+|[0-9.]+)", text),
            "final_overflow": last_match(r"Overflow\s+([0-9.]+E[+-]\d+|[0-9.]+)", text),
            **time_metrics(run / "dreamplace.time"),
        }

    or_log = run / "openroad.log"
    if or_log.exists():
        text = or_log.read_text(errors="replace")
        grt = {"source": or_log.name,
               "routed_wirelength_um": last_match(r"Total wirelength:\s*([0-9.]+)\s*um", text),
               **time_metrics(run / "openroad.time")}
        # GRT-0096 final congestion report: Layer Resource Demand Usage(%) Max H / Max V / Total
        # Overflow. metal1 has no signal resource, so its overflow is pin-access demand.
        report = text.rsplit("Final congestion report:", 1)
        row = re.compile(r"^(\S+)\s+(\d+)\s+(\d+)\s+([0-9.]+)%\s+(\d+)\s*/\s*(\d+)\s*/\s*(\d+)", re.M)
        layers = {m[0]: {"resource": int(m[1]), "demand": int(m[2]), "usage_percent": float(m[3]),
                         "max_h_overflow": int(m[4]), "max_v_overflow": int(m[5]),
                         "overflow": int(m[6])}
                  for m in row.findall(report[1])} if len(report) == 2 else {}
        if "Total" in layers:
            total = layers.pop("Total")
            grt.update({"capacity": total["resource"], "demand": total["demand"],
                        "usage_percent": total["usage_percent"],
                        "total_overflow": total["overflow"],
                        "signal_layer_overflow": sum(v["overflow"] for k, v in layers.items()
                                                     if v["resource"] > 0),
                        "max_h_overflow": total["max_h_overflow"],
                        "max_v_overflow": total["max_v_overflow"], "layers": layers})
        else:
            grt["total_overflow"] = NOT_MEASURED
        metrics["stages"]["global_route"] = grt

    tcl = run / "openroad" / "metrics.tcl.txt"
    if tcl.exists():
        values = {}
        for line in tcl.read_text().splitlines():
            key, _, value = line.partition("\t")
            try:
                value = float(value)
            except ValueError:
                pass
            values[key] = value
        for stage in ("placement_parasitics", "global_route_parasitics"):
            metrics["stages"][f"sta_{stage}"] = {
                "source": "openroad/metrics.tcl.txt",
                "wns_ps": values.get(f"{stage}.wns_ps", NOT_MEASURED),
                "tns_ps": values.get(f"{stage}.tns_ps", NOT_MEASURED),
                "violating_endpoints": values.get(f"{stage}.violating_endpoints", NOT_MEASURED),
            }
        metrics["openroad_settings"] = {k: v for k, v in values.items()
                                        if k.startswith(("settings.", "design.", "status"))}

    prov = run / "provenance.txt"
    if prov.exists():
        metrics["provenance"] = prov.read_text().splitlines()
    changes = run / "openroad_inputs" / "openroad_input_changes.json"
    if changes.exists():
        record = json.loads(changes.read_text())
        metrics["input_changes"] = {
            "inserted_vias": record["lef"]["inserted_vias"],
            "dropped_tracks": len(record["def"]["dropped_tracks"]),
            "moved_pins": record["def"].get("moved_pins", {}),
            "added_obstruction_instances": record.get("verilog", {}).get("added_instances", 0),
            "floorplan": record.get("floorplan", "not_restored"),
        }
    metrics["complete"] = all(s in metrics["stages"] for s in
                              ("global_route", "sta_global_route_parasitics")) \
        and metrics.get("openroad_settings", {}).get("status") == "complete"
    (run / "metrics.json").write_text(json.dumps(metrics, indent=1))
    print(json.dumps(metrics, indent=1))


if __name__ == "__main__":
    main()
