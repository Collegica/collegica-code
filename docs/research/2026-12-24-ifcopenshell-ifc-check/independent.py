"""Check the article's explanations without IfcOpenShell. Python standard library and NumPy.

Reads the IFC text directly and writes independent.json:
  rooms   stored 'GSA BIM Area' against the room outline grown to the middle of touching walls
  clinic  the same label in the architecture and HVAC files of one building
  plans   the extent of the rooms on each level, to compare with the default SVG drawings
  beams   exact volume (cross-section x length) against the mesh and ifc5d results
Needs the five input files in $VIRTUAL_ENV and quantities.csv in this folder.
"""
import csv, json, os, re
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

root = Path(os.environ["VIRTUAL_ENV"])
TOKEN = re.compile(
    r"\s*(?:('(?:[^']|'')*')|#(\d+)|\.([A-Z0-9_]+)\.|([-+]?\d+\.?\d*(?:[eE][-+]?\d+)?)"
    r"|([A-Z][A-Z0-9_]*)|([(),$*]))"
)
RECORD = re.compile(r"#(\d+)\s*=\s*([A-Z0-9_]+)\s*\(((?:[^';]|'(?:[^']|'')*')*)\)\s*;")


def split(text):
    """One record's arguments: references and numbers as numbers, typed values as (TYPE, [..])."""
    stack, kind = [(None, [])], None
    pos = 0
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            break
        pos = m.end()
        string, ref, enum, number, name, mark = m.groups()
        here = stack[-1][1]
        if string is not None:
            here.append(string[1:-1])
        elif ref or number:
            here.append(int(ref) if ref else float(number))
        elif enum:
            here.append(enum)
        elif name:
            kind = name
        elif mark == "(":
            stack.append((kind, []))
            kind = None
        elif mark == ")":
            k, items = stack.pop()
            stack[-1][1].append((k, items) if k else items)
        elif mark in "$*":
            here.append(None)
    return stack[0][1]


