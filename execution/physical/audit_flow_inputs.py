"""Static compatibility audit of the ICCAD 2015 Superblue inputs for a physical flow.

Streams every design straight out of the official archive (nothing is extracted) and
records what a placement -> global route -> STA flow can and cannot use:
technology layers, vias, sites, macro classes, DEF tracks/rows/components/nets,
SDC commands, Liberty units/cells, parasitic files, and cross-file name consistency.

Usage:
    python execution/physical/audit_flow_inputs.py --archive <iccad2015.ot.zip> --output <dir>
"""
import argparse
import collections
import io
import json
import re
import zipfile
from pathlib import Path

DESIGNS = ["superblue1", "superblue3", "superblue4", "superblue5",
           "superblue7", "superblue10", "superblue16", "superblue18"]


def lines(archive, name):
    with archive.open(name) as raw:
        yield from io.TextIOWrapper(raw, encoding="utf-8", errors="replace")


def audit_lef(archive, name):
    layers, vias, sites, macros = [], [], [], {}
    block, block_name, current = None, None, None
    units = None
    for line in lines(archive, name):
        tok = line.split()
        if not tok:
            continue
        key = tok[0]
        if block is None:
            if key == "LAYER":
                block, block_name = "LAYER", tok[1]
                current = {"name": tok[1]}
            elif key == "VIA":
                block, block_name = "VIA", tok[1]
                vias.append(tok[1])
            elif key == "VIARULE":
                block, block_name = "VIARULE", tok[1]
                vias.append("rule:" + tok[1])
            elif key == "SITE":
                block, block_name = "SITE", tok[1]
                current = {"name": tok[1]}
            elif key == "MACRO":
                block, block_name = "MACRO", tok[1]
                current = {"class": None, "size": None, "pins": 0}
            elif key == "DATABASE":
                units = float(tok[2])
            continue
        if key == "END" and len(tok) > 1 and tok[1] == block_name:
            if block == "LAYER":
                layers.append(current)
            elif block == "SITE":
                sites.append(current)
            elif block == "MACRO":
                macros[block_name] = current
            block, block_name, current = None, None, None
            continue
        if block == "LAYER" and key in ("TYPE", "DIRECTION", "PITCH", "WIDTH", "SPACING",
                                        "RESISTANCE", "CAPACITANCE", "EDGECAPACITANCE"):
            current[key.lower()] = " ".join(tok[1:]).rstrip(" ;")
        elif block == "SITE" and key in ("SIZE", "CLASS"):
            current[key.lower()] = " ".join(tok[1:]).rstrip(" ;")
        elif block == "MACRO":
            if key == "CLASS":
                current["class"] = " ".join(tok[1:]).rstrip(" ;")
            elif key == "SIZE":
                current["size"] = [float(tok[1]), float(tok[3])]
            elif key == "PIN":
                current["pins"] += 1
    classes = collections.Counter(m["class"] for m in macros.values())
    routing = [l for l in layers if l.get("type", "").upper() == "ROUTING"]
    cut = [l for l in layers if l.get("type", "").upper() == "CUT"]
    return {
        "database_units_per_micron": units,
        "routing_layers": routing,
        "cut_layer_count": len(cut),
        "via_definitions": len(vias),
        "layers_with_resistance": sum("resistance" in l for l in routing),
        "layers_with_capacitance": sum("capacitance" in l for l in routing),
        "sites": sites,
        "macro_count": len(macros),
        "macro_classes": dict(classes),
        "block_macros": {k: v for k, v in macros.items()
                         if (v["class"] or "").upper().startswith("BLOCK")},
        "_macro_names": set(macros),
    }


SECTION = re.compile(r"^(COMPONENTS|PINS|NETS|SPECIALNETS|BLOCKAGES|VIAS|REGIONS|GROUPS)\s+(\d+)")


def audit_def(archive, name):
    out = {"sections": {}, "rows": 0, "tracks": [], "gcellgrid_lines": 0,
           "component_status": collections.Counter(), "component_cells": collections.Counter()}
    section = None
    for line in lines(archive, name):
        s = line.strip()
        if not s:
            continue
        m = SECTION.match(s)
        if m:
            section = m.group(1)
            out["sections"][section] = int(m.group(2))
            continue
        if s.startswith("END ") and s.split()[1] == section:
            section = None
            continue
        if section == "COMPONENTS":
            if s.startswith("-"):
                tok = s.split()
                out["component_cells"][tok[2]] += 1
            for status in ("PLACED", "FIXED", "UNPLACED", "COVER"):
                if status in s:
                    out["component_status"][status] += 1
            continue
        if section is not None:
            continue
        if s.startswith("UNITS DISTANCE MICRONS"):
            out["units_per_micron"] = float(s.split()[3])
        elif s.startswith("DIEAREA"):
            nums = [int(x) for x in re.findall(r"-?\d+", s)]
            out["diearea_dbu"] = nums
        elif s.startswith("ROW "):
            out["rows"] += 1
        elif s.startswith("TRACKS"):
            tok = s.split()
            out["tracks"].append({"axis": tok[1], "start": int(tok[2]), "count": int(tok[4]),
                                  "step": int(tok[6]), "layer": tok[8]})
        elif s.startswith("GCELLGRID"):
            out["gcellgrid_lines"] += 1
    out["component_status"] = dict(out["component_status"])
    return out


def audit_sdc(archive, name):
    commands = collections.Counter()
    clocks = []
    for line in lines(archive, name):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        commands[s.split()[0]] += 1
        if s.startswith("create_clock"):
            period = re.search(r"-period\s+([\d.]+)", s)
            port = re.search(r"get_ports\s+\{?(\S+?)\}?\]", s)
            clocks.append({"period": float(period.group(1)) if period else None,
                           "port": port.group(1) if port else None})
    return {"commands": dict(commands), "clocks": clocks}


