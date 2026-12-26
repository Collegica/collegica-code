# Turn 1: the customer's wing, exactly as drawn.
from build123d import *
import numpy as np
SPAN, C, T = 620.0, 100.0, 0.10
def half(x):
    y = 5*T*(0.2969*np.sqrt(x)-0.1260*x-0.3516*x**2+0.2843*x**3-0.1015*x**4)*C
    yte = 5*T*(0.2969-0.1260-0.3516+0.2843-0.1015)*C
    # open the trailing edge to 1 mm, blended in behind max thickness so the section stays 10 mm deep
    return y + (0.5-yte)*np.clip((x-0.3)/0.7,0,None)**2
b = np.linspace(0,np.pi,41); xs = (1-np.cos(b))/2
U=[Vector(x*C,0,half(x)) for x in xs]
def sec(y):
    d=Vector(0,y,0)
    u=[p+d for p in U]; l=[Vector(p.X,y,-p.Z) for p in U]
    return Face(Wire([Spline(*u), Line(u[-1],l[-1]), Spline(*l)]))
wing = Solid.extrude(sec(-SPAN/2), Vector(0,SPAN,0))
