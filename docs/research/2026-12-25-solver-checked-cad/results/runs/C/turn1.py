# Turn 1: the wing as drawn. NACA 0010, chord 100, span 620, solid, TE opened to 1 mm.
import numpy as np
from build123d import *
SPAN, C, T, TE = 620.0, 100.0, 0.10, 1.0
def half(x):
    z = 5*T*(0.2969*np.sqrt(x)-0.1260*x-0.3516*x**2+0.2843*x**3-0.1015*x**4)
    z1 = 5*T*(0.2969-0.1260-0.3516+0.2843-0.1015)
    # open the TE behind max thickness only, so the front and the 10% are untouched
    return z + (TE/2/C - z1)*np.clip((x-0.3)/0.7, 0, None)**2
x = (1-np.cos(np.linspace(0, np.pi, 41)))/2
up = [(C*a, C*b) for a, b in zip(x, half(x))]
lo = [(a, -b) for a, b in up]
pts = up[::-1] + lo[1:]
with BuildPart() as p:
    with BuildSketch(Plane.XZ):
        with BuildLine():
            Spline(*pts)
            Line(pts[-1], pts[0])
        make_face()
    extrude(amount=SPAN/2, both=True)
wing = p.part
