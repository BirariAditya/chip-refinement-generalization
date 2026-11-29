"""Timing and congestion masks for MaskRegulate's action filter, used at inference time.

MaskRegulate's actor keeps only grid positions whose combined mask
    wire_coeff * wire + (1 - wire_coeff) * regular + 10 * position
is within soft_coefficient of the minimum, and picks the policy's argmax among them.
Its wire mask sees only nets joining two of its 512 macros (576 nets on superblue4) and
no IO ports, so it cannot see the paths that set WNS. This module adds
    timing_coeff * T + congestion_coeff * C
to that combined mask (both T and C scaled to [0, 1] per macro), without retraining.

Both masks come from the regulator's own start (the DREAMPlace reference placement),
dumped by extract_guidance.tcl:

T (TimingMask). For each macro pin on a SIGNAL net, the distance from the pin, with the
  macro at a candidate position, to the bounding box of the net's other pins (standard
  cells, other macros, IO ports) at their reference locations. Each term is weighted by
  STA criticality min(1, slack / WNS) for pins with negative setup slack ("sta"), or by 1
  for every pin ("unweighted", the cheap variant without STA). "sta_peak" multiplies the
  normalized mask by the worst retained pin's criticality for this macro. "sta_mean"
  uses a common multiplier, the mean of those peaks over macros with retained terms.
  Nets with more than
  max_net_pins pins (clock and other high-fanout nets) are skipped.

C (CongestionMask). Routing demand per grid cell is the net's HPWL spread evenly over the
  cells its bounding box covers (RUDY), for every SIGNAL net. Capacity comes from the
  LEF: wire length per unit area is the sum of 1 / pitch over signal layers, derated by
  the global-route layer adjustment. A macro blocks the layers named in the OBS of the
  LEF's block macros (metal1-4 on superblue), so only the rest remain over it. C at a
  candidate position is the demand inside the macro footprint that exceeds that
  over-macro capacity, which is wire that would have to detour around the macro.
"""
import csv
import json
import math
import re
from pathlib import Path

import numpy as np


def lef_capacity(lef_path, adjustment):
    """(capacity per um^2 on all signal layers, capacity over a macro, details)."""
    text = Path(lef_path).read_text()
    pitch = {m.group(1): float(re.search(r"PITCH\s+([\d.]+)", m.group(2)).group(1))
             for m in re.finditer(r"^LAYER (\S+)\n(.*?)^END \1", text, re.M | re.S)
             if re.search(r"TYPE\s+ROUTING", m.group(2))}
    blocked = set()
    for m in re.finditer(r"^MACRO (\S+)\n(.*?)^END \1", text, re.M | re.S):
        if re.search(r"CLASS\s+BLOCK", m.group(2)):
            for obs in re.finditer(r"^\s*OBS\b(.*?)^\s*END\b", m.group(2), re.M | re.S):
                blocked.update(re.findall(r"LAYER\s+(\S+)\s*;", obs.group(1)))
    signal = [l for l in pitch if l != "metal1"]
    full = sum(1 / pitch[l] for l in signal) * (1 - adjustment)
    over = sum(1 / pitch[l] for l in signal if l not in blocked) * (1 - adjustment)
    return full, over, {"pitch_um": pitch, "signal_layers": signal,
                        "macro_blocked_layers": sorted(blocked & set(signal))}


def read_tsv(path):
    with open(path) as f:
        return list(csv.DictReader(f, delimiter="\t"))


def unit_scale(mask):
    mask = mask - mask.min()
    peak = mask.max()
    return mask / peak if peak > 0 else mask


