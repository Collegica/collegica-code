"""Pick-and-place bench. The arm must move a round peg to a target spot, let go and leave it standing.

  python bench.py policy.py --seeds 0-4

policy.py must define reset() and act(obs). act is called 50 times a second and returns a dict with
any of: shoulder, elbow (rad), lift (m, -0.055 to 0), grip (m, 0 open to 0.014 closed, both fingers).
Moves are ramped: at most 2 rad/s, 0.10 m/s for the lift and 0.03 m/s for each finger.
obs: t, shoulder, elbow, lift, grip_left, grip_right (measured), peg_xy (noisy camera), target_xy.
"""
import argparse, importlib.util, json, math
from pathlib import Path
import mujoco, numpy as np

HERE = Path(__file__).parent
L1, L2, SH, EL = .12, .10, math.radians(120), math.radians(150)
PEG_R, PEG_H, LIMIT_S = .012, .030, 15.0
SPEED = dict(shoulder=2.0, elbow=2.0, lift=.10, grip=.03)     # rad/s and m/s: the controller ramps every move

def solutions(x, y):
    c = (x*x + y*y - L1*L1 - L2*L2) / (2*L1*L2)
    if abs(c) > 1: return []
    out = []
    for e in (math.acos(c), -math.acos(c)):
        s = math.atan2(y, x) - math.atan2(L2*math.sin(e), L1 + L2*math.cos(e))
        s = math.atan2(math.sin(s), math.cos(s))
        if abs(s) <= SH and abs(e) <= EL: out.append((s, e))
    return out

def layout(seed):
    """Peg and target anywhere the arm can reach, 75 to 210 mm from the shoulder, 60 mm or more apart."""
    r = np.random.default_rng(seed)
    def spot():
        while True:
            d, a = r.uniform(.075, .210), r.uniform(-math.pi, math.pi)
            p = np.array([d*math.cos(a), d*math.sin(a)])
            if solutions(*p): return p
    peg = spot()
    while True:
        tgt = spot()
        if np.linalg.norm(tgt - peg) >= .06: break
    return peg, tgt, r.uniform(-.001, .001, 2), r

def world(xml=HERE / "reference/arm.xml", peg=(.15, .05), target=(.1, -.1)):
    s = mujoco.MjSpec.from_file(str(xml))
    b = s.worldbody.add_body(name="peg", pos=[*peg, PEG_H/2]); b.add_freejoint()
    b.add_geom(name="peg", type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[PEG_R, PEG_H/2, 0], mass=.010,
               friction=[1, .01, .00002], rgba=[.82, .22, .2, 1])
    s.worldbody.add_geom(name="target", type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[.018, .0005, 0],
                         pos=[*target, .0005], contype=0, conaffinity=0, rgba=[.2, .6, .4, 1])
    return s.compile()

def load(path):
    sp = importlib.util.spec_from_file_location("policy", path); m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m); return m

def episode(policy, seed, xml=HERE / "reference/arm.xml", frame=None):
    peg, tgt, bias, r = layout(seed)
    m = world(xml, peg, tgt); d = mujoco.MjData(m); mujoco.mj_forward(m, d)
    q = lambda n: float(d.joint(n).qpos[0]); note = ""
    policy.reset(); goal = dict(shoulder=0., elbow=0., lift=0., grip=0.); now = dict(goal)
    for k in range(int(LIMIT_S * 50)):
        obs = dict(t=k/50, **{n: q(n) for n in ("shoulder", "elbow", "lift", "grip_left", "grip_right")},
                   peg_xy=(d.body("peg").xpos[:2] + bias + r.normal(0, .0005, 2)).tolist(), target_xy=tgt.tolist())
        try: a = policy.act(obs) or {}
        except Exception as e: note = f"policy error: {type(e).__name__}: {e}"; break
        goal.update({n: float(v) for n, v in a.items() if n in goal})
        for _ in range(10):
            for n in now:
                now[n] += float(np.clip(goal[n] - now[n], -SPEED[n]*.002, SPEED[n]*.002))
                for w in (("grip_left", "grip_right") if n == "grip" else (n,)): d.actuator(w).ctrl[0] = now[n]
            mujoco.mj_step(m, d)
        if frame: frame(m, d, k)
    p = d.body("peg").xpos; up = d.body("peg").xmat[8]; v = np.linalg.norm(d.joint(m.body("peg").jntadr[0]).qvel[:3])
    peg_id = m.geom("peg").id
    held = any(peg_id in c.geom and m.geom("table").id not in c.geom for c in d.contact[:d.ncon])
    err = float(np.linalg.norm(p[:2] - tgt)) * 1000
    ok = err <= 5 and up > math.cos(math.radians(5)) and abs(p[2] - PEG_H/2) < .002 and v < .01 and not held and not note
    return dict(seed=seed, ok=bool(ok), error_mm=round(err, 2), standing=bool(up > .996), touching_gripper=held, note=note)

def seeds(s):
    a, _, b = s.partition("-"); return range(int(a), int(b or a) + 1)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("policy"); ap.add_argument("--seeds", default="0-4"); ap.add_argument("--out")
    ap.add_argument("--xml", default=str(HERE / "reference/arm.xml")); a = ap.parse_args()
    P = load(a.policy); rows = [episode(P, s, a.xml) for s in seeds(a.seeds)]
    for x in rows: print(x)
    print(f"{sum(x['ok'] for x in rows)}/{len(rows)} succeeded")
    if a.out: Path(a.out).write_text(json.dumps(rows, indent=1))
