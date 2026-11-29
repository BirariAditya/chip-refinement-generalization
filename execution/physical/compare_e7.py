"""Compare E7 zero-shot MaskRegulate runs with Table 2 of arXiv 2412.07167 v1.

Reads results/2026-11-25-physical/e7/<design>_hpwl.txt (the released policy, pre-trained on
superblue1/3/4/5, evaluated with main.py --eval_policy=True on the unseen chips) and writes
e7_comparison.{json,md} next to them. HPWL is global-placement HPWL after DREAMPlace, x1e8;
regularity is x1e6. Table 2 gives 5-seed means with a spread the paper calls "variance";
ours is one seed. Table 2 has no DREAMPlace column, so the reference placement is reported
without a paper value.
"""
import json
import sys
from pathlib import Path

E7 = Path(__file__).resolve().parents[2] / "results" / "2026-11-25-physical" / "e7"
TOLERANCE = 0.05
# Table 2, MaskRegulate: (HPWL mean, spread, regularity mean).
PAPER = {"superblue7": (7.99, 0.06, 3.04), "superblue10": (11.55, 0.27, 3.25),
         "superblue16": (5.16, 0.05, 1.87), "superblue18": (3.04, 0.02, 1.54)}


def ours(design):
    header, row = (E7 / f"{design}_hpwl.txt").read_text().splitlines()[:2]
    return dict(zip(header.split("\t"), map(float, row.split("\t"))))


def main():
    rows = []
    for design, (p_hpwl, p_spread, p_reg) in PAPER.items():
        v = ours(design)
        hpwl, reg = v["our_gp_hpwl"] / 1e8, v["our_regularity"] / 1e6
        ref_hpwl, ref_reg = v["dataset_gp_hpwl"] / 1e8, v["dataset_regularity"] / 1e6
        d_hpwl, d_reg = hpwl / p_hpwl - 1, reg / p_reg - 1
        rows.append({"design": design, "hpwl_e8": round(hpwl, 4), "paper_hpwl_e8": p_hpwl,
                     "paper_hpwl_spread": p_spread, "hpwl_rel_diff": round(d_hpwl, 4),
                     "regularity_e6": round(reg, 4), "paper_regularity_e6": p_reg,
                     "regularity_rel_diff": round(d_reg, 4),
                     "within_5pct": abs(d_hpwl) <= TOLERANCE and abs(d_reg) <= TOLERANCE,
                     "reference_hpwl_e8": round(ref_hpwl, 4), "reference_regularity_e6": round(ref_reg, 4),
                     "hpwl_vs_reference": round(hpwl / ref_hpwl - 1, 4)})
    summary = {"tolerance": TOLERANCE, "seed": 3, "runs_per_design": 1,
               "within_5pct": f"{sum(r['within_5pct'] for r in rows)}/{len(rows)}", "rows": rows}
    (E7 / "e7_comparison.json").write_text(json.dumps(summary, indent=1))

    pct = lambda x: f"{x * 100:+.1f}%"
    lines = ["# E7: zero-shot MaskRegulate on unseen chips against arXiv 2412.07167 v1 Table 2", "",
             "Released `pretrained_model.pkl` (trained on superblue1/3/4/5), one seed (3), CPU, "
             "`--eval_policy=True --n_dmp_eval=3`. Paper values are 5-seed means. HPWL x1e8, "
             "regularity x1e6. The reference is the DREAMPlace placement the regulator starts from "
             "(not in Table 2).", "",
             "| Design | HPWL | Paper HPWL | Diff | Regularity | Paper | Diff | Within 5% | Reference HPWL | vs reference |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['design']} | {r['hpwl_e8']:.2f} | {r['paper_hpwl_e8']} ± {r['paper_hpwl_spread']} | "
                     f"{pct(r['hpwl_rel_diff'])} | {r['regularity_e6']:.3f} | {r['paper_regularity_e6']} | "
                     f"{pct(r['regularity_rel_diff'])} | {'yes' if r['within_5pct'] else 'no'} | "
                     f"{r['reference_hpwl_e8']:.2f} | {pct(r['hpwl_vs_reference'])} |")
    lines += ["", f"Rows within 5% on both metrics: {summary['within_5pct']}."]
    (E7 / "e7_comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
