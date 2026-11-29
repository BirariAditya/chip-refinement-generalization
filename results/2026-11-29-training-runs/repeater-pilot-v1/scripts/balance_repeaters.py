"""Move critical point-to-point inverters to vacant sites between their neighbours.

For the ICCAD 2015 cropped Superblue DEF format. Pin offsets and neighbours come
from extract_repeaters.tcl on this exact DEF. Existing footprints stay reserved
during the search, including the original site of each moved cell.
"""
import argparse
import bisect
import csv
import hashlib
import json
import re
from pathlib import Path

from prepare_openroad_inputs import sha256

ROW = re.compile(r"^ROW \S+ (\S+) (\d+) (\d+) (\w+) DO (\d+) BY 1 STEP (\d+) 0 ;", re.M)
LOCATION = re.compile(r"\+ (PLACED|FIXED|COVER) \( (-?\d+) (-?\d+) \) (\w+) ;")


def lengths(pin, x, y):
    dx, dy = x - pin["x"], y - pin["y"]
    return (abs(pin["driver_x"] - pin["a_x"] - dx) + abs(pin["driver_y"] - pin["a_y"] - dy),
            abs(pin["sink_x"] - pin["o_x"] - dx) + abs(pin["sink_y"] - pin["o_y"] - dy))


def build_occupancy(text, lef, target_names):
    if re.search(r"^(?:BLOCKAGES|REGIONS|GROUPS) [1-9]", text, re.M):
        raise ValueError("This placement contains additional placement constraints")
    dbu = int(re.search(r"^UNITS DISTANCE MICRONS (\d+)", text, re.M)[1])
    sizes = {}
    for m in re.finditer(r"^MACRO (\S+)\s*\n(.*?)^END \1\s*$", lef, re.M | re.S):
        width, height = re.search(r"\bSIZE\s+([\d.]+)\s+BY\s+([\d.]+)", m[2]).groups()
        origin = re.search(r"\bORIGIN\s+([-\d.]+)\s+([-\d.]+)", m[2])
        if origin and any(float(v) != 0 for v in origin.groups()):
            raise ValueError(f"Unsupported nonzero LEF origin on {m[1]}")
        sizes[m[1]] = round(float(width) * dbu), round(float(height) * dbu)
    rows = {}
    for site, x, y, orient, count, pitch in ROW.findall(text):
        if int(y) in rows:
            raise ValueError("Split rows require separate site intervals")
        rows[int(y)] = (int(x), int(pitch), site, orient, bytearray(int(count)))
    ys = sorted(rows)
    if len(ys) != len(re.findall(r"^ROW ", text, re.M)) or len(ys) < 2:
        raise ValueError("Unsupported or missing placement rows")
    height = ys[1] - ys[0]
    if any(b - a != height for a, b in zip(ys, ys[1:])):
        raise ValueError("Nonuniform row pitch")

    start = text.index("\nCOMPONENTS ") + 1
    end = text.index("END COMPONENTS", start)
    component_text = text[start:end]
    declared = int(re.match(r"COMPONENTS (\d+)", component_text)[1])
    targets = {}
    parsed = 0
    for entry in re.finditer(r"^\s*-\s+(\S+)\s+(\S+)([^;]*;)", component_text, re.M):
        loc = LOCATION.search(entry[3])
        if loc is None:
            raise ValueError(f"Unknown placement record for {entry[1]}")
        status, x, y, orient = loc.groups()
        x, y = int(x), int(y)
        w, h = sizes[entry[2]]
        if orient in {"E", "W", "FE", "FW"}:
            w, h = h, w
        # Cover every row and site intersecting the component rectangle.
        for j in range(bisect.bisect_right(ys, y - height), bisect.bisect_left(ys, y + h)):
            rx, step, _, _, occ = rows[ys[j]]
            left, right = max(0, (x-rx)//step), min(len(occ), -((rx-x-w)//step))
            if right > left:
                occ[left:right] = b"\1" * (right-left)
        if entry[1] in target_names and status == "PLACED" and h == height and y in rows:
            offset = start + entry.start(3)
            targets[entry[1]] = (x, y, w, offset + loc.start(2), offset + loc.end(3))
        parsed += 1
    if parsed != declared:
        raise ValueError(f"Read {parsed} of {declared} components")
    return rows, ys, height, targets


def balance(source, lef, pins_file, output, liberty=None, verilog=None):
    text = source.read_text()
    pins = []
    with pins_file.open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            pins.append({k: v if k in {"inst", "in_net", "out_net"} else int(v) for k,v in row.items()})
    rows, ys, height, targets = build_occupancy(text, lef.read_text(), {p["inst"] for p in pins})
    electrical = None
    if liberty is not None:
        from repeater_delay import electrical_terms
        electrical = electrical_terms(pins, verilog, liberty)
    dbu = int(re.search(r"^UNITS DISTANCE MICRONS (\d+)", text, re.M)[1])
    quadratic = 0.5 * 0.002535 * 0.16  # ps/um^2 with the fixed Superblue wire model
    # At fixed total length, the squared-length penalty for imbalance is proportional
    # to the square of the length difference. Work on the most unbalanced cells first.
    pins.sort(key=lambda p: (-abs(lengths(p, p["x"], p["y"])[0] - lengths(p, p["x"], p["y"])[1]), p["inst"]))
    used_nets, changes, moves = set(), [], []
    for pin in pins:
        name = pin["inst"]
        if name not in targets or used_nets.intersection((pin["in_net"], pin["out_net"])):
            continue
        x, y, width, lo, hi = targets[name]
        if (x, y) != (pin["x"], pin["y"]):
            raise ValueError(f"{name}: DEF and timed locations differ")
        old = lengths(pin, x, y)
        old_cost = sum(v*v for v in old)
        if old_cost == 0:
            continue
        ax, ay = x + pin["driver_x"] - pin["a_x"], y + pin["driver_y"] - pin["a_y"]
        bx, by = x + pin["sink_x"] - pin["o_x"], y + pin["sink_y"] - pin["o_y"]
        mid_x, mid_y = (ax+bx)//2, (ay+by)//2
        if electrical is not None:
            if name not in electrical:
                continue
            terms = electrical[name]
            distance = (abs(bx-ax) + abs(by-ay)) / dbu
            if distance == 0:
                continue
            # Minimise mean rising/falling delay on a shortest Manhattan path.
            bias = sum(out_coeff-in_coeff for in_coeff, out_coeff in terms) / len(terms)
            fraction = min(1.0, max(0.0, 0.5 + bias/(4*quadratic*distance)))
            mid_x, mid_y = round(ax+fraction*(bx-ax)), round(ay+fraction*(by-ay))
            def delays(length_pair):
                u, v = (length / dbu for length in length_pair)
                wire = quadratic*(u*u + v*v)
                return [wire + i*u + o*v for i,o in terms]
            old_delays = delays(old)
        best = None
        for ny in ys[bisect.bisect_left(ys, mid_y-8*height):bisect.bisect_right(ys, mid_y+8*height)]:
            rx, pitch, site, orient, occ = rows[ny]
            if (site, orient) != rows[y][2:4] or (ny-y) % (2*height) or width % pitch:
                continue
            cells = width // pitch
            center = (mid_x-rx) // pitch
            for ix in range(max(0, center-64), min(len(occ)-cells, center+64)+1):
                if occ.find(1, ix, ix+cells) != -1:
                    continue
                nx = rx+ix*pitch
                new = lengths(pin, nx, ny)
                if sum(new) > sum(old):
                    continue
                if electrical is None:
                    cost = sum(v*v for v in new)
                    if 100*cost > 85*old_cost:
                        continue
                else:
                    new_delays = delays(new)
                    cost = sum(new_delays)
                    if cost > 0.85*sum(old_delays) or any(a > b for a,b in zip(new_delays, old_delays)):
                        continue
                key = (cost, abs(nx-x)+abs(ny-y), nx, ny, ix, cells, new)
                if best is None or key < best:
                    best = key
        if best is None:
            continue
        _, _, nx, ny, ix, cells, new = best
        rows[ny][4][ix:ix+cells] = b"\1"*cells
        used_nets.update((pin["in_net"], pin["out_net"]))
        changes.append((lo, hi, f"{nx} {ny}"))
        moves.append(dict(inst=name, old=[x,y], new=[nx,ny], lengths_before=old, lengths_after=new,
                          nets=[pin["in_net"], pin["out_net"]]))
        if len(moves) == 512:
            break
    cursor, digest = 0, hashlib.sha256()
    with output.open("xb") as f:
        for lo, hi, coords in sorted(changes):
            chunk = (text[cursor:lo]+coords).encode()
            f.write(chunk)
            digest.update(chunk)
            cursor = hi
        tail = text[cursor:].encode()
        f.write(tail)
        digest.update(tail)
    return dict(input_def_sha256=sha256(source), output_def_sha256=digest.hexdigest(),
                guidance_sha256=sha256(pins_file), eligible=len(pins), moved=len(moves), moves=moves,
                model="geometric" if electrical is None else "liberty_elmore",
                modelled=len(pins) if electrical is None else len(electrical))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "lef", "repeaters", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--liberty", type=Path)
    parser.add_argument("--verilog", type=Path)
    args = parser.parse_args()
    if bool(args.liberty) != bool(args.verilog):
        parser.error("Supply --liberty and --verilog together for electrical balancing")
    result = balance(args.source, args.lef, args.repeaters, args.output, args.liberty, args.verilog)
    args.output.with_suffix(".json").write_text(json.dumps(result, indent=1)+"\n")
    print(f"Moved {result['moved']} of {result['eligible']} eligible repeaters")
