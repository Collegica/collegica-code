"""Forearm bar: a one-web I-beam. Run: python bar.py  -> bar.step (mm, one solid).

The two loads add up to 30 N down acting on the line y = +9.9 at the guide, so the single web leans
towards +y: the bar then mostly bends and hardly twists. Top and bottom flanges are mirror images.
"""
import os
from build123d import *

H = 12.0
# flange: plan outline (low y, high y) and thickness at each x
FX = [-10, -4, 4, 12, 22, 34, 46, 58, 70, 82, 92, 99, 106]
F_LO = [-1.39, -9, -11.49, -12.5, -12.99, -12.99, -12.99, -11.96, -8.96, -4.72, 1, 3.63, -6.27]
F_HI = [1.42, 9, 11.17, 12.66, 12.99, 12.98, 12.98, 12.82, 11.09, 8.79, 5.93, 6.2, 5.7]
F_T = [1.21, 1.55, 2.47, 2.39, 2.37, 2.06, 1.35, 1.21, 1.21, 1.21, 1.21, 1.21, 1.21]
# thicker rib along the middle of each flange: outline and total thickness (from the outer face)
RX = [-6, 4, 10, 16, 24, 36, 52, 72, 95]
R_LO = [-0.14, -0.47, -1.7, -0.4, 0.74, -0.29, -1.08, 1.75, 3.5]
R_HI = [6.6, 8.32, 4.71, 4.43, 4.99, 6.12, 5.84, 4.61, 6.05]
R_T = [2.87, 3.46, 3.67, 3.75, 3.14, 2.49, 2.27, 2.04, 2]
# web, full height: centre line and thickness
WX = [0, 12, 50, 80, 97]
W_Y = [4.32, 2.61, 3.36, 3.75, 5.5]
W_T = [1.3, 2.08, 1.96, 1.4, 1.44]


def prism(points, plane, start, length):
    """Straight-sided block over a polygon."""
    sketch = plane * make_face(Polyline(*points, close=True))
    return Pos(*start) * extrude(sketch, length, dir=plane.z_dir)


def slab(xs, lo, hi, height=H):
    return prism([*zip(xs, lo), *reversed(list(zip(xs, hi)))], Plane.XY, (0, 0, 0), height)


def flange(xs, lo, hi, t):
    """Slab over the outline, kept only where z <= t(x)."""
    side = prism([(xs[0], 0), *zip(xs, t), (xs[-1], 0)], Plane.XZ, (0, 20, 0), 40)
    return slab(xs, lo, hi) & side


def build():
    half = flange(FX, F_LO, F_HI, F_T) + flange(RX, R_LO, R_HI, R_T)
    top = Pos(0, 0, H) * mirror(half, about=Plane.XY)
    web = slab(WX, [y - t / 2 for y, t in zip(W_Y, W_T)], [y + t / 2 for y, t in zip(W_Y, W_T)])
    low = (Align.CENTER, Align.CENTER, Align.MIN)
    elbow = Cylinder(10, H, align=low)
    guide = Pos(100, 0, 0) * Box(12.6, 12.6, H, align=low)
    body = half + top + web + elbow + guide
    body -= Pos(0, 0, -1) * Cylinder(4, H + 2, align=low)
    body -= Pos(100, 0, -1) * Box(6.6, 6.6, H + 2, align=low)
    solids = body.solids()
    assert len(solids) == 1, f"expected one solid, got {len(solids)}"
    return solids[0]


if __name__ == "__main__":
    bar = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bar.step")
    export_step(bar, out)
    b = bar.bounding_box()
    print("valid", bar.is_valid, "volume %.1f mm3" % bar.volume, "mass %.3f g" % (bar.volume * 1.24e-3))
    print("box", tuple(b.min), tuple(b.max))
