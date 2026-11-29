"""Compare component locations of placed DEFs against the contest DEF."""
import re, sys, collections

def read(path):
    die, comps, rows = None, {}, 0
    inside = False
    cur = None
    with open(path) as f:
        for line in f:
            if line.startswith("DIEAREA"):
                die = [int(v) for v in re.findall(r"-?\d+", line)]
            elif line.startswith("ROW"):
                rows += 1
            elif line.startswith("COMPONENTS"):
                inside = True
            elif line.startswith("END COMPONENTS"):
                inside = False
            elif inside:
                t = line.split()
                if t and t[0] == "-":
                    cur = (t[1], t[2])
                m = re.search(r"\+ (FIXED|PLACED) \( (-?[\d.]+) (-?[\d.]+) \)", line)
                if m and cur:
                    comps[cur[0]] = (cur[1], m.group(1), float(m.group(2)), float(m.group(3)))
    return die, rows, comps

ref_die, ref_rows, ref = read(sys.argv[1])
print("contest", ref_die, ref_rows, len(ref))
for path in sys.argv[2:]:
    die, rows, c = read(path)
    print("==", path.split("/")[-1], die, rows, len(c))
    maxx = max(v[2] for v in c.values()); maxy = max(v[3] for v in c.values())
    print(" max comp origin", maxx, maxy, "non-integer coords",
          sum(1 for v in c.values() if v[2] != int(v[2]) or v[3] != int(v[3])))
    moved = collections.Counter(); same = collections.Counter()
    for name, (cell, st, x, y) in ref.items():
        if st != "FIXED":
            continue
        o = c.get(name)
        if o is None:
            moved["missing"] += 1
        elif (o[2], o[3]) == (x, y):
            same[cell.split("_")[0]] += 1
        else:
            moved[cell.split("_")[0]] += 1
    print(" contest-FIXED unchanged", dict(same), "moved", dict(moved))
    print(" status", collections.Counter(v[1] for v in c.values()))
