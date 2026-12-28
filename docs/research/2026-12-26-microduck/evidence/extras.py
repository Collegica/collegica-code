"""Questions chosen after seeing the main results. Usage: extras.py OUT.json"""
import json, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np, mujoco
from duck import Duck, brain, EVERY, DT

def one(job):
    kind, servos, speed, run = job
    d = Duck(seed=2000 + run, servos=servos); d.place("home", np.radians(3) * (run > 0), 0.05 * (run > 0))
    st, wk = brain("alpha_stand"), brain("alpha_walking")
    foot = {s: {g for g in range(d.m.ngeom) if f"foot_{s}" in (d.m.body(d.m.geom_bodyid[g]).name) or f"{s}_foot" in (d.m.geom(g).name or "")} for s in ("left", "right")}
    rows, touch = [], []
    for n in range(round(14 / DT)):
        t = n * DT
        if n % EVERY == 0:
            v = 0 if t < 2 or t >= 12 else (0.30 if kind == "kick-start" and t < 4 else speed)
            d.think(wk if v else st, (v, 0, 0)); rows.append((t, *d.state()))
            pair = d.d.contact.geom[:d.d.ncon]; on = set(pair.ravel().tolist())
            touch.append((bool(on & foot["left"]), bool(on & foot["right"])))
        d.tick()
    r = np.array(rows); t, x, y, z, tilt, yaw = r.T; a, b = np.searchsorted(t, 4 - 1e-9), np.searchsorted(t, 12 - 1e-9)
    c, s = np.cos(yaw[a]), np.sin(yaw[a]); T = np.array(touch)[a:b]
    steps = sum(int(np.sum(np.diff(T[:, k].astype(int)) == 1)) for k in (0, 1))
    return dict(kind=kind, servos=servos, asked=speed, run=run, fell=bool((tilt > 60).any()),
                speed=float((c * (x[b] - x[a]) + s * (y[b] - y[a])) / 8), touchdowns=steps,
                one_foot=float((T.sum(1) == 1).mean()), both=float((T.sum(1) == 2).mean()), none=float((T.sum(1) == 0).mean()))

if __name__ == "__main__":
    sp = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40]
    jobs = [("still-start", m, v, r) for m in ("bam", "simple") for v in sp for r in range(10)] + \
           [("kick-start", m, v, r) for m in ("bam", "simple") for v in sp[:5] for r in range(10)]
    with ProcessPoolExecutor(4) as ex: got = list(ex.map(one, jobs))
    json.dump(got, open(sys.argv[1], "w"), indent=1)
    for k in dict.fromkeys(j[:3] for j in jobs):
        g = [r for r in got if (r["kind"], r["servos"], r["asked"]) == k]; q = np.array([r["speed"] for r in g])
        print(f"{k[0]:12} {k[1]:7} asked {k[2]:.2f}  got {np.median(q):.3f} ({q.min():.3f}..{q.max():.3f})  walked {int((q > 0.02).sum())}/10  fell {sum(r['fell'] for r in g)}  "
              f"touchdowns {np.median([r['touchdowns'] for r in g]):.0f}  one foot {np.median([r['one_foot'] for r in g]):.0%} both {np.median([r['both'] for r in g]):.0%} none {np.median([r['none'] for r in g]):.0%}")
