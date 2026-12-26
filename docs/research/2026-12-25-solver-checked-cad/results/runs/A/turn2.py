# 1,420 mm wing: straight-tapered hollow NACA 00xx, three cells, two shear webs, open tips.
from build123d import *
import numpy as np
SPAN = 1420.0
CR, CT = 179.0, 110.0          # root and tip chord
T = 0.1486                     # thickness / chord -> 26.6 mm at the root
WR, WT = 2.3, 2.15             # skin at root and tip (measured normal to the surface)
TW = 2.2                       # web thickness
WEBS = (0.24, 0.50)            # web centres, fraction of chord
XREF = 0.40                    # this chord line is straight and square to the centreline
GAP = 1.0                      # half-height at which the rear cavity stops

def half(x, c):                # NACA 00xx half-thickness, trailing edge opened to 1.2 mm
    f = lambda x: 5*T*c*(0.2969*np.sqrt(x)-0.1260*x-0.3516*x**2+0.2843*x**3-0.1015*x**4)
    return f(x) + max(0, 0.6-f(1.0))*np.clip((x-0.3)/0.7, 0, None)**2

def inner(c, w):               # half-height of the cavity against x (mm), true normal offset
    b = np.linspace(0, np.pi, 4001); x = (1-np.cos(b))/2
    X, Z = x*c, half(x, c)
    dX, dZ = np.gradient(X, b), np.gradient(Z, b)
    n = np.hypot(dX, dZ); n[n == 0] = 1
    Xi, Zi = X + w*dZ/n, Z - w*dX/n
    Xi[0], Zi[0] = w, 0.0
    ok = Zi >= 0
    Xi, Zi = Xi[ok], Zi[ok]
    o = np.argsort(Xi)
    return Xi[o], Zi[o]

def cells(c, w):               # x-limits of the three cavities
    Xi, Zi = inner(c, w)
    aft = np.where(Zi > GAP)[0][-1]
    e = [Xi[0]] + [s for f in WEBS for s in (f*c-TW/2, f*c+TW/2)] + [Xi[aft]]
    return list(zip(e[::2], e[1::2]))

def outer_wire(c, y):
    x = (1-np.cos(np.linspace(0, np.pi, 33)))/2; off = -XREF*c
    u = [Vector(a*c+off, y, h) for a, h in zip(x, half(x, c))]
    l = [Vector(p.X, y, -p.Z) for p in u]
    return Wire([Spline(*u), Line(u[-1], l[-1]), Spline(*l)])

def cell_wire(c, w, y, k):
    Xi, Zi = inner(c, w); a, b = cells(c, w)[k]; off = -XREF*c
    if k == 0:                 # nose cell: cluster points at the round end
        s = 1-np.cos(np.linspace(0, np.pi/2, 13)); X = a+(b-a)*s
    else:
        X = np.linspace(a, b, 13)
    Z = np.interp(X, Xi, Zi)
    if k == 0: Z[0] = 0.0
    u = [Vector(p+off, y, q) for p, q in zip(X, Z)]; l = [Vector(p.X, y, -p.Z) for p in u]
    E = [Spline(*u), Line(u[-1], l[-1]), Spline(*l)]
    if k: E.append(Line(l[0], u[0]))
    return Wire(E)

def build():
    h = SPAN/2
    s = Solid.make_loft([outer_wire(CR, 0), outer_wire(CT, h)], ruled=True)
    for k in range(3):
        # run the cutter past both ends so no zero-thickness faces are left
        e = 5.0; g = (CR-CT)/h; gw = (WR-WT)/h
        s = s - Solid.make_loft([cell_wire(CR+g*e, WR+gw*e, -e, k), cell_wire(CT-g*e, WT-gw*e, h+e, k)], ruled=True)
    s = s.solids()[0]
    return (s + s.mirror(Plane.XZ)).solids()[0]
if __name__ != "calc":
    wing = build()