class Model:
    def __init__(self, name):
        text = (root / (name + ".ifc")).read_text(encoding="latin-1")
        self.raw = {int(i): (k, a) for i, k, a in RECORD.findall(text)}
        self.kinds = defaultdict(list)
        for i, (k, _) in self.raw.items():
            self.kinds[k].append(i)

    def __getitem__(self, i):
        return split(self.raw[i][1])

    def kind(self, i):
        return self.raw[i][0]

    def vector(self, i):
        return np.array((list(self[i][0]) + [0, 0])[:3], float)

    def axes(self, i):
        a = self[i]
        flat = self.kind(i) == "IFCAXIS2PLACEMENT2D"
        ref = a[1] if flat else a[2]
        z = self.vector(a[1]) if not flat and a[1] else np.array([0, 0, 1.0])
        x = self.vector(ref) if ref else np.array([1.0, 0, 0])
        z = z / np.linalg.norm(z)
        x = x - z * (x @ z)
        x /= np.linalg.norm(x)
        out = np.eye(4)
        out[:3, :4] = np.c_[x, np.cross(z, x), z, self.vector(a[0])]
        return out

    def placement(self, i):
        parent, rel = self[i][:2]
        return self.placement(parent) @ self.axes(rel) if parent else self.axes(rel)

    def outline(self, i):
        k, a = self.kind(i), self[i]
        if k == "IFCRECTANGLEPROFILEDEF":
            corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            return [(self.axes(a[2]) @ [x * a[3] / 2, y * a[4] / 2, 0, 1])[:2] for x, y in corners]
        if k == "IFCARBITRARYCLOSEDPROFILEDEF" and self.kind(a[2]) == "IFCPOLYLINE":
            return [self.vector(p)[:2] for p in self[a[2]][0]][:-1]

    def body(self, product):
        shape = self[product][6]
        for rep in self[shape][2] if shape else []:
            r = self[rep]
            if r[1] == "Body" and len(r[3]) == 1:
                item = r[3][0]
                while self.kind(item).startswith("IFCBOOLEAN"):
                    item = self[item][1]
                return item if self.kind(item) == "IFCEXTRUDEDAREASOLID" else None

    def prism(self, product):
        """Plan outline and height range of an upright extrusion, or None."""
        item = self.body(product)
        pts = self.outline(self[item][0]) if item else None
        if pts is None:
            return None
        _, where, direction, depth = self[item]
        frame = self.placement(self[product][5]) @ self.axes(where)
        rise = frame[:3, :3] @ self.vector(direction) * depth
        world = np.array([(frame @ [*p, 0, 1])[:3] for p in pts])
        if abs(rise[:2]).sum() > 1e-6:
            return None
        return world[:, :2], sorted((world[0, 2], world[0, 2] + rise[2]))

    def faces(self, product):
        """Plan box and height range of a wall stored as loose faces (the duplex party wall), or None."""
        shape = self[product][6]
        for rep in self[shape][2] if shape else []:
            r = self[rep]
            if r[1] == "Body" and all(self.kind(i) == "IFCFACEBASEDSURFACEMODEL" for i in r[3]):
                seen, queue, pts = set(), list(r[3]), []
                while queue:
                    i = queue.pop()
                    if i in seen:
                        continue
                    seen.add(i)
                    if self.kind(i) == "IFCCARTESIANPOINT":
                        pts.append((self.placement(self[product][5]) @ [*self.vector(i), 1])[:3])
                    else:
                        queue += map(int, re.findall(r"#(\d+)", self.raw[i][1]))
                a, b = np.min(pts, 0), np.max(pts, 0)
                return np.array([[a[0], a[1]], [b[0], a[1]], [b[0], b[1]], [a[0], b[1]]]), [a[2], b[2]]

    def walls(self):
        layers = {}
        for r in self.kinds["IFCRELASSOCIATESMATERIAL"]:
            for e in self[r][4]:
                layers[e] = self[r][5]
        out = []
        for w in self.kinds["IFCWALLSTANDARDCASE"] + self.kinds["IFCWALL"]:
            shape, use = self.prism(w) or self.faces(w), layers.get(w)
            if shape and use and self.kind(use) == "IFCMATERIALLAYERSETUSAGE":
                out.append((sum(self[x][1] for x in self[self[use][0]][0]), *shape))
        return out

    def stored(self, label="GSA BIM Area"):
        out = {}
        for r in self.kinds["IFCRELDEFINESBYPROPERTIES"]:
            a = self[r]
            if self.kind(a[5]) == "IFCELEMENTQUANTITY":
                for q in self[a[5]][5]:
                    if self[q][0] == label:
                        out.update({o: self[q][3] for o in a[4]})
        return out


def area(p):
    p = np.asarray(p, float)
    q = np.roll(p, -1, 0)
    return (p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]).sum() / 2


def to_wall_middle(points, base, walls):
    """Room area plus a strip of half the wall thickness along each touching wall."""
    if area(points) < 0:
        points = points[::-1]
    total, edges = area(points), []
    for p, q in zip(points, np.roll(points, -1, 0)):
        length = np.linalg.norm(q - p)
        along = (q - p) / length
        out = np.array([along[1], -along[0]])
        runs, reached = [], 0
        for thick, shape, (low, high) in walls:
            s, d = (shape - p) @ along, (shape - p) @ out
            if low < base + 0.15 < high and abs(d.min()) < 0.006 and abs(d.max() - thick) < 0.02:
                a, b = max(0, s.min()), min(length, s.max())
                if b - a > 1e-4:
                    runs.append((a, b, thick / 2))
        half = [0, 0]
        for a, b, h in sorted(runs):
            a = max(a, reached)
            if b > a:
                total += (b - a) * h
                reached = b
                half = [h if a < 0.25 else half[0], h if b > length - 0.25 else 0]
        edges.append((along, half))
    for (u, a), (v, b) in zip(edges, edges[1:] + edges[:1]):
        turn = u[0] * v[1] - u[1] * v[0]
        if abs(turn) > 0.5:
            total += turn * a[1] * b[0]
    return total


