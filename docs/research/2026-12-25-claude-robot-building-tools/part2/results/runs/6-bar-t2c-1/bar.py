"""Forearm bar: elbow ring + sliding-post guide joined by a tapered I-beam.

One upright web, set to the +y side so that its line of action sits near the
off-centre load, and two flanges that are thick at the web and thin at the edge.
Writes bar.step (one solid, mm). Usage: python bar.py [out.step]
"""
import sys
from pathlib import Path
import build123d as bd

H = 12.0
RHO = 1.24e-3  # g/mm3
#STATIONS
X = [0, 8, 16, 28, 40, 54, 68, 82, 94]  # stations along the bar; straight in between
ROWS = [
    [-9.91, -12.55, -13.0, -13.0, -13.0, -11.9, -9.41, -6.3, -0.35],  # flange edge, -y side
    [9.91, 12.89, 13.0, 13.0, 13.0, 13.0, 10.62, 7.15, 5.69],  # flange edge, +y side
    [3.13, 1.44, 1.25, 1.35, 1.23, 1.22, 1.22, 1.22, 1.22],  # flange thickness at -y edge
    [5.5, 3.79, 3.16, 2.64, 2.28, 2.01, 1.65, 1.55, 1.55],  # flange thickness at the web
    [2.28, 1.25, 1.59, 1.82, 1.69, 1.22, 1.22, 1.22, 1.22],  # flange thickness at +y edge
    [-1.54, 1.59, 1.83, 3.96, 4.2, 4.43, 4.58, 3.85, 4.23],  # web centre line, y
    [1.25, 2.77, 2.22, 2.09, 2.03, 1.79, 1.66, 1.5, 1.41],  # web thickness
]
#END

def section(x, y_lo, y_hi, t_lo, t_mid, t_hi, y_web, t_web):
    """I-shaped outline in the plane at x, mirrored about z = H/2."""
    a, b = y_web - t_web / 2, y_web + t_web / 2
    # flange thickness where it meets each side of the web
    ta = t_mid + (t_lo - t_mid) * (t_web / 2) / (y_web - y_lo)
    tb = t_mid + (t_hi - t_mid) * (t_web / 2) / (y_hi - y_web)
    pts = [(y_lo, 0), (y_hi, 0), (y_hi, t_hi), (b, tb), (b, H - tb), (y_hi, H - t_hi),
           (y_hi, H), (y_lo, H), (y_lo, H - t_lo), (a, H - ta), (a, ta), (y_lo, t_lo)]
    return bd.Face(bd.Wire.make_polygon([bd.Vector(x, y, z) for y, z in pts], close=True))


def make_bar():
    beam = bd.Solid.loft([section(*r).outer_wire() for r in zip(X, *ROWS)], ruled=True)
    low = (bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)
    ring = bd.Cylinder(10, H, align=low)
    guide = bd.Pos(100, 0, 0) * bd.Box(12.6, 12.6, H, align=low)
    bar = beam + ring + guide
    bar -= bd.Pos(0, 0, -1) * bd.Cylinder(4, H + 2, align=low)
    bar -= bd.Pos(100, 0, -1) * bd.Box(6.6, 6.6, H + 2, align=low)
    solids = bar.solids()
    assert len(solids) == 1 and solids[0].is_valid, "expected one valid solid"
    return solids[0]


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "bar.step"
    bar = make_bar()
    bb = bar.bounding_box()
    e = 1e-4
    assert bb.min.X > -13 - e and bb.max.X < 113 + e and bb.min.Y > -13 - e and bb.max.Y < 13 + e
    assert bb.min.Z > -e and bb.max.Z < H + e
    bd.export_step(bar, str(out))
    print(f"{out}: volume {bar.volume:.1f} mm3, mass {bar.volume * RHO:.3f} g, faces {len(bar.faces())}, "
          f"x {bb.min.X:.2f}..{bb.max.X:.2f} y {bb.min.Y:.2f}..{bb.max.Y:.2f} z {bb.min.Z:.2f}..{bb.max.Z:.2f}")
