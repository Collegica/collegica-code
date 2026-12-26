"""Our own controller, used only to prove the bench can be solved. The assistant never saw it.

The peg is round and the fingers are flat, so the peg rolls out if the arm swings hard.
Two things fix that: carry it on a smooth, slow path, and look again before putting it down.
"""
import math
L1, L2, SH, EL = .12, .10, math.radians(120), math.radians(150)
GRIP = .014

def ik(x, y):
    d = max(.0601, min(math.hypot(x, y), .2199)); a = math.atan2(y, x)
    c = max(-1, min(1, (d*d - L1*L1 - L2*L2) / (2*L1*L2))); out = []
    for e in (math.acos(c), -math.acos(c)):
        s = a - math.atan2(L2*math.sin(e), L1 + L2*math.cos(e)); s = math.atan2(math.sin(s), math.cos(s))
        if abs(s) <= SH + .02 and abs(e) <= EL: out.append((max(-SH, min(SH, s)), e))
    return out

def plan():
    """Yields one command per 20 ms; receives the next observation back."""
    q = [0.0, 0.0]; lift, grip = 0.0, 0.0
    def look(o_n, o):
        acc = [0, 0]
        for _ in range(o_n):
            acc = [acc[k] + o["peg_xy"][k] / o_n for k in (0, 1)]
            o = yield dict(shoulder=q[0], elbow=q[1], lift=lift, grip=grip)
        return acc, o
    def swing(xy, o, slow):
        near = min(ik(*xy), key=lambda k: max(abs(k[0]-q[0]), abs(k[1]-q[1])))
        a, d = list(q), [near[k] - q[k] for k in (0, 1)]
        n = max(15, int(50 * slow * max(map(abs, d))))
        for i in range(1, n + 1):
            u = i / n; u = u*u*u*(10 - 15*u + 6*u*u)
            q[:] = [a[k] + u*d[k] for k in (0, 1)]
            o = yield dict(shoulder=q[0], elbow=q[1], lift=lift, grip=grip)
        return o
    o = yield {}
    at, o = yield from look(15, o)
    o = yield from swing(at, o, .95); _, o = yield from look(10, o)
    lift = -.055; _, o = yield from look(35, o)
    grip = GRIP; _, o = yield from look(30, o)
    lift = 0.0; _, o = yield from look(35, o)
    o = yield from swing(o["target_xy"], o, 1.5); _, o = yield from look(10, o)
    at, o = yield from look(15, o)
    o = yield from swing([2*o["target_xy"][k] - at[k] for k in (0, 1)], o, 1.5); _, o = yield from look(15, o)
    lift = -.0545; _, o = yield from look(40, o)
    grip = 0.0; _, o = yield from look(30, o)
    lift = 0.0
    while True: o = yield dict(shoulder=q[0], elbow=q[1], lift=lift, grip=grip)

def reset():
    global g; g = plan(); next(g)

def act(obs):
    return g.send(obs)
