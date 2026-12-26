# Turn 1: exactly as drawn. 620 x 100, solid NACA 0010, trailing edge opened to 1 mm.
import math
from build123d import *
SPAN, C, T, TE = 620.0, 100.0, 0.10, 1.0
def half(s):
    y = 5*T*C*(0.2969*math.sqrt(s)-0.1260*s-0.3516*s**2+0.2843*s**3-0.1015*s**4)
    return y + s*(TE/2 - 5*T*C*0.0021)
N = 40
xs = [(1-math.cos(math.pi*i/N))/2 for i in range(N+1)]
up = [(C*s, half(s)) for s in reversed(xs)]
pts = up + [(x, -z) for x, z in reversed(up[:-1])]
# Plane.XZ normal is -y, local y is world z
with BuildPart() as p:
    with BuildSketch(Plane.XZ):
        with BuildLine():
            Spline(*pts)
            Line(pts[-1], pts[0])
        make_face()
    extrude(amount=SPAN/2, both=True)
wing = p.part
