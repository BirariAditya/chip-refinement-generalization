"""Two-wire Elmore model for the ICCAD 2015 late Liberty (ps, fF, kOhm)."""
import re


def electrical_terms(pins, verilog, liberty):
    wanted = {p[k] for p in pins for k in ("in_net", "out_net")}
    terminals = {net: [] for net in wanted}
    # The contest netlist writes one named-pin instance per line. Check all
    # resolved endpoints against the two-terminal topology extracted by OpenDB.
    with verilog.open() as f:
        for line in f:
            if " ( ." not in line:
                continue
            master, inst = line.split(None, 2)[:2]
            for pin, net in re.findall(r"\.(\w+)\((\w+)\)", line):
                if net in terminals:
                    terminals[net].append((master, inst, pin))
    masters = {m for endpoints in terminals.values() for m, _, _ in endpoints}
    slopes, caps = {}, {}
    text = liberty.read_text()
    if not re.search(r'time_unit\s*:\s*"1ps"', text) or not re.search(
            r"capacitive_load_unit\s*\(\s*1\s*,\s*ff\s*\)", text, re.I):
        raise ValueError("Expected the ICCAD 2015 ps/fF timing model")
    for cell in re.finditer(r'/\* Begin cell: (\w+) \*/(.*?)/\* End cell:', text, re.S):
        if cell[1] not in masters:
            continue
        for pin in re.finditer(r'\bpin\s*\("(\w+)"\)\s*\{(.*?)/\* End pin \*/', cell[2], re.S):
            key = (cell[1], pin[1])
            cap = re.search(r'\bcapacitance\s*:\s*([\d.]+)', pin[2])
            if cap:
                caps[key] = float(cap[1])
            for table in re.finditer(r'\bcell_(rise|fall)\s*\([^)]*\)\s*\{([^}]+)\}', pin[2]):
                def axis(index):
                    return list(map(float, re.search(r'index_' + index + r'\s*\("([^"]+)"', table[2])[1].split(",")))
                loads, slews = axis("1"), axis("2")
                col = min(range(len(slews)), key=lambda i: abs(slews[i] - 50.0))
                values = re.findall(r'"([^"]+)"', table[2].split("values", 1)[1])
                top, prev = (float(row.split(",")[col]) for row in (values[-1], values[-2]))
                slope = (top-prev)/(loads[-1]-loads[-2])
                if slope > 0:
                    arc = (key, table[1])
                    slopes[arc] = max(slope, slopes.get(arc, 0))

    result = {}
    r, c = 0.002535, 0.16
    for p in pins:
        name = p["inst"]
        def split_net(net, expected_pin):
            ends = terminals[net]
            own = [(m, pin) for m, inst, pin in ends if inst == name and pin == expected_pin]
            other = [(m, pin) for m, inst, pin in ends if inst != name]
            if len(ends) != 2 or len(own) != 1 or len(other) != 1:
                raise ValueError(f"{name}/{expected_pin}: unexpected terminals on {net}")
            return own[0], other[0]
        a, driver = split_net(p["in_net"], "a")
        o, sink = split_net(p["out_net"], "o")
        if a not in caps or sink not in caps:
            continue
        # Each polarity uses the opposite transition on the inverter output.
        if all((key, edge) in slopes for key in (driver, o) for edge in ("rise", "fall")):
            result[name] = [(c*slopes[driver, e]+r*caps[a], c*slopes[o, opp]+r*caps[sink])
                            for e, opp in (("rise","fall"), ("fall","rise"))]
    return result
