"""Make ICCAD 2015 Superblue LEF/DEF readable by OpenROAD global routing.

The contest LEF declares routing layers only. OpenROAD's router needs a complete
layer stack, so this script inserts one CUT layer between each pair of adjacent
routing layers and one DEFAULT via per cut. Routing layers, pitches, widths,
directions, sites and cell macros are copied unchanged, so routing capacity is
not altered. The DEF declares TRACKS on layers the LEF lacks (metal7-9, and
metal5-9 for superblue18); those lines are dropped and all others are copied.
With --verilog, DEF components absent from the netlist (the pinless block_*_0
obstruction macros, e.g. 3,294 on superblue4) are appended to a copy of the netlist as
unconnected instances, so OpenROAD keeps them as routing and placement blockages
instead of skipping them. With --floorplan-def, the placed DEF's COMPONENTS are put back
into the contest DEF's die, rows, tracks and IO pins (MaskRegulate crops the die to its
compressed placement canvas; see restore_floorplan).

Every change is recorded in a JSON sidecar written next to the outputs.

Usage:
    python prepare_openroad_inputs.py --lef in.lef --def in.def [--verilog in.v]
        [--floorplan-def contest.def] --out-dir dir
"""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def patch_lef(src, dst):
    text = Path(src).read_text()
    blocks = list(re.finditer(r"^LAYER (\S+)\n(.*?)^END \1\s*$", text, re.M | re.S))
    routing = []
    for b in blocks:
        body = b.group(2)
        if not re.search(r"TYPE\s+ROUTING", body):
            raise ValueError(f"unexpected non-routing layer {b.group(1)}; tech already patched?")
        width = float(re.search(r"WIDTH\s+([\d.]+)", body).group(1))
        routing.append((b.group(1), width, b))
    if not routing:
        raise ValueError("no LAYER blocks found")

    cuts, vias = [], []
    out, cursor = [], 0
    for i, (name, width, b) in enumerate(routing):
        out.append(text[cursor:b.end()])
        cursor = b.end()
        if i + 1 < len(routing):
            upper, upper_width = routing[i + 1][0], routing[i + 1][1]
            cut = f"via{i + 1}"
            # Square cut no wider than the narrower adjacent wire; enclosures equal the cut.
            half = round(min(width, upper_width) / 2, 4)
            out.append(f"\n\nLAYER {cut}\n  TYPE CUT ;\nEND {cut}")
            rect = f"    RECT {-half} {-half} {half} {half} ;\n"
            vias.append(f"VIA {cut}_default DEFAULT\n  LAYER {name} ;\n{rect}"
                        f"  LAYER {cut} ;\n{rect}  LAYER {upper} ;\n{rect}END {cut}_default\n")
            cuts.append({"cut": cut, "between": [name, upper], "half_size_um": half})
    out.append("\n\n" + "\n".join(vias))
    out.append(text[cursor:])
    Path(dst).write_text("".join(out))
    return {"routing_layers": [r[0] for r in routing], "inserted_cuts": cuts,
            "inserted_vias": [c["cut"] + "_default" for c in cuts]}


PIN_LOC = re.compile(r"\+ (FIXED|PLACED) \( (-?\d+) (-?\d+) \) (\S+)")
PIN_RECT = re.compile(r"\+ LAYER \S+ \( (-?\d+) (-?\d+) \) \( (-?\d+) (-?\d+) \)")


def move_pin_inside(record, die):
    """Shift an N-oriented IO pin whose shape has no area inside the die by the minimum
    amount that puts the shape inside (e.g. superblue iccad_clk sits on the top edge with
    its shape pointing outward, which OpenROAD's router rejects as GRT-0209)."""
    loc, rect = PIN_LOC.search(record), PIN_RECT.search(record)
    if not loc or not rect or loc.group(4) != "N":
        return record, None
    x, y = int(loc.group(2)), int(loc.group(3))
    lx, ly, ux, uy = (int(v) for v in rect.groups())
    ax0, ay0, ax1, ay1 = x + lx, y + ly, x + ux, y + uy
    if min(ax1, die[2]) > max(ax0, die[0]) and min(ay1, die[3]) > max(ay0, die[1]):
        return record, None
    dx = max(die[0] - ax0, 0) - max(ax1 - die[2], 0)
    dy = max(die[1] - ay0, 0) - max(ay1 - die[3], 0)
    moved = record[:loc.start(2)] + f"{x + dx} {y + dy}" + record[loc.end(3):]
    return moved, {"from": [x, y], "to": [x + dx, y + dy]}