def audit_lib(archive, name):
    out = {"cells": set(), "units": {}, "wire_load_models": 0, "operating_conditions": []}
    for line in lines(archive, name):
        s = line.strip()
        m = re.match(r'cell\s*\(\s*"?([^")]+)"?\s*\)', s)
        if m:
            out["cells"].add(m.group(1))
            continue
        for unit in ("time_unit", "capacitive_load_unit", "pulling_resistance_unit",
                     "voltage_unit", "current_unit"):
            if s.startswith(unit):
                out["units"][unit] = s.split(unit, 1)[1].strip(" :;")
        if s.startswith("wire_load"):
            out["wire_load_models"] += 1
        m = re.match(r'operating_conditions\s*\(\s*"?([^")]+)', s)
        if m:
            out["operating_conditions"].append(m.group(1))
    return out


def audit_design(archive, design, members):
    files = {Path(n).name: archive.getinfo(n).file_size
             for n in members if n.startswith(design + "/") and not n.endswith("/")}
    manifest = archive.read(f"{design}/{design}.iccad2015").decode().split()
    lef = audit_lef(archive, f"{design}/{design}.lef")
    deff = audit_def(archive, f"{design}/{design}.def")
    sdc = audit_sdc(archive, f"{design}/{design}.sdc")
    early = audit_lib(archive, f"{design}/{design}_Early.lib")
    late = audit_lib(archive, f"{design}/{design}_Late.lib")

    lef_layers = {l["name"] for l in lef["routing_layers"]}
    track_layers = sorted({t["layer"] for t in deff["tracks"]})
    used_cells = set(deff["component_cells"])
    block_names = set(lef["block_macros"])
    lef_macros = lef.pop("_macro_names")
    block_instances = sum(c for cell, c in deff["component_cells"].items() if cell in block_names)

    issues = []
    undefined_tracks = sorted(set(track_layers) - lef_layers)
    if undefined_tracks:
        issues.append(f"DEF TRACKS reference layers absent from LEF: {undefined_tracks}")
    if lef["cut_layer_count"] == 0 or lef["via_definitions"] == 0:
        issues.append("LEF has no cut layers/vias: detailed routing and via-aware layer "
                      "assignment are impossible; only global-route metrics are attainable")
    if lef["layers_with_resistance"] == 0:
        issues.append("LEF has no per-layer RC: STA parasitics need explicit set_wire_rc")
    if not any(n.endswith(".spef") for n in files):
        issues.append("no SPEF: timing must use estimated (placement/global-route) parasitics")
    if "NETS" not in deff["sections"]:
        issues.append("DEF has no NETS section: connectivity must come from the Verilog netlist")
    missing_lef = sorted(used_cells - lef_macros)
    if missing_lef:
        issues.append(f"{len(missing_lef)} DEF cell types missing from LEF")
    missing_lib = sorted((used_cells - block_names) - late["cells"])
    if missing_lib:
        issues.append(f"{len(missing_lib)} non-block DEF cell types missing from Late Liberty")
    if early["cells"] != late["cells"]:
        issues.append("Early and Late Liberty cell sets differ")

    dbu = deff.get("units_per_micron") or 1
    die = deff.get("diearea_dbu", [0, 0, 0, 0])
    return {
        "design": design,
        "archive_manifest": manifest,
        "file_bytes": files,
        "lef": {**lef, "block_macros": {k: v["size"] for k, v in lef["block_macros"].items()}},
        "def": {**{k: v for k, v in deff.items() if k != "component_cells"},
                "die_um": [die[2] / dbu - die[0] / dbu, die[3] / dbu - die[1] / dbu],
                "distinct_cell_types": len(used_cells),
                "block_macro_instances": block_instances,
                "track_layers": track_layers},
        "sdc": sdc,
        "liberty": {"early_cells": len(early["cells"]), "late_cells": len(late["cells"]),
                    "units": late["units"], "wire_load_models": late["wire_load_models"],
                    "operating_conditions": late["operating_conditions"],
                    "block_macros_with_timing": sorted(block_names & late["cells"])},
        "issues": issues,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--archive", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--designs", nargs="*", default=DESIGNS)
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(args.archive) as archive:
        members = archive.namelist()
        report = []
        for design in args.designs:
            print("auditing", design, flush=True)
            report.append(audit_design(archive, design, members))

    (out / "flow_input_audit.json").write_text(json.dumps(report, indent=1, default=sorted), encoding="utf-8")
    rows = ["| Design | Die (µm) | Components | Block instances | Nets | Routing layers | Track layers | Clock period (ps) | SPEF | Issues |",
            "| --- | --- | ---: | ---: | ---: | --- | --- | ---: | --- | ---: |"]
    for r in report:
        d = r["def"]
        rows.append("| {} | {:.0f} × {:.0f} | {:,} | {:,} | {} | {} | {} | {} | {} | {} |".format(
            r["design"], *d["die_um"], d["sections"].get("COMPONENTS", 0), d["block_macro_instances"],
            f"{d['sections']['NETS']:,}" if "NETS" in d["sections"] else "none",
            ",".join(l["name"] for l in r["lef"]["routing_layers"]), ",".join(d["track_layers"]),
            "/".join(str(c["period"]) for c in r["sdc"]["clocks"]),
            "yes" if any(n.endswith(".spef") for n in r["file_bytes"]) else "no", len(r["issues"])))
    (out / "flow_input_audit.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("\n".join(rows))
    for r in report:
        print(r["design"], *r["issues"], sep="\n  - ")


if __name__ == "__main__":
    main()