out = {"rooms": {}, "plans": {}}
numbers = {}
for name in ["Duplex_A_20110907", "Clinic_Architectural", "Clinic_HVAC"]:
    m = Model(name)
    spaces, stored, walls = m.kinds["IFCSPACE"], m.stored(), m.walls()
    shapes = {s: m.prism(s) for s in spaces}
    repeated = Counter(m[s][2] for s in spaces)
    numbers[name] = {
        m[s][2]: (abs(area(shapes[s][0])), stored[s])
        for s in spaces if shapes[s] and s in stored and repeated[m[s][2]] == 1
    }
    if walls:
        err = {
            m[s][2]: 100 * (to_wall_middle(p[0], p[1][0], walls) / stored[s] - 1)
            for s, p in shapes.items() if p and s in stored
        }
        e = np.abs(list(err.values()))
        out["rooms"][name] = dict(
            simple_outline=len(e), within_0_1_pct=int((e < 0.1).sum()), within_1_pct=int((e < 1).sum()),
            walls_used=len(walls), walls_in_file=len(m.kinds["IFCWALLSTANDARDCASE"] + m.kinds["IFCWALL"]),
            largest_misses={k: round(v, 3) for k, v in sorted(err.items(), key=lambda x: -abs(x[1]))[:10]},
        )
        if name.startswith("Duplex"):
            a102 = next(s for s in spaces if m[s][2] == "A102")
            p = shapes[a102]
            out["A102"] = dict(floor=abs(area(p[0])), to_wall_middle=to_wall_middle(p[0], p[1][0], walls), stored=stored[a102])
        levels = {}
        for r in m.kinds["IFCRELAGGREGATES"]:
            a = m[r]
            if m.kind(a[4]) == "IFCBUILDINGSTOREY":
                pts = [shapes[s][0] for s in a[5] if shapes.get(s)]
                if pts:
                    levels[m[a[4]][2]] = np.ptp(np.vstack(pts), 0).round(4).tolist()
        out["plans"][name] = levels

a, h = numbers["Clinic_Architectural"], numbers["Clinic_HVAC"]
pairs = [(a[k], h[k]) for k in a.keys() & h.keys()]
same = [(x, y) for x, y in pairs if abs(x[0] / (y[0] * 1e-6) - 1) < 0.01]
out["clinic"] = dict(
    room_numbers_in_both=len(pairs), same_floor=len(same),
    stored_differs_over_1_pct=sum(abs(x[1] / (y[1] * 1e-6) - 1) > 0.01 for x, y in same),
    room_1EC1=dict(architecture=a["1EC1"], hvac=[v * 1e-6 for v in h["1EC1"]]),
)

m = Model("Clinic_Structural")
beams = {m[b][0]: b for b in m.kinds["IFCBEAM"]}


def section(profile):
    """Exact area of an outline of lines and circular arcs (arcs in 2,000 steps)."""
    pts = []
    for seg in m[m[profile][2]][0]:
        _, sense, curve = m[seg]
        c = m[curve]
        if m.kind(curve) == "IFCPOLYLINE":
            part = [m.vector(p)[:2] for p in c[0]]
        else:
            centre, radius = m[c[0]]
            f = m.axes(centre)
            t1, t2 = (np.radians(next(x[1][0] for x in t if isinstance(x, tuple))) for t in c[1:3])
            turn = (t2 - t1) % (2 * np.pi) if c[3] == "T" else -((t1 - t2) % (2 * np.pi))
            part = [(f @ [radius * np.cos(t), radius * np.sin(t), 0, 1])[:2] for t in np.linspace(t1, t1 + turn, 2001)]
        pts += part if sense == "T" else part[::-1]
    return abs(area(pts))


rows = [r for r in csv.DictReader(open("quantities.csv")) if r["model"] == "Clinic_Structural" and r["measure"] == "NetVolume"]
errs = []
for r in rows:
    item = m.body(beams[r["guid"]]) if r["guid"] in beams else None
    if item and m.kind(m[item][0]) == "IFCARBITRARYCLOSEDPROFILEDEF" and m.kind(m[m[item][0]][2]) == "IFCCOMPOSITECURVE":
        exact = section(m[item][0]) * m[item][3]
        errs.append((r["within_1pct"] == "0", 100 * (float(r["mesh_SI"]) / exact - 1), 100 * (float(r["candidate_SI"]) / exact - 1)))
flagged = np.array([e[1:] for e in errs if e[0]])
out["beams"] = dict(
    compared=len(errs), flagged=len(flagged), mesh_error_pct=sorted({round(e[1], 3) for e in errs}),
    flagged_ifc5d_error_pct=[round(flagged[:, 1].min(), 2), round(flagged[:, 1].max(), 2)],
)
Path("independent.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out, indent=1))