PIN_LAYER = re.compile(r"\+ LAYER (\S+)")


def separate_stacked_pin(record, seen, die):
    """Nudge an IO pin that sits at the same location and layer as an earlier one. The
    router rejects such pins (GRT-0031, then GRT-0080); superblue10's contest DEF stacks
    over a thousand of them. The pin moves along its nearest die edge in steps of twice
    its shape, to the first free spot that keeps it inside the die."""
    loc, rect, layer = PIN_LOC.search(record), PIN_RECT.search(record), PIN_LAYER.search(record)
    if not loc or not rect or not layer:
        return record, None
    x, y = int(loc.group(2)), int(loc.group(3))
    lx, ly, ux, uy = (int(v) for v in rect.groups())
    key = (x, y, layer.group(1))
    if key not in seen:
        seen.add(key)
        return record, None
    along_y = min(x - die[0], die[2] - x) < min(y - die[1], die[3] - y)
    step = 2 * (uy - ly) if along_y else 2 * (ux - lx)
    for k in range(1, 10000):
        for s in (k, -k):
            nx, ny = (x, y + s * step) if along_y else (x + s * step, y)
            if die[0] <= nx <= die[2] and die[1] <= ny <= die[3] and (nx, ny, key[2]) not in seen:
                seen.add((nx, ny, key[2]))
                moved = record[:loc.start(2)] + f"{nx} {ny}" + record[loc.end(3):]
                return moved, {"from": [x, y], "to": [nx, ny], "reason": "stacked"}
    raise ValueError(f"no free position for stacked pin at {key}")


def def_sections(path):
    """(text before COMPONENTS, COMPONENTS section, text after END COMPONENTS)."""
    text = Path(path).read_text()
    start = text.index("\nCOMPONENTS ") + 1
    end = text.index("END COMPONENTS\n", start) + len("END COMPONENTS\n")
    return text[:start], text[start:end], text[end:]


def restore_floorplan(placed, floorplan, dst):
    """Write the placed DEF's COMPONENTS inside the floorplan (contest) DEF's die, rows,
    tracks, IO pins and special nets.

    MaskRegulate's write_def and the DREAMPlace runs it drives keep original coordinates
    but crop DIEAREA and ROWs to the compressed placement canvas (superblue4: die
    10452000 x 5822000 instead of 11336920 x 6299640, 1700 of 1840 rows), which leaves
    4,681 of 6,623 IO pins outside the die. Only the canvas is cropped, so putting the
    components back in the contest floorplan evaluates the same placement on the real die.
    """
    head, _, tail = def_sections(floorplan)
    p_head, comps, p_tail = def_sections(placed)
    die = [int(v) for v in re.findall(r"-?\d+", re.search(r"^DIEAREA.*$", head, re.M).group(0))]
    outside = 0
    for m in re.finditer(r"\+ (?:FIXED|PLACED) \( (-?\d+) (-?\d+) \)", comps):
        x, y = int(m.group(1)), int(m.group(2))
        outside += not (die[0] <= x < die[2] and die[1] <= y < die[3])
    if outside:
        raise ValueError(f"{outside} placed components lie outside the floorplan die")

    def pins(text):
        found = re.search(r"^PINS .*?^END PINS", text, re.M | re.S)
        return " ".join(found.group(0).split()) if found else ""

    Path(dst).write_text(head + comps + tail)
    return {"floorplan_def": str(floorplan),
            "placed_diearea": re.search(r"^DIEAREA (.*);", p_head, re.M).group(1).strip(),
            "floorplan_diearea": re.search(r"^DIEAREA (.*);", head, re.M).group(1).strip(),
            "placed_rows": len(re.findall(r"^ROW ", p_head, re.M)),
            "floorplan_rows": len(re.findall(r"^ROW ", head, re.M)),
            "placed_pins_identical": pins(p_tail) == pins(tail),
            "components": len(re.findall(r"^\s*- ", comps, re.M))}


