"""Plant one mistake at a time in the reference arm and ask four questions of it:
does it load, does a still picture look the same, does pick and place still work, does the numbers check object?
Usage: python faults.py PARTS_DIR OUT.json"""
import json, os, re, sys, tempfile
os.environ.setdefault("MUJOCO_GL", "osmesa")
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import mujoco, numpy as np
import bench, check_description as cd
HERE = Path(__file__).parent; SRC = (HERE/"reference/arm.xml").read_text()

def sub(a, b, n=1):
    def f(s): assert s.count(a) >= 1, a; return s.replace(a, b, n)
    return f
def inertial(body, change):
    def f(s):
        i = s.index("<inertial", s.index(f'<body name="{body}"')); e = s.index("/>", i); t = s[i:e]
        get = lambda k: [float(x) for x in re.search(k + r'="([^"]*)"', t)[1].split()]
        v = dict(mass=get("mass"), pos=get("pos"), fullinertia=get("fullinertia")); change(v)
        return s[:i] + "<inertial " + " ".join(f'{k}="{" ".join(f"{x:.9g}" for x in w)}"' for k, w in v.items()) + s[e:]
    return f
def scale(k, by):
    def f(v): v[k] = [x*by for x in v[k]]
    return f
FAULTS = {
    "nothing (the correct arm)": lambda s: s,
    "elbow turns the wrong way": sub('<joint name="elbow" axis="0 0 1"', '<joint name="elbow" axis="0 0 -1"'),
    "first link 3 mm too long": sub('<body name="link2" pos=".12 0 .014">', '<body name="link2" pos=".123 0 .014">'),
    "link 1's inertia 1,000 times too big": inertial("link1", scale("fullinertia", 1000)),
    "carriage 10 times too heavy": inertial("carriage", scale("mass", 10)),
    "link 2's balance point 50 mm out": inertial("link2", lambda v: v.update(pos=[v["pos"][0]-.05, *v["pos"][1:]])),
    "shoulder limit left out": sub('<joint name="shoulder" axis="0 0 1" range="-2.0943951 2.0943951"', '<joint name="shoulder" axis="0 0 1"'),
    "one finger opens when told to close": lambda s: sub('<joint name="grip_right" type="slide" axis="0 1 0"', '<joint name="grip_right" type="slide" axis="0 -1 0"')(s),
}
def picture(xml):
    m = bench.world(xml, (.15, .09), (.1, -.1)); d = mujoco.MjData(m); mujoco.mj_forward(m, d)
    r = mujoco.Renderer(m, 400, 640); c = mujoco.MjvCamera(); c.lookat = [.09, 0, .06]; c.distance = .62; c.azimuth = 130; c.elevation = -25
    r.update_scene(d, c); im = r.render().copy().astype(int); r.close(); return im
def one(a):
    name, parts = a
    with tempfile.TemporaryDirectory() as t:
        p = Path(t)/"arm.xml"; p.write_text(FAULTS[name](SRC)); out = dict(fault=name)
        try: mujoco.MjModel.from_xml_path(str(p)); out["loads"] = True
        except Exception as e: return dict(out, loads=str(e))
        out["pixels_changed_percent"] = round(float((np.abs(picture(p) - picture(HERE/"reference/arm.xml")).max(2) > 12).mean()*100), 3)
        P = bench.load(HERE/"reference/policy.py"); out["placed_of_20"] = sum(bench.episode(P, s, p)["ok"] for s in range(200, 220))
        s = cd.score(None, p, parts); out["check_objects"] = s["mjcf_wrong"] + [f"motor {k} does not follow" for k, v in s["mjcf_moves"].items() if not v[1]]
        return out
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex: rows = list(ex.map(one, [(n, sys.argv[1]) for n in FAULTS]))
    Path(sys.argv[2]).write_text(json.dumps(rows, indent=1))
    for r in rows: print(r)
