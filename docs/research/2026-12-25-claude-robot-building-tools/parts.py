"""The arm's four plastic parts as CAD, plus the exact answers a description must match.

Every shape is made of flat faces and round holes, so each volume, centre of mass and inertia
is also worked out by hand formula (boxes and cylinders). The two must agree or this stops.
Usage: python parts.py OUTDIR      writes *.step (millimetres) and truth.json (SI units)
"""
import json, sys
from pathlib import Path
import numpy as np
import build123d as bd

RHO = 1240.0                      # kg/m3, solid PLA
L1, L2 = 120.0, 100.0             # mm between joint axes
Z1, Z2 = 136.0, 150.0             # mm, mid-height of each bar above the table

def box(sx, sy, sz, at=(0, 0, 0)):
    return ("box", np.array([sx, sy, sz], float), np.array(at, float))
def cyl(r, h, at=(0, 0, 0)):
    return ("cyl", np.array([r, h], float), np.array(at, float))

# (adds, cuts, where the part's own origin sits in the assembled arm at zero pose)
PARTS = {
    "link1": ([box(150, 30, 12, (60, 0, 0))],
              [cyl(4, 12), cyl(4, 12, (120, 0, 0)), box(30, 14, 12, (35, 0, 0))], (0, 0, Z1)),
    # link2 is drawn about the middle of the bar, not about its joint, as many CAD parts are
    "link2": ([box(126, 26, 12)], [cyl(4, 12, (-50, 0, 0)), cyl(5, 12, (50, 0, 0))], (L1 + 50, 0, Z2)),
    "carriage": ([box(18, 60, 14), box(6, 6, 75, (0, 0, 44.5))], [], (L1 + L2, 0, 112)),
    "finger": ([box(16, 6, 46, (0, 0, -23))], [], None),
}
FINGERS = {"finger_left": (L1 + L2, 23.0, 105.0), "finger_right": (L1 + L2, -23.0, 105.0)}
# lift = 0: finger ends are 59 mm above the table. The lift goes down 55 mm to 4 mm.

def props(kind, s, c):
    if kind == "box":
        v = s.prod(); i = v / 12 * np.array([s[1]**2 + s[2]**2, s[0]**2 + s[2]**2, s[0]**2 + s[1]**2])
    else:
        r, h = s; v = np.pi * r * r * h
        i = v * np.array([(3*r*r + h*h) / 12, (3*r*r + h*h) / 12, r*r / 2])
    return v, c, np.diag(i)

def by_hand(adds, cuts):
    items = [(1, *props(*a)) for a in adds] + [(-1, *props(*c)) for c in cuts]
    v = sum(s * x for s, x, _, _ in items)
    com = sum(s * x * c for s, x, c, _ in items) / v
    I = sum(s * (i + x * ((c - com) @ (c - com) * np.eye(3) - np.outer(c - com, c - com)))
            for s, x, c, i in items)
    return v, com, I

def solid(adds, cuts):
    mk = lambda k, s, c: bd.Pos(*c) * (bd.Box(*s) if k == "box" else bd.Cylinder(s[0], s[1]))
    p = mk(*adds[0])
    for a in adds[1:]: p += mk(*a)
    for c in cuts: p -= mk(*c)
    return p

def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    truth = {"density_kg_m3": RHO, "links": {}}
    for name, (adds, cuts, at) in PARTS.items():
        s = solid(adds, cuts); v, com, I = by_hand(adds, cuts)
        assert len(s.solids()) == 1 and s.is_valid
        assert abs(s.volume / v - 1) < 1e-6, (name, s.volume, v)
        assert np.allclose(tuple(s.center(bd.CenterOf.MASS)), com, atol=1e-6)
        K = np.array(s.solids()[0].matrix_of_inertia)
        assert np.allclose(K, I, rtol=1e-6, atol=1e-3 * I.max()), (name, K, I)
        bd.export_step(s, str(out / f"{name}.step"))
        bb = s.bounding_box()
        places = {name: at} if at else FINGERS
        for link, o in places.items():
            o = np.array(o)
            truth["links"][link] = {
                "mass_kg": RHO * v * 1e-9, "com_m": ((com + o) * 1e-3).tolist(),
                "inertia_kg_m2": (RHO * I * 1e-15).tolist(),
                "aabb_m": [((np.array(tuple(bb.min)) + o) * 1e-3).tolist(), ((np.array(tuple(bb.max)) + o) * 1e-3).tolist()]}
    truth["joints"] = {
        "shoulder": dict(type="hinge", axis=[0, 0, 1], range=[-2.0943951, 2.0943951], moves="link1"),
        "elbow": dict(type="hinge", axis=[0, 0, 1], range=[-2.6179939, 2.6179939], moves="link2"),
        "lift": dict(type="slide", axis=[0, 0, 1], range=[-0.055, 0.0], moves="carriage"),
        "grip_left": dict(type="slide", axis=[0, -1, 0], range=[0.0, 0.014], moves="finger_left"),
        "grip_right": dict(type="slide", axis=[0, 1, 0], range=[0.0, 0.014], moves="finger_right")}
    (out / "truth.json").write_text(json.dumps(truth, indent=1))
    for k, t in truth["links"].items(): print(f"{k:13s} {t['mass_kg']*1000:7.2f} g  com {np.round(np.array(t['com_m'])*1000,2)}")

if __name__ == "__main__":
    main(sys.argv[1])
