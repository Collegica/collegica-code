"""Forearm bar: I-shaped beam with one off-centre web and stepped flanges, mirrored about z = 6."""
import os
from build123d import *
HERE = os.path.dirname(os.path.abspath(__file__))
# stations along x, then for every level the lower and upper y edge of the outline there
X = [-8, 2, 10, 18, 28, 40, 52, 64, 75, 85, 93.70, 94.50]
# level: (height above the underside, lower y, upper y). The last one is the web, up to mid height.
LEVELS = [
    (1.2, [-5.32, -11.95, -12.99, -12.99, -12.87, -12.99, -12.12, -9.47, -6.33, -3.04, 1.50, 1.50],
          [5.27, 11.83, 12.99, 12.99, 12.99, 12.94, 12.78, 11.19, 8.74, 6.64, 6.29, 6.29]),
    (1.8, [-3.98, -11.48, -10.60, -10.68, -10.06, -8.05, -5.02, -3.20, -1.54, 0.63, 3.00, 3.00],
          [4.41, 10.16, 11.15, 12.19, 12.38, 11.38, 8.57, 7.37, 6.31, 4.88, 6.29, 6.29]),
    (2.4, [-3.05, -10.71, -8.14, -7.31, -4.78, -1.25, 0.30, 1.15, 2.18, 3.18, 3.00, 3.00],
          [3.55, 10.00, 8.71, 10.23, 9.93, 7.44, 5.04, 5.38, 5.32, 4.88, 6.29, 6.29]),
    (3.2, [-2.15, -7.19, -3.40, -0.99, 1.27, 2.72, 3.01, 3.43, 3.47, 3.43, 3.00, 3.00],
          [2.68, 7.56, 5.62, 5.68, 5.66, 5.33, 5.04, 4.94, 5.10, 4.88, 6.29, 6.29]),
    (4.0, [-1.25, -3.69, 0.04, 1.26, 2.97, 2.89, 3.39, 3.43, 3.47, 3.65, 3.00, 3.00],
          [1.81, 4.28, 3.17, 4.26, 5.19, 5.00, 5.04, 4.94, 5.10, 4.88, 6.29, 6.29]),
    (6.0, [-0.34, -0.19, 0.57, 1.56, 2.97, 3.13, 3.39, 3.43, 3.47, 3.65, 3.00, 3.00],
          [0.94, 2.19, 2.63, 3.74, 4.98, 5.00, 5.04, 4.94, 5.10, 4.88, 6.29, 6.29]),
]
def prism(pts, h):
    return extrude(make_face(Polyline(*pts, close=True)), h)
half = Part()
z0 = 0.0
for top, lo, hi in LEVELS:                       # stack of slabs, each narrower than the one below
    pts = list(zip(X, lo)) + list(zip(X, hi))[::-1]
    half += Pos(0, 0, z0) * prism(pts, top - z0)
    z0 = top
body = half + mirror(half, Plane.XY.offset(6))
body += Pos(0, 0, 6) * Cylinder(10, 12)
body += Pos(100, 0, 6) * Box(12.6, 12.6, 12)
body -= Pos(0, 0, 6) * Cylinder(4, 14)
body -= Pos(100, 0, 6) * Box(6.6, 6.6, 14)
body = body.clean()
assert len(body.solids()) == 1
bar = body.solids()[0]
assert bar.is_valid
if __name__ == "__main__":
    export_step(bar, os.path.join(HERE, "bar.step"))
    b = bar.bounding_box()
    print("volume mm3", bar.volume, "mass g", bar.volume * 1.24e-3)
    print("box", b.min, b.max)
