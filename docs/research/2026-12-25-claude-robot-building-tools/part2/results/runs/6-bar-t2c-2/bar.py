"""Forearm bar: elbow ring + square guide joined by one thin web and two stepped skins.

The web sits off centre (y = WEB_Y) so that the uneven post drag bends the bar with little twist.
The skins are 1.2 mm at the edges and thicken in steps towards the elbow and the web.
Run: python bar.py [out.step]   (millimetres)
"""
import sys
from build123d import (Align, Box, Cylinder, Plane, Polygon, Pos, export_step, extrude, Part, Solid)

H = 12.0          # full height
SKIN = 1.2        # thinnest skin
STEP = 0.405      # height of each thickening step
WEB_Y, WEB_T = 4.3, 1.2

# Outline of the skin (first entry) and of each thickening step, as (lower edge, upper edge), x rising.
LAYERS = [
    ([(-3.0, -9.0), (1.0, -13.0), (63.0, -13.0), (71.0, -9.0), (82.0, -5.5), (88.0, -3.5), (94.5, -1.0)],
     [(-3.0, 9.0), (1.0, 13.0), (61.0, 13.0), (69.0, 10.0), (82.0, 7.5), (88.0, 6.4), (94.5, 5.8)]),
    ([(2.0, -9.0), (4.0, -13.0), (48.6, -13.0), (51.9, -9.5), (57.4, -6.0), (68.4, -2.6), (79.4, -0.3), (86.0, -1.0), (91.5, -1.8), (94.5, -1.0)],
     [(2.0, 9.0), (4.0, 13.0), (46.4, 13.0), (51.9, 10.5), (57.4, 8.0), (62.9, 7.0), (76.1, 6.6), (80.0, 6.2), (94.5, 5.4)]),
    ([(4.0, -8.5), (7.0, -12.0), (14.5, -13.0), (26.6, -12.3), (33.2, -9.7), (39.8, -7.5), (46.4, -5.3), (51.9, -2.8), (57.4, -0.7), (68.4, 1.4), (84.9, 1.7), (92.6, 0.8), (94.5, 0.5)],
     [(4.0, 8.5), (7.0, 12.0), (14.5, 13.0), (36.5, 13.0), (40.9, 10.8), (46.4, 8.3), (51.9, 6.8), (59.6, 6.0), (94.5, 5.2)]),
    ([(7.0, -5.5), (17.8, -5.0), (23.3, -4.0), (28.8, -2.6), (34.3, -0.6), (39.8, 0.3), (57.4, 1.3), (69.5, 2.4)],
     [(7.0, 6.0), (10.1, 7.7), (26.6, 7.6), (34.3, 6.9), (45.3, 6.5), (51.9, 5.9), (69.5, 5.4)]),
    ([(8.0, -4.5), (17.4, -3.4), (23.4, -1.8), (30.6, 0.2), (36.6, 1.2), (49.8, 2.0), (60.6, 2.5)],
     [(8.0, 5.0), (10.2, 6.4), (34.2, 6.2), (60.6, 5.3)]),
    ([(8.5, 0.0), (16.0, 0.5), (22.0, 1.5), (30.0, 1.9), (42.0, 2.5)],
     [(8.5, 4.6), (10.0, 5.8), (22.0, 5.6), (42.0, 5.2)]),
]


def slab(poly, z0, z1):
    pts = poly[0] + poly[1][::-1]
    return extrude(Plane.XY.offset(z0) * Polygon(*pts, align=None), z1 - z0)


def bar():
    low = (Align.CENTER, Align.CENTER, Align.MIN)
    b = Cylinder(10, H, align=low) + Pos(100, 0, 0) * Box(12.6, 12.6, H, align=low)
    b += Pos(50, WEB_Y, 0) * Box(89, WEB_T, H, align=low)
    top = 0.0
    for i, poly in enumerate(LAYERS):
        z0, z1 = top, SKIN + i * STEP
        b += slab(poly, z0, z1)
        b += slab(poly, H - z1, H - z0)
        top = z1
    b -= Pos(0, 0, -1) * Cylinder(4, H + 2, align=low)
    b -= Pos(100, 0, -1) * Box(6.6, 6.6, H + 2, align=low)
    b = b.clean()
    solids = b.solids()
    assert len(solids) == 1 and solids[0].is_valid
    return solids[0]


if __name__ == "__main__":
    s = bar()
    bb = s.bounding_box()
    print(f"mass {s.volume * 1.24e-3:.3f} g, volume {s.volume:.1f} mm3, box {bb.min} to {bb.max}, faces {len(s.faces())}")
    export_step(s, sys.argv[1] if len(sys.argv) > 1 else "bar.step")
