# Turn 2: 1420 mm span, 150 mm chord, 26.6 mm deep, hollow with 3 full-span webs, open tips.
import numpy as np
from build123d import *
SPAN, C, H, TE = 1420.0, 150.0, 26.2, 2.2
T = 2.1                                  # skin and web thickness
WEBS = [0.22*C, 0.42*C, 0.65*C]          # web centres
XEND = 0.90*C                            # solid tail behind this
def half(s):
    y = 5*H*(0.2969*np.sqrt(s)-0.1260*s-0.3516*s**2+0.2843*s**3-0.1015*s**4)
    return y + s*(TE/2 - 5*H*0.0021)
s = (1-np.cos(np.linspace(0, np.pi, 20001)))/2
X, Z = C*s, half(s)
dx, dz = np.gradient(X), np.gradient(Z); L = np.hypot(dx, dz)
xi, zi = X + T*dz/L, Z - T*dx/L          # inner skin line, true normal offset
k = zi > 0; xi, zi = xi[k], zi[k]
def inner(x): return np.interp(x, xi, zi)
def loop(up, closed_nose):
    """Face from an upper line running aft->fwd, mirrored below z = 0."""
    if closed_nose:
        pts = up + [(x, -z) for x, z in reversed(up[:-1])]
        with BuildLine() as l:
            Spline(*pts); Line(pts[-1], pts[0])
    else:
        lo = [(x, -z) for x, z in up]
        with BuildLine() as l:
            Spline(*up); Line(up[-1], lo[-1]); Spline(*lo); Line(lo[0], up[0])
    return make_face(l.edges())
n = 40
so = (1-np.cos(np.linspace(0, np.pi, n+1)))/2
sec = loop([(C*q, float(half(q))) for q in so[::-1]], True)
x0 = xi[0]; xf = WEBS[0]-T/2
g = x0 + (xf-x0)*(1-np.cos(np.linspace(0, np.pi/2, 17)))
cells = [loop([(float(x), float(inner(x)) if i else 0.0) for i, x in reversed(list(enumerate(g)))], True)]
eds = [(a+T/2, b-T/2) for a, b in zip(WEBS, WEBS[1:])] + [(WEBS[-1]+T/2, XEND)]
for a, b in eds:
    cells.append(loop([(float(x), float(inner(x))) for x in np.linspace(b, a, 9)], False))
face = sec
for c in cells: face = face - c
face = face.faces()[0]
wing = extrude(Plane.XZ.offset(-SPAN/2) * face, SPAN)
wing = wing.solids()[0]
