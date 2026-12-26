"""Forearm bar: one-web I-section with tapered flanges, ruled between eight stations. Writes bar.step (mm)."""
import os
from build123d import *
from build123d import export_step
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bar.step")
H = 12.0
X = [0, 9, 18, 30, 45, 60, 76, 94]          # stations along the bar
# y of the flange edges; flange thickness at its edges and at the web; y of the web faces (U = +y side, L = -y side)
yU = [10.4, 12.97, 12.98, 12.98, 12.98, 12.98, 9.79, 5.79]
yL = [-10.4, -12.98, -12.98, -12.98, -12.98, -11.26, -7.69, -1.5]
eU = [1.47, 1.21, 1.37, 1.66, 1.23, 1.21, 1.21, 1.21]
eL = [2.53, 1.22, 1.28, 1.32, 1.21, 1.21, 1.21, 1.21]
cU = [3.35, 3.26, 3.04, 2.56, 2.19, 1.44, 1.27, 1.27]
cL = [3.49, 3.52, 3.07, 2.63, 2.09, 1.67, 1.34, 1.34]
wU = [2.64, 3.01, 3.79, 5.03, 5.0, 4.92, 5.57, 5.29]
wL = [1.31, 0.17, 1.75, 3.01, 3.05, 3.11, 3.9, 3.91]
def section(i):
    a, b, c, d, e, f, g, h = yU[i], yL[i], eU[i], eL[i], cU[i], cL[i], wU[i], wL[i]
    p = [(b, 0), (a, 0), (a, c), (g, e), (g, H - e), (a, H - c), (a, H), (b, H), (b, H - d), (h, H - f), (h, f), (b, d)]
    return Wire.make_polygon([Vector(X[i], y, z) for y, z in p], close=True)
arm = Solid.loft([section(i) for i in range(len(X))], ruled=True)
up = (Align.CENTER, Align.CENTER, Align.MIN)
elbow = Cylinder(10, H, align=up)
guide = Pos(100, 0, 0) * Box(12.6, 12.6, H, align=up)
bar = elbow + guide + arm
bar -= Pos(0, 0, -1) * Cylinder(4, H + 2, align=up)
bar -= Pos(100, 0, -1) * Box(6.6, 6.6, H + 2, align=up)
s = bar.solids()
assert len(s) == 1, len(s)
bar = s[0]
assert bar.is_valid
export_step(bar, OUT)
if __name__ == "__main__":
    b = bar.bounding_box()
    print("volume", bar.volume, "mass_g", bar.volume * 1.24e-3, "faces", len(bar.faces()), b)
