"""Added after an independent review: get up in the maker's order, in our own runner.

The frozen "rise" test uses the standing brain from the first moment. The maker's program settles
into the seat for 2 s and rises for 1 s with alpha_sitstand, then hands over to alpha_stand.
Usage: getup.py OUT.json
"""
import json, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from duck import Duck, brain, EVERY, DT
SETUPS = {"detailed motors, delay": {}, "detailed motors, no delay": dict(delay=(0, 0)),
          "simple motors, delay": dict(servos="simple"), "simple motors, no delay": dict(servos="simple", delay=(0, 0))}

def one(job):
    name, order, run = job
    d = Duck(seed=1000 + run, **SETUPS[name]); d.place("sit", *((0, 0) if run == 0 else (np.radians(3), 0.05)))
    st, sit = brain("alpha_stand"), brain("alpha_sitstand"); rows = []
    for n in range(round(10 / DT)):
        t = n * DT
        if n % EVERY == 0:
            if order == "maker's order" and t < 3: d.think(sit, (1, 0, 0) if t < 2 else (0, 0, 0))  # 1 = stay seated
            else: d.think(st)
            rows.append((t, *d.state()))
        d.tick()
    r = np.array(rows); up = (r[:, 3] > 0.095) & (r[:, 4] < 30)
    return dict(setup=name, order=order, run=run, passed=bool(up[r[:, 0] >= 6].all()), max_tilt=float(r[:, 4].max()))

if __name__ == "__main__":
    jobs = [(s, o, r) for s in SETUPS for o in ("standing brain only", "maker's order") for r in range(10)]
    with ProcessPoolExecutor(4) as ex: got = list(ex.map(one, jobs))
    json.dump(got, open(sys.argv[1], "w"), indent=1)
    for s in SETUPS:
        for o in ("standing brain only", "maker's order"):
            g = [x for x in got if (x["setup"], x["order"]) == (s, o)]
            print(f"{s:26} {o:20} passed {sum(x['passed'] for x in g)}/10  toppled past 60 degrees {sum(x['max_tilt'] > 60 for x in g)}/10")