def filter_def(src, dst, layers):
    dropped, moved, separated, seen = [], {}, {}, set()
    die, in_pins, record = None, False, []
    with open(src) as fin, open(dst, "w") as fout:
        for line in fin:
            if line.startswith("DIEAREA"):
                die = [int(v) for v in re.findall(r"-?\d+", line)]
            elif line.startswith("TRACKS"):
                layer = line.split()[8]
                if layer not in layers:
                    dropped.append(line.strip())
                    continue
            elif line.startswith("PINS"):
                in_pins = True
            elif line.startswith("END PINS"):
                in_pins = False
            elif in_pins:
                record.append(line)
                if line.rstrip().endswith(";"):
                    text, change = move_pin_inside("".join(record), die)
                    if change:
                        moved[re.search(r"-\s+(\S+)", text).group(1)] = change
                    text, change = separate_stacked_pin(text, seen, die)
                    if change:
                        separated[re.search(r"-\s+(\S+)", text).group(1)] = change
                    fout.write(text)
                    record = []
                continue
            fout.write(line)
    return {"dropped_tracks": dropped, "moved_pins": moved, "separated_pins": separated}


def def_components(path):
    """(instance, cell) for every DEF component; entries may span several lines."""
    inside = False
    with open(path) as f:
        for line in f:
            if line.startswith("COMPONENTS"):
                inside = True
            elif line.startswith("END COMPONENTS"):
                return
            elif inside and line.lstrip().startswith("-"):
                tok = line.split()
                yield tok[1], tok[2]


def add_missing_instances(src, dst, def_path):
    instances = set()
    with open(src) as f:
        for line in f:
            if " ( ." in line or " ( )" in line:
                instances.add(line.split()[1])
    missing = [(inst, cell) for inst, cell in def_components(def_path) if inst not in instances]
    with open(src) as fin, open(dst, "w") as fout:
        lines = fin.readlines()
        end = max(i for i, l in enumerate(lines) if l.strip() == "endmodule")
        fout.writelines(lines[:end])
        fout.write("// added by prepare_openroad_inputs.py: DEF-only obstruction macros\n")
        fout.writelines(f"{cell} {inst} ( );\n" for inst, cell in missing)
        fout.writelines(lines[end:])
    return {"netlist_instances": len(instances), "added_instances": len(missing),
            "added_by_cell": dict(collections.Counter(c for _, c in missing))}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lef", required=True)
    parser.add_argument("--def", dest="def_", required=True)
    parser.add_argument("--verilog")
    parser.add_argument("--floorplan-def",
                        help="contest DEF whose die, rows, tracks and pins replace the placed DEF's")
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    lef_out, def_out = out / Path(args.lef).name, out / Path(args.def_).name

    record = {"lef": patch_lef(args.lef, lef_out)}
    def_src, inputs = args.def_, [args.lef, args.def_]
    if args.floorplan_def:
        def_src = out / ("floorplan_restored_" + Path(args.def_).name)
        record["floorplan"] = restore_floorplan(args.def_, args.floorplan_def, def_src)
        inputs.append(args.floorplan_def)
    record["def"] = filter_def(def_src, def_out, set(record["lef"]["routing_layers"]))
    if args.floorplan_def:
        Path(def_src).unlink()
    outputs = [lef_out, def_out]
    if args.verilog:
        v_out = out / Path(args.verilog).name
        record["verilog"] = add_missing_instances(args.verilog, v_out, args.def_)
        inputs.append(args.verilog)
        outputs.append(v_out)
    record["inputs"] = {str(p): sha256(p) for p in inputs}
    record["outputs"] = {str(p): sha256(p) for p in outputs}
    (out / "openroad_input_changes.json").write_text(json.dumps(record, indent=1))
    print(json.dumps({k: v for k, v in record.items() if k in ("lef", "verilog", "floorplan")},
                     indent=1))
    print(f"dropped {len(record['def']['dropped_tracks'])} TRACKS lines")


if __name__ == "__main__":
    main()
