# Turn 2: hollow tapered wing, span 1420. Straight quarter-chord line, four closed cells, open tips.
import numpy as np
from build123d import *
SPAN = 1420.0
T = 0.149                      # thickness ratio
CR, CT = 180.0, 130.0          # root and tip chord
SKIN, WEB, TE = 2.1, 2.1, 2.1  # wall thicknesses, mm
WEBS = (0.22, 0.46, 0.70)      # web centrelines, x/c
GAP = 2.0                      # height at which the last cell stops
X0 = CR/4                      # quarter-chord line, x

def half(x, c):
    z = 5*T*(0.2969*np.sqrt(x)-0.1260*x-0.3516*x**2+0.2843*x**3-0.1015*x**4)
    z1 = 5*T*0.0021
    return z + (TE/2/c - z1)*np.clip((x-0.3)/0.7, 0, None)**2

def inner(c, n=6000):
    """Upper skin's inside surface (x, z), offset SKIN along the normal, x measured from the LE."""
    x = ((1-np.cos(np.linspace(0, np.pi, n)))/2)[1:-1]
    z = half(x, c)
    X, Z = x*c, z*c
    dX, dZ = np.gradient(X), np.gradient(Z)
    L = np.hypot(dX, dZ)
    Xi, Zi = X + SKIN*dZ/L, Z - SKIN*dX/L
    k = (Zi > 0)
    i0 = np.argmax(k)
    Xi, Zi = Xi[i0:], Zi[i0:]
    o = np.argsort(Xi)
    return Xi[o], Zi[o]

def section(c):
    """Outer points and the cells' points at chord c, in wing coordinates."""
    sh = X0 - c/4
    x = (1-np.cos(np.linspace(0, np.pi, 41)))/2
    up = [(c*a+sh, c*b) for a, b in zip(x, half(x, c))]
    outer = up[::-1] + [(a, -b) for a, b in up[1:]]
    Xi, Zi = inner(c)
    f = lambda q: np.interp(q, Xi, Zi)
    m = Xi > 0.5*c
    xend = Xi[m][np.argmax(Zi[m] < GAP/2)]
    cells = []
    # nose cell: one curve round the front, closed by the first web
    b = WEBS[0]*c - WEB/2
    a = Xi[0]
    s = a + (b-a)*np.linspace(0, 1, 15)**2
    u = [(q+sh, f(q)) for q in s[1:]]
    cells.append(('nose', u[::-1] + [(a+sh, 0.0)] + [(p, -q) for p, q in u]))
    edges = [w*c for w in WEBS]
    for i in range(len(edges)):
        a = edges[i] + WEB/2
        b = edges[i+1]-WEB/2 if i+1 < len(edges) else xend
        s = np.linspace(a, b, 9)
        cells.append(('box', [(q+sh, f(q)) for q in s]))
    return outer, cells

def wire_face(y, kind, pts):
    P = [(a, y, b) for a, b in pts]
    if kind in ('outer', 'nose'):
        e = [Spline(*P), Line(P[-1], P[0])]
    else:
        Q = [(a, y, -b) for a, b in pts]
        e = [Spline(*P), Line(P[-1], Q[-1]), Spline(*Q[::-1]), Line(Q[0], P[0])]
    return Face(Wire(e))

def build():
    ys = (0.0, SPAN/2)
    S = [section(CR), section(CT)]
    body = Solid.make_loft([wire_face(y, 'outer', s[0]).outer_wire() for y, s in zip(ys, S)], ruled=True)
    for i in range(len(S[0][1])):
        cell = Solid.make_loft([wire_face(y, s[1][i][0], s[1][i][1]).outer_wire() for y, s in zip(ys, S)], ruled=True)
        body = body - cell
    body = body.solids()[0] if not isinstance(body, Solid) else body
    return body
if True:
    right = build()
    wing = right + mirror(right, about=Plane.XZ)
    wing = wing.solids()[0] if len(wing.solids()) == 1 else wing
