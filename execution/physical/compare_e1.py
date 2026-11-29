"""Compare E1 MaskRegulate evaluation runs with Table 1 of arXiv 2412.07167 v1.

Reads results/2026-11-25-physical/e1/<design>_hpwl.txt (written by MaskRegulate's
main.py --eval_policy=True) and writes e1_comparison.{json,md} next to them. HPWL is
global-placement HPWL after DREAMPlace, x1e8; regularity is x1e6. "DREAMPlace" is the
dataset (reference) placement column, "MaskRegulate" the policy column. The paper reports
means (and HPWL standard deviations) over 5 seeds; ours is one seed.
"""
import json
import sys
from pathlib import Path

E1 = Path(__file__).resolve().parents[2] / "results" / "2026-11-25-physical" / "e1"
TOLERANCE = 0.05
# Table 1: (HPWL mean, HPWL std or None, regularity) for DREAMPlace and MaskRegulate.
PAPER = {
    "superblue1": {"DREAMPlace": (8.96, 0.84, 4.15), "MaskRegulate": (5.77, 0.05, 3.31)},
    "superblue3": {"DREAMPlace": (12.87, 1.73, 4.43), "MaskRegulate": (7.05, 0.03, 3.54)},
    "superblue4": {"DREAMPlace": (6.81, 0.23, 3.06), "MaskRegulate": (4.15, 0.06, 2.18)},
    "superblue5": {"DREAMPlace": (8.78, 1.47, 4.84), "MaskRegulate": (6.94, None, 4.23)},
}


def ours(design):
    header, row = (E1 / f"{design}_hpwl.txt").read_text().splitlines()[:2]
    values = dict(zip(header.split("\t"), map(float, row.split("\t"))))
    return {"DREAMPlace": (values["dataset_gp_hpwl"] / 1e8, values["dataset_regularity"] / 1e6),
            "MaskRegulate": (values["our_gp_hpwl"] / 1e8, values["our_regularity"] / 1e6)}


def main():
    rows = []
    for design, paper in PAPER.items():
        measured = ours(design)
        for method, (p_hpwl, p_std, p_reg) in paper.items():
            hpwl, reg = measured[method]
            d_hpwl, d_reg = hpwl / p_hpwl - 1, reg / p_reg - 1
            rows.append({"design": design, "method": method,
                         "hpwl_e8": round(hpwl, 4), "paper_hpwl_e8": p_hpwl, "paper_hpwl_std": p_std,
                         "hpwl_rel_diff": round(d_hpwl, 4),
                         "hpwl_within_paper_std": None if p_std is None else abs(hpwl - p_hpwl) <= p_std,
                         "regularity_e6": round(reg, 4), "paper_regularity_e6": p_reg,
                         "regularity_rel_diff": round(d_reg, 4),
                         "within_5pct": abs(d_hpwl) <= TOLERANCE and abs(d_reg) <= TOLERANCE})
    mr = [r for r in rows if r["method"] == "MaskRegulate"]
    summary = {"tolerance": TOLERANCE, "seed": 3, "runs_per_design": 1,
               "maskregulate_within_5pct": f"{sum(r['within_5pct'] for r in mr)}/{len(mr)}",
               "all_within_5pct": f"{sum(r['within_5pct'] for r in rows)}/{len(rows)}",
               "rows": rows}
    (E1 / "e1_comparison.json").write_text(json.dumps(summary, indent=1))

    pct = lambda v: f"{v * 100:+.1f}%"
    lines = ["# E1: MaskRegulate reproduction against arXiv 2412.07167 v1 Table 1", "",
             "One seed (3) per design, CPU, `--eval_policy=True --n_dmp_eval=3` with the released "
             "`pretrained_model.pkl`. Paper values are 5-seed means. HPWL x1e8, regularity x1e6.", "",
             "| Design | Method | HPWL | Paper HPWL | Diff | Within paper std | Regularity | Paper | Diff | Within 5% |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        std = "n/a" if r["hpwl_within_paper_std"] is None else ("yes" if r["hpwl_within_paper_std"] else "no")
        p = f"{r['paper_hpwl_e8']}" + (f" ± {r['paper_hpwl_std']}" if r["paper_hpwl_std"] else "")
        lines.append(f"| {r['design']} | {r['method']} | {r['hpwl_e8']:.2f} | {p} | {pct(r['hpwl_rel_diff'])} | "
                     f"{std} | {r['regularity_e6']:.3f} | {r['paper_regularity_e6']} | "
                     f"{pct(r['regularity_rel_diff'])} | {'yes' if r['within_5pct'] else 'no'} |")
    lines += ["", f"MaskRegulate rows within 5% on both metrics: {summary['maskregulate_within_5pct']}. "
              f"All rows: {summary['all_within_5pct']}."]
    (E1 / "e1_comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
