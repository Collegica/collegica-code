"""The frozen tests, set-up A. Usage: run.py OUT.json [variant ...]"""
import json, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from duck import Duck, brain, EVERY, DT

VARIANTS = {  # main is the frozen set-up; the rest are for comparison
    "main": {}, "no-delay": dict(delay=(0, 0)), "simple-servos": dict(servos="simple"),
    "simple-servos-no-delay": dict(servos="simple", delay=(0, 0)), "no-backlash": dict(scene="scene.xml"),
}

def one(job):
    var, test, run = job
    d = Duck(seed=1000 + run, **VARIANTS[var])
    rise = test == "rise"
    d.place("sit" if rise else "home", *((0, 0) if run == 0 else (np.radians(3), 0.05)))
    speed = {"walk": 0.15, "walk-fast": 0.30}.get(test, 0.0)
    T = {"stand": 30, "rise": 10, "nobrain": 10}.get(test, 12)
    st, wk = brain("alpha_stand"), brain("alpha_walking"); rows = []
    for n in range(round(T / DT)):
        t = n * DT
        if n % EVERY == 0:
            going = speed and 2 <= t < 10
            if test != "nobrain": d.think(wk if going else st, (speed, 0, 0) if going else (0, 0, 0))
            rows.append((t, *d.state()))
        d.tick()
    rows.append((T, *d.state())); r = np.array(rows)
    t, x, y, z, tilt, yaw = r.T
    up = (z > 0.095) & (tilt < 30); fell = bool((tilt > 60).any())
    res = dict(variant=var, test=test, run=run, fell=fell, max_tilt=float(tilt.max()), end_height=float(z[-1]),
               fell_at=float(t[tilt > 60][0]) if fell else None)
    if test == "stand": res["passed"] = bool(not fell and up[t >= 1].all())
    if test == "rise": res["passed"] = bool(up[t >= 6].all()); res["up_at"] = float(t[~up][-1] + .02) if (~up).any() and up[-1] else (0.0 if up.all() else None)
    if speed:
        a, b = np.searchsorted(t, 2 - 1e-9), np.searchsorted(t, 10 - 1e-9)
        dx, dy = x[b] - x[a], y[b] - y[a]; c, s = np.cos(yaw[a]), np.sin(yaw[a])
        res.update(forward=float(c * dx + s * dy), sideways=float(-s * dx + c * dy), turned_deg=float(np.degrees(np.unwrap(yaw)[b] - np.unwrap(yaw)[a])))
        want = speed * 8; res["passed"] = bool(not fell and want / 2 <= res["forward"] <= want * 1.5)
    return res, (r[::1].round(5).tolist() if var == "main" else None)

if __name__ == "__main__":
    out, vs = sys.argv[1], sys.argv[2:] or ["main"]; t0 = time.time()
    jobs = [(v, t, r) for v in vs for t in ("stand", "rise", "walk", "walk-fast", "nobrain") for r in range(10)]
    with ProcessPoolExecutor(4) as ex: got = list(ex.map(one, jobs))
    json.dump([g[0] for g in got], open(out, "w"), indent=1)
    if "main" in vs: json.dump({f"{j[1]}-{j[2]}": g[1] for j, g in zip(jobs, got) if g[1]}, open(out.replace(".json", "-paths.json"), "w"))
    for v in vs:
        for t in ("stand", "rise", "walk", "walk-fast", "nobrain"):
            g = [r for r, _ in got if r["variant"] == v and r["test"] == t]
            f = [r["forward"] for r in g if "forward" in r]
            print(f"{v:24} {t:10} passed {sum(r.get('passed', 0) for r in g)}/10 fell {sum(r['fell'] for r in g)}/10",
                  f"forward {min(f):.2f}..{max(f):.2f} median {np.median(f):.2f}" if f else "",
                  "up at " + str([r.get("up_at") for r in g]) if t == "rise" else "", "fell at " + str([round(r["fell_at"], 2) for r in g if r["fell"]]) if any(r["fell"] for r in g) else "")
    print(f"{time.time() - t0:.0f} s")