class Guidance:
    def __init__(self, problem, grid, guidance_dir, lef_path, timing_coeff=0.0,
                 congestion_coeff=0.0, timing_mode="sta", layer_adjustment=0.5,
                 max_net_pins=64):
        from utils.read_superblue import get_scaling_ratio
        if timing_mode not in ("sta", "sta_peak", "sta_mean", "unweighted"):
            raise ValueError(f"Unknown timing mode: {timing_mode}")
        self.grid = grid
        self.timing_coeff, self.congestion_coeff = timing_coeff, congestion_coeff
        self.rx, self.ry = problem.ratio_x, problem.ratio_y        # design units per cell
        sx, sy = get_scaling_ratio(problem.database)                # design units per dbu
        gdir = Path(guidance_dir)
        with open(gdir / "design.tsv") as f:
            design = dict(csv.reader(f, delimiter="\t"))
        wns = float(design["wns_ps"])
        if timing_coeff and timing_mode != "unweighted" and not math.isfinite(wns):
            raise ValueError("STA timing guidance requires a finite reference WNS")
        self.timing_mode = timing_mode
        self.record = {"guidance_dir": str(gdir), "timing_coeff": timing_coeff,
                       "congestion_coeff": congestion_coeff, "timing_mode": timing_mode,
                       "layer_adjustment": layer_adjustment, "max_net_pins": max_net_pins,
                       "reference_wns_ps": wns}

        # Timing terms per macro: pin offset from the macro's lower-left, other-pin bbox.
        self.terms = {}
        if timing_coeff:
            kept = critical = 0
            for r in read_tsv(gdir / "macro_pins.tsv"):
                if r["inst"] not in problem.node_info or int(r["net_pins"]) > max_net_pins:
                    continue
                slack = float(r["slack_ps"])
                if timing_mode != "unweighted":
                    if not math.isfinite(slack) or slack >= 0 or wns >= 0:
                        continue
                    weight = min(1.0, slack / wns)
                else:
                    weight = 1.0
                critical += slack < 0
                kept += 1
                t = self.terms.setdefault(r["inst"], [])
                t.append(((float(r["pin_x"]) - float(r["inst_x"])) * sx,
                          (float(r["pin_y"]) - float(r["inst_y"])) * sy,
                          float(r["xmin"]) * sx, float(r["xmax"]) * sx,
                          float(r["ymin"]) * sy, float(r["ymax"]) * sy, weight))
            self.terms = {m: np.array(v) for m, v in self.terms.items()}
            if timing_mode in ("sta_mean", "sta_peak"):
                self.peak_weights = {m: float(a[:, 6].max()) for m, a in self.terms.items()}
                peaks = list(self.peak_weights.values())
                self.mean_peak = float(np.mean(peaks)) if peaks else 0.0
                self.record.update(mean_macro_peak=self.mean_peak,
                                   macro_peak_quartiles=np.percentile(peaks, [0, 25, 50, 75, 100]).tolist()
                                   if peaks else [])
            self.record.update({"timing_terms": kept, "timing_terms_negative_slack": critical,
                                "macros_with_timing_terms": len(self.terms)})

        # Congestion: excess demand over the capacity left above a macro, per grid cell.
        self.excess_sat = None
        if congestion_coeff:
            full, over, cap = lef_capacity(lef_path, layer_adjustment)
            rows = np.loadtxt(gdir / "nets.tsv", delimiter="\t", skiprows=1,
                              usecols=(2, 3, 4, 5), ndmin=2)
            x0, y0, x1, y1 = rows[:, 0] * sx, rows[:, 1] * sy, rows[:, 2] * sx, rows[:, 3] * sy
            i0 = np.clip((x0 / self.rx).astype(int), 0, grid - 1)
            i1 = np.clip((x1 / self.rx).astype(int), 0, grid - 1)
            j0 = np.clip((y0 / self.ry).astype(int), 0, grid - 1)
            j1 = np.clip((y1 / self.ry).astype(int), 0, grid - 1)
            per_cell = ((x1 - x0) + (y1 - y0)) / ((i1 - i0 + 1) * (j1 - j0 + 1))
            diff = np.zeros((grid + 1, grid + 1))
            np.add.at(diff, (i0, j0), per_cell)
            np.add.at(diff, (i1 + 1, j0), -per_cell)
            np.add.at(diff, (i0, j1 + 1), -per_cell)
            np.add.at(diff, (i1 + 1, j1 + 1), per_cell)
            demand = diff.cumsum(0).cumsum(1)[:grid, :grid]          # um of wire per cell
            density = demand / (self.rx * self.ry)                    # um per um^2
            excess = np.maximum(density - over, 0) * self.rx * self.ry
            self.excess_sat = np.zeros((grid + 1, grid + 1))
            self.excess_sat[1:, 1:] = excess.cumsum(0).cumsum(1)
            occupied = density > 0
            self.record.update({
                "nets": int(len(rows)), "capacity_per_um2": full, "capacity_over_macro_per_um2": over,
                **cap, "mean_density_over_capacity": float(density[occupied].mean() / full),
                "cells_over_macro_capacity": float((density > over)[occupied].mean())})
        self.cache = {}

    def timing_mask(self, macro):
        terms = self.terms.get(macro)
        if terms is None:
            return None
        ox = (np.arange(self.grid) + 1) * self.rx                    # write_def origin
        oy = (np.arange(self.grid) + 1) * self.ry
        px = ox[:, None] + terms[None, :, 0]
        py = oy[:, None] + terms[None, :, 1]
        dx = np.maximum(np.maximum(terms[None, :, 2] - px, px - terms[None, :, 3]), 0)
        dy = np.maximum(np.maximum(terms[None, :, 4] - py, py - terms[None, :, 5]), 0)
        w = terms[None, :, 6]
        mask = unit_scale((dx * w).sum(1)[:, None] + (dy * w).sum(1)[None, :])
        if self.timing_mode == "sta_peak":
            return self.peak_weights[macro] * mask
        if self.timing_mode == "sta_mean":
            return self.mean_peak * mask
        return mask

    def congestion_mask(self, size_x, size_y):
        # A macro at grid (x, y) covers cells x+1 .. x+size_x (write_def puts it at (x+1)*ratio).
        g, s = self.grid, self.excess_sat
        lo = np.minimum(np.arange(g) + 1, g)
        hx, hy = np.minimum(lo + size_x, g), np.minimum(lo + size_y, g)
        total = (s[hx][:, hy] - s[lo][:, hy] - s[hx][:, lo] + s[lo][:, lo])
        return unit_scale(total)

    def mask(self, macro, size_x, size_y):
        key = (macro, size_x, size_y)
        if key not in self.cache:
            out = np.zeros((self.grid, self.grid))
            t = self.timing_mask(macro) if self.timing_coeff else None
            if t is not None:
                out += self.timing_coeff * t
            if self.excess_sat is not None:
                out += self.congestion_coeff * self.congestion_mask(size_x, size_y)
            self.cache[key] = out
        return self.cache[key]

    def write_record(self, path):
        Path(path).write_text(json.dumps(self.record, indent=1))
