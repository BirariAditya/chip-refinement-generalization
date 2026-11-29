"""Tabulate the E2-E4 regulator variants of one design (run_variants.sh output).

Usage: python summarize_variants.py <variants_dir> [e1_dir]
  variants_dir: one subdirectory per variant tag with variant.txt, hpwl.txt, guidance.json
    (absent for the control), maskregulate.time and, once routed, route/metrics.json.
  e1_dir: optional results/.../superblue4 directory; its maskregulate-it10 run is added as
    the "e1" row, a second unmasked placement that bounds run-to-run noise.
Writes <variants_dir>/variants.{json,md}. Deltas are relative to the "ctrl" row.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from summarize_runs import route_row  # noqa: E402


def kv(path):
    return dict(re.findall(r"(\w+)=(\S+)", path.read_text())) if path.exists() else {}


def hpwl(path):
    header, row = path.read_text().splitlines()[:2]
    return dict(zip(header.split("\t"), map(float, row.split("\t"))))


def wall_h(path):
    m = re.search(r"Elapsed \(wall clock\) time .*: (?:(\d+):)?(\d+):([\d.]+)", path.read_text()) if path.exists() else None
    return None if not m else (int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) / 3600


def variant_row(d):
    v, h = kv(d / "variant.txt"), hpwl(d / "hpwl.txt")
    g = json.loads((d / "guidance.json").read_text()) if (d / "guidance.json").exists() else {}
    row = {"tag": d.name, "timing_coeff": float(v.get("timing_coeff", 0)),
           "congestion_coeff": float(v.get("congestion_coeff", 0)), "timing_mode": v.get("timing_mode", "-") if float(v.get("timing_coeff", 0)) else "-",
           "gp_hpwl_e8": h["our_gp_hpwl"] / 1e8, "regularity_e6": h["our_regularity"] / 1e6,
           "macro_hpwl_e5": h["our_mp_hpwl"] / 1e5, "reference_gp_hpwl_e8": h["dataset_gp_hpwl"] / 1e8,
           "eval_wall_h": wall_h(d / "maskregulate.time"),
           "macros_with_timing_terms": g.get("macros_with_timing_terms"), "route": None}
    m = d / "route" / "metrics.json"
    if m.exists():
        row["route"] = route_row(d.name, json.loads(m.read_text()))
    return row


def main():
    root = Path(sys.argv[1])
    rows = [variant_row(d) for d in sorted(root.iterdir()) if (d / "hpwl.txt").exists()]
    if len(sys.argv) > 2:
        e1 = Path(sys.argv[2])
        h = hpwl(e1.parent / "e1" / f"{e1.name}_hpwl.txt")
        rows.append({"tag": "e1", "timing_coeff": 0.0, "congestion_coeff": 0.0, "timing_mode": "-",
                     "gp_hpwl_e8": h["our_gp_hpwl"] / 1e8, "regularity_e6": h["our_regularity"] / 1e6,
                     "macro_hpwl_e5": h["our_mp_hpwl"] / 1e5, "reference_gp_hpwl_e8": h["dataset_gp_hpwl"] / 1e8,
                     "eval_wall_h": None, "macros_with_timing_terms": None,
                     "route": route_row("e1", json.loads((e1 / "maskregulate-it10" / "metrics.json").read_text()))})
    order = {"ctrl": 0, "ctrl_r2": 1, "ctrl_r3": 2, "e1": 3}
    rows.sort(key=lambda r: (order.get(r["tag"], 9), r["congestion_coeff"] > 0, r["timing_coeff"] > 0,
                             r["timing_coeff"] + r["congestion_coeff"], r["tag"]))
    ctrl = next((r for r in rows if r["tag"] == "ctrl"), None)
    # e7_selection_rule.md: mean relative change against ctrl in routed WL, signal overflow and
    # GR TNS (TNS is negative, so tns / tns_ctrl - 1 > 0 means worse); lower is better.
    for r in rows:
        g, g0 = r["route"], (ctrl or {}).get("route")
        r["selection_score"] = None if not (g and g0) or r is ctrl else sum(
            g[k] / g0[k] - 1 for k in ("routed_wirelength_m", "signal_layer_overflow", "gr_tns_us")) / 3
    unmasked = [r for r in rows if r["timing_coeff"] == 0 and r["congestion_coeff"] == 0]
    noise = {"unmasked_runs": [r["tag"] for r in unmasked],
             "gp_hpwl_e8_min": min(r["gp_hpwl_e8"] for r in unmasked),
             "gp_hpwl_e8_max": max(r["gp_hpwl_e8"] for r in unmasked)}
    routed = [r["route"] for r in unmasked if r["route"]]
    for k in ("routed_wirelength_m", "signal_layer_overflow", "gr_wns_ns", "gr_tns_us"):
        if routed:
            noise[k + "_range"] = [min(r[k] for r in routed), max(r[k] for r in routed)]
    (root / "variants.json").write_text(json.dumps({"rows": rows, "unmasked_noise": noise}, indent=1))

    def rel(r, key, route=False):
        if ctrl is None or r is ctrl:
            return ""
        a = (r["route"] or {}).get(key) if route else r[key]
        b = (ctrl["route"] or {}).get(key) if route else ctrl[key]
        if a is None or b in (None, 0):
            return ""
        # Slacks are negative, so a percentage reads backwards; show the signed change instead
        # (positive = less negative = better).
        return f" ({a - b:+.2f})" if key in ("gr_wns_ns", "gr_tns_us") else f" ({(a / b - 1) * 100:+.1f}%)"

    lines = ["| Variant | λt | λc | Timing mode | GP HPWL ×1e8 | Regularity ×1e6 | Macro HPWL ×1e5 | "
             "Start (DREAMPlace) HPWL | Routed WL (m) | Signal overflow | GR WNS (ns) | GR TNS (µs) | "
             "GR violating endpoints | Selection score |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        g = r["route"]
        cells = (["not routed"] * 5 if g is None else
                 [f"{g['routed_wirelength_m']:.1f}{rel(r, 'routed_wirelength_m', True)}",
                  f"{g['signal_layer_overflow']:,}{rel(r, 'signal_layer_overflow', True)}",
                  f"{g['gr_wns_ns']:.2f}{rel(r, 'gr_wns_ns', True)}",
                  f"{g['gr_tns_us']:.2f}{rel(r, 'gr_tns_us', True)}",
                  f"{g['gr_violating_endpoints']:,}"])
        lines.append(f"| {r['tag']} | {r['timing_coeff']:g} | {r['congestion_coeff']:g} | {r['timing_mode']} | "
                     f"{r['gp_hpwl_e8']:.3f}{rel(r, 'gp_hpwl_e8')} | {r['regularity_e6']:.3f} | "
                     f"{r['macro_hpwl_e5']:.2f} | {r['reference_gp_hpwl_e8']:.2f} | " + " | ".join(cells) + " | "
                     + ("" if r["selection_score"] is None else f"{r['selection_score'] * 100:+.1f}%") + " |")
    lines += ["", f"Unmasked runs ({', '.join(noise['unmasked_runs'])}): GP HPWL "
              f"{noise['gp_hpwl_e8_min']:.3f}–{noise['gp_hpwl_e8_max']:.3f} ×1e8."]
    if routed:
        lines[-1] += (f" Routed: WL {noise['routed_wirelength_m_range'][0]:.1f}–{noise['routed_wirelength_m_range'][1]:.1f} m, "
                      f"signal overflow {noise['signal_layer_overflow_range'][0]:,}–{noise['signal_layer_overflow_range'][1]:,}, "
                      f"GR WNS {noise['gr_wns_ns_range'][0]:.2f}–{noise['gr_wns_ns_range'][1]:.2f} ns, "
                      f"GR TNS {noise['gr_tns_us_range'][0]:.2f}–{noise['gr_tns_us_range'][1]:.2f} µs.")
    (root / "variants.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
