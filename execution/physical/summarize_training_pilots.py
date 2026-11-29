"""Tabulate the 29 Nov training-chip timing pilots.

Reads, under results/2026-11-29-training-runs/:
  rerank-pilot-v1/runs/<design>/comparison.json    placement STA of the three DREAMPlace cell
                                                   placements that share one regulated macro layout
  repeater-pilot-v1/<arm>{-before,-after,-elmore}  placement STA before and after moving
                                                   critical inverters (geometric and Elmore balance)
  peak-pilot-r1/runs/<arm>/route/metrics.json      paired timing-weight arms, routed (optional)
Writes summary.{json,md} in that directory.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from summarize_runs import route_row  # noqa: E402

ROOT = Path(__file__).resolve().parents[2] / "results" / "2026-11-29-training-runs"
REPEATER_ARMS = {  # label: (before, geometric after, geometric json, Elmore after, Elmore json)
    "superblue1": ("superblue1-e1/before", "superblue1-e1/after", "superblue1-e1/balanced.json",
                   "superblue1-elmore/after", "superblue1-elmore/balanced.json"),
    "superblue3": ("superblue3-e1/before", "superblue3-e1/after", "superblue3-e1/balanced.json",
                   "superblue3-elmore/after", "superblue3-elmore/balanced.json"),
    "superblue4 (E1)": ("e1-before", "e1-after", "e1-balanced.json", "e1-elmore/after", "e1-elmore/balanced.json"),
    "superblue4 (t2)": ("t2-before", "t2-after", "t2-balanced.json", "t2-elmore/after", "t2-elmore/balanced.json"),
    "superblue5": ("superblue5-e1/before", "superblue5-e1/after", "superblue5-e1/balanced.json",
                   "superblue5-elmore/after", "superblue5-elmore/balanced.json"),
}
PEAK_ARMS = ["paired_t2", "paired_mean", "paired_peak"]


def sta(run_dir):
    kv = dict(l.split("\t", 1) for l in (run_dir / "openroad" / "metrics.tcl.txt").read_text().splitlines() if "\t" in l)
    return {"wns_ns": float(kv["placement_parasitics.wns_ps"]) / 1e3, "tns_us": float(kv["placement_parasitics.tns_ps"]) / 1e6,
            "violating_endpoints": int(float(kv["placement_parasitics.violating_endpoints"]))}


def main():
    rerank = []
    for f in sorted((ROOT / "rerank-pilot-v1" / "runs").glob("*/comparison.json")):
        c = json.loads(f.read_text())
        cands = c["candidates"]
        assert len({x["macro_sha256"] for x in cands}) == 1, f
        wns, tns = [x["wns_ns"] for x in cands], [x["tns_us"] for x in cands]
        hp = [x["hpwl"] for x in cands]
        orig, sel = cands[c["original"]], cands[c["selected"]]
        rerank.append({"design": c["design"], "wns_range_ns": max(wns) - min(wns), "tns_range_us": max(tns) - min(tns),
                       "hpwl_range_rel": max(hp) / min(hp) - 1, "original": c["original"], "selected": c["selected"],
                       "selected_minus_original": {"wns_ns": sel["wns_ns"] - orig["wns_ns"], "tns_us": sel["tns_us"] - orig["tns_us"],
                                                   "hpwl_rel": sel["hpwl"] / orig["hpwl"] - 1}})

    rep = []
    base = ROOT / "repeater-pilot-v1"
    for label, (b, g, gj, e, ej) in REPEATER_ARMS.items():
        before = sta(base / b)
        row = {"arm": label, "before": before}
        for name, after, js in (("geometric", g, gj), ("elmore", e, ej)):
            a = sta(base / after)
            row[name] = {**a, "moved": json.loads((base / js).read_text())["moved"],
                         "d_wns_ns": a["wns_ns"] - before["wns_ns"], "d_tns_us": a["tns_us"] - before["tns_us"],
                         "d_tns_rel": a["tns_us"] / before["tns_us"] - 1}
        rep.append(row)

    peak = {}
    for arm in PEAK_ARMS:
        f = ROOT / "peak-pilot-r1" / "runs" / arm / "route" / "metrics.json"
        m = json.loads(f.read_text()) if f.exists() else None
        peak[arm] = route_row(arm, m) if m and m["complete"] else None
    (ROOT / "summary.json").write_text(json.dumps({"rerank": rerank, "repeater": rep, "peak": peak}, indent=1))

    L = ["# Training-chip timing pilots (29 Nov 2026)", "",
         "Placement-stage STA (placement parasitics) unless marked routed. Slack changes are signed: positive is better.", "",
         "## Same macros, three cell placements (rerank-pilot-v1)", "",
         "| Design | WNS range (ns) | TNS range (µs) | HPWL range | Timing-selected vs HPWL-selected: WNS / TNS / HPWL |",
         "|---|---|---|---|---|"]
    for r in rerank:
        d = r["selected_minus_original"]
        L.append(f"| {r['design']} | {r['wns_range_ns']:.2f} | {r['tns_range_us']:.2f} | {r['hpwl_range_rel'] * 100:.2f}% | "
                 f"{d['wns_ns']:+.2f} / {d['tns_us']:+.2f} / {d['hpwl_rel'] * 100:+.2f}% |")
    L += ["", "## Critical inverter rebalancing (repeater-pilot-v1)", "",
          "| Start | WNS before (ns) | TNS before (µs) | Geometric: moved, ΔWNS, ΔTNS | Elmore: moved, ΔWNS, ΔTNS |", "|---|---|---|---|---|"]
    for r in rep:
        cells = [f"{r[k]['moved']}, {r[k]['d_wns_ns']:+.2f}, {r[k]['d_tns_us']:+.2f} ({-r[k]['d_tns_rel'] * 100:+.1f}%)" for k in ("geometric", "elmore")]
        L.append(f"| {r['arm']} | {r['before']['wns_ns']:.2f} | {r['before']['tns_us']:.2f} | " + " | ".join(cells) + " |")
    L += ["", "Percentages are the relative TNS improvement. Two repeated 'before' runs gave identical STA, so placement-stage STA is deterministic here.",
          "", "## Paired timing-weight arms, superblue4, routed (peak-pilot-r1)", "",
          "| Arm | Routed WL (m) | Signal overflow | GR WNS (ns) | GR TNS (µs) | GR violating endpoints |", "|---|---|---|---|---|---|"]
    for arm, g in peak.items():
        L.append(f"| {arm} | not routed | | | | |" if g is None else
                 f"| {arm} | {g['routed_wirelength_m']:.1f} | {g['signal_layer_overflow']:,} | {g['gr_wns_ns']:.2f} | {g['gr_tns_us']:.2f} | {g['gr_violating_endpoints']:,} |")
    (ROOT / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
