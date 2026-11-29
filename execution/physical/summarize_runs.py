"""Tabulate metrics.json from several evaluate_placement.sh runs of one design.

Usage: python summarize_runs.py <results_dir> [run ...]   (default: every subdirectory
with a metrics.json). Writes <results_dir>/summary.{json,md}.
"""
import json
import sys
from pathlib import Path


def route_row(name, m):
    """One table row from an evaluate_placement.sh metrics.json."""
    g, s = m["stages"]["global_route"], m["openroad_settings"]
    p, r = m["stages"]["sta_placement_parasitics"], m["stages"]["sta_global_route_parasitics"]
    return {"run": name, "complete": m["complete"],
            "congestion_iterations": s.get("settings.congestion_iterations"),
            "layer_adjustment": s.get("settings.layer_adjustment"),
            "routed_wirelength_m": g["routed_wirelength_um"] / 1e6,
            "total_overflow": g["total_overflow"],
            "signal_layer_overflow": g["signal_layer_overflow"],
            "max_h_overflow": g["max_h_overflow"], "max_v_overflow": g["max_v_overflow"],
            "usage_percent": g["usage_percent"],
            "placement_wns_ns": p["wns_ps"] / 1e3, "placement_tns_us": p["tns_ps"] / 1e6,
            "placement_violating_endpoints": int(p["violating_endpoints"]),
            "gr_wns_ns": r["wns_ps"] / 1e3, "gr_tns_us": r["tns_ps"] / 1e6,
            "gr_violating_endpoints": int(r["violating_endpoints"]),
            "openroad_wall_h": g["wall_seconds"] / 3600, "openroad_peak_gb": g["max_rss_kb"] / 2**20}


def main():
    root = Path(sys.argv[1])
    runs = sys.argv[2:] or sorted(p.parent.name for p in root.glob("*/metrics.json"))
    metrics = {name: json.loads((root / name / "metrics.json").read_text()) for name in runs}
    incomplete = [name for name, m in metrics.items() if not m["complete"]]
    rows = [route_row(name, m) for name, m in metrics.items() if m["complete"]]
    (root / "summary.json").write_text(json.dumps(rows, indent=1))
    lines = ["| Run | Routed WL (m) | Overflow total / signal layers | Max H / V | Usage | "
             "WNS ns (place / GR) | TNS µs (place / GR) | Violating endpoints (place / GR) | OpenROAD wall, peak |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(
            f"| {r['run']} | {r['routed_wirelength_m']:.1f} | {r['total_overflow']:,} / "
            f"{r['signal_layer_overflow']:,} | {r['max_h_overflow']} / {r['max_v_overflow']} | "
            f"{r['usage_percent']:.1f}% | {r['placement_wns_ns']:.2f} / {r['gr_wns_ns']:.2f} | "
            f"{r['placement_tns_us']:.2f} / {r['gr_tns_us']:.2f} | "
            f"{r['placement_violating_endpoints']:,} / {r['gr_violating_endpoints']:,} | "
            f"{r['openroad_wall_h']:.1f} h, {r['openroad_peak_gb']:.1f} GB |")
    for name in incomplete:
        g = metrics[name]["stages"]["global_route"]
        lines.append(f"\n{name}: incomplete (global route exit status {g.get('exit_status')} after "
                     f"{g.get('wall_seconds', 0) / 3600:.1f} h); not tabulated.")
    (root / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
