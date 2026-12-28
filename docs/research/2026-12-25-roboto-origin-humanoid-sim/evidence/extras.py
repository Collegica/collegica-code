"""Questions asked after seeing the main results. Labelled as such in the article.

1. Is it stepping or sliding? Foot contacts, and how fast a loaded sole moves.
2. Does the runner have to be right? The same walk with one thing wired wrong.
3. Is the sideways drift steering or balance? Feed heading error back as a turn
   command, with the gain (0.5) and turn limit from the training and deploy configs.
4. Does the physics step matter? The same walk at 0.001 s.
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import mujoco
import numpy as np

import rpo_runner
from rpo_runner import Robot, yaw_of

FEET = ("left_ankle_roll_link", "right_ankle_roll_link")


def sole_speeds(m, d, body, load=20.0):
    """Sideways speed of each foot at its loaded contact points (over 20 N)."""
    out, f, v, jp = [], np.zeros(6), np.zeros(3), np.zeros((3, m.nv))
    for i, c in enumerate(d.contact):
        a, b = m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]
        foot = b if a == 0 else a
        if 0 not in (a, b) or foot not in body:
            continue
        mujoco.mj_contactForce(m, d, i, f)
        if f[0] > load:
            mujoco.mj_jac(m, d, jp, None, c.pos, foot)
            out.append(float(np.hypot(*(jp @ d.qvel)[:2])))
    return out


def walk(job):
    kind, seed = job
    r = Robot()
    n = 4
    if kind == "wrong joint order":
        r.p2j = np.arange(23)
    if kind == "zero default pose":
        r.default = np.zeros(23)
    if kind == "history newest first":
        r.stack = lambda f, s=r.stack: s(f).reshape(10, 78)[::-1].ravel()
    if kind == "physics step 0.001 s":
        r.model.opt.timestep, n = 0.001, 20
    r.reset(seed)
    if kind == "zero default pose":  # start from the real stance, control about the wrong one
        r.data.qpos[7:] = r.cfg["joint_default_angle"]
    d, m = r.data, r.model
    body = [m.body(f).id for f in FEET]
    h0 = yaw_of(d.qpos[3:7])
    fell, start, touch, slip, lift, sole, knee = None, None, [], [], [], [], []
    for k in range(22 * 50):
        cmd = np.array([0.5 if k >= 100 else 0.0, 0, 0])
        if kind == "heading fed back":
            e = (h0 - yaw_of(d.qpos[3:7]) + np.pi) % (2 * np.pi) - np.pi
            cmd[2] = 0.5 * e
        if k == 100:
            start = d.qpos[:2].copy()
            hs = yaw_of(d.qpos[3:7]) if kind != "heading fed back" else h0
        r.act(cmd)
        r.physics(n)
        if d.qpos[2] < 0.5 or r.gravity_b()[2] > -0.7:
            fell = d.time
            break
        if k >= 100:
            on = [False, False]
            for c in d.contact:
                b = {m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]}
                for i in (0, 1):
                    on[i] |= b == {0, body[i]}
            touch.append(on)
            sole += sole_speeds(m, d, body)
            if on == [True, False]:
                knee.append(d.qpos[7 + r.hinges.index("left_knee_joint")])
            for i in (0, 1):
                lift.append(d.xpos[body[i]][2])
                if on[i]:
                    v = np.zeros(6)
                    mujoco.mj_objectVelocity(m, d, mujoco.mjtObj.mjOBJ_BODY, body[i], v, 0)
                    slip.append(np.hypot(*v[3:5]))
    out = {"kind": kind, "run": seed, "fell_at_s": fell}
    if fell is None:
        dx, dy = d.qpos[:2] - start
        out |= {"forward_m": np.cos(hs) * dx + np.sin(hs) * dy, "sideways_m": -np.sin(hs) * dx + np.cos(hs) * dy}
        t = np.array(touch)
        steps = [int(np.sum(~t[:-1, i] & t[1:, i])) for i in (0, 1)]
        out |= {"touchdowns_left_right": steps, "one_foot_share": float((t.sum(1) == 1).mean()),
                "both_feet_share": float((t.sum(1) == 2).mean()), "no_feet_share": float((t.sum(1) == 0).mean()),
                "median_ankle_speed_in_contact_mps": float(np.median(slip)),
                "sole_speed_mps_median_p95": [float(np.median(sole)), float(np.percentile(sole, 95))],
                "left_knee_rad_when_left_foot_alone_min_median": [float(min(knee)), float(np.median(knee))], "ankle_height_range_m": [min(lift), max(lift)]}
    return json.loads(json.dumps(out, default=float))


if __name__ == "__main__":
    kinds = ["as published", "wrong joint order", "zero default pose", "history newest first",
             "heading fed back", "physics step 0.001 s"]
    with Pool() as p:
        res = p.map(walk, [(k, s) for k in kinds for s in range(10)], chunksize=1)
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "results") / "extras.json"
    out.write_text(json.dumps(res, indent=1))
    for k in kinds:
        g = [r for r in res if r["kind"] == k]
        fell = [round(r["fell_at_s"], 2) for r in g if r["fell_at_s"]]
        side = [round(r["sideways_m"], 2) for r in g if not r["fell_at_s"]]
        fwd = [round(r["forward_m"], 2) for r in g if not r["fell_at_s"]]
        print(f"{k}: fell {len(fell)}/10 {fell}; forward {fwd}; sideways {side}")
    print({k: v for k, v in res[0].items()})
