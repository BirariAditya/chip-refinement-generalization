"""Tabulate E7 with frozen masks: each test chip's zero-shot MaskRegulate run against the
mask variants run on it (run_variants.sh with SKIP_ROUTE=1), plus routed variants where present
(the selected tag is always listed).

Reads, under results/2026-11-25-physical/:
  e7/<design>_hpwl.txt                       zero-shot run (compare_e7.py input)
  variants/<design>/<tag>/hpwl.txt           mask variants
  e7/route/<design>/zeroshot/metrics.json    routed zero-shot placement (optional)
  variants/<design>/<tag>/route/metrics.json routed variant (optional)
Writes e7/e7_masked.{json,md}.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from summarize_runs import route_row  # noqa: E402
from summarize_variants import hpwl  # noqa: E402

PHYS = Path(__file__).resolve().parents[2] / "results" / "2026-11-25-physical"
DESIGNS = ["superblue7", "superblue10", "superblue16", "superblue18"]
TAGS = ["t2", "c05", "t05"]
SELECTED = "t2"


def routed(path):
    if not path.exists():
        return None
    m = json.loads(path.read_text())
    return route_row(path.parent.name, m) if m["complete"] else None


def main():
    rows = []
    for d in DESIGNS:
        z = hpwl(PHYS / "e7" / f"{d}_hpwl.txt")
        row = {"design": d, "zeroshot_hpwl_e8": z["our_gp_hpwl"] / 1e8, "zeroshot_regularity_e6": z["our_regularity"] / 1e6,
               "variants": {}, "route": {"zeroshot": routed(PHYS / "e7" / "route" / d / "zeroshot" / "metrics.json")}}
        for t in TAGS:
            f = PHYS / "variants" / d / t / "hpwl.txt"
            if f.exists():
                v = hpwl(f)
                row["variants"][t] = {"hpwl_e8": v["our_gp_hpwl"] / 1e8, "regularity_e6": v["our_regularity"] / 1e6,
                                      "hpwl_rel": v["our_gp_hpwl"] / z["our_gp_hpwl"] - 1,
                                      "regularity_rel": v["our_regularity"] / z["our_regularity"] - 1}
        for t in TAGS:
            g = routed(PHYS / "variants" / d / t / "route" / "metrics.json")
            if g is not None or t == SELECTED:
                row["route"][t] = g
        rows.append(row)
    (PHYS / "e7" / "e7_masked.json").write_text(json.dumps({"selected": SELECTED, "rows": rows}, indent=1))

    pct = lambda x: f"{x * 100:+.1f}%"
    lines = ["# E7 with frozen masks", "",
             f"`{SELECTED}` was selected on superblue4 by `execution/physical/e7_selection_rule.md`. "
             "Changes are against the zero-shot run on the same chip. HPWL x1e8, regularity x1e6. One run each.", "",
             "| Design | Zero-shot HPWL | Zero-shot regularity | " + " | ".join(f"{t} HPWL / regularity" for t in TAGS) + " |",
             "|---|---|---|" + "---|" * len(TAGS)]
    for r in rows:
        cells = [f"{pct(r['variants'][t]['hpwl_rel'])} / {pct(r['variants'][t]['regularity_rel'])}"
                 if t in r["variants"] else "not run" for t in TAGS]
        lines.append(f"| {r['design']} | {r['zeroshot_hpwl_e8']:.3f} | {r['zeroshot_regularity_e6']:.3f} | " + " | ".join(cells) + " |")
    lines += ["", "Routed pairs (10 congestion iterations; slack changes signed, positive = better):", "",
              "| Design | Placement | Routed WL (m) | Signal overflow | GR WNS (ns) | GR TNS (µs) | GR violating endpoints |",
              "|---|---|---|---|---|---|---|"]
    for r in rows:
        z = r["route"]["zeroshot"]
        for name, g in [("zero-shot", z)] + [(t, g) for t, g in r["route"].items() if t != "zeroshot"]:
            if g is None:
                lines.append(f"| {r['design']} | {name} | not routed | | | | |")
                continue
            d = "" if name == "zero-shot" or z is None else None
            def ch(k, slack=False):
                if d == "":
                    return ""
                return f" ({g[k] - z[k]:+.2f})" if slack else f" ({pct(g[k] / z[k] - 1)})"
            lines.append(f"| {r['design']} | {name} | {g['routed_wirelength_m']:.1f}{ch('routed_wirelength_m')} | "
                         f"{g['signal_layer_overflow']:,}{ch('signal_layer_overflow')} | {g['gr_wns_ns']:.2f}{ch('gr_wns_ns', True)} | "
                         f"{g['gr_tns_us']:.2f}{ch('gr_tns_us', True)} | {g['gr_violating_endpoints']:,} |")
    (PHYS / "e7" / "e7_masked.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
