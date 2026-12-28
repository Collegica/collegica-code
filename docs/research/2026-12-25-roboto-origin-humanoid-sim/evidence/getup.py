"""Session D (optional extra): start lying down as in getup.npz, run
policy_getup.onnx, then hand over to the walking policy and walk.

The recording feeds the policy 46 numbers per step: target joint angles and
speeds, already in policy order. It is clamped at its last frame, as the deploy
code does. Runs 1 to 9 add random joint offsets of up to 0.05 rad and turn the
robot to a random heading.
"""
import json
import sys
from pathlib import Path

import mujoco
import numpy as np
import onnxruntime as ort

from rpo_runner import RPO, Robot


def getup(seed, on_state=None):
    r = Robot()
    net = ort.InferenceSession(str(RPO / "models/policy_getup.onnx"), providers=["CPUExecutionProvider"])
    clip = np.load(RPO / "motions/getup.npz")
    pos, vel = clip["joint_pos"], clip["joint_vel"]
    d = r.data
    r.reset()
    rng = np.random.default_rng(seed)
    d.qpos[2] = clip["body_pos_w"][0, 0, 2]
    turn = rng.uniform(-np.pi, np.pi) if seed else 0
    q = np.zeros(4)
    mujoco.mju_mulQuat(q, np.array([np.cos(turn / 2), 0, 0, np.sin(turn / 2)]),
                       clip["body_quat_w"][0, 0].astype(float))
    d.qpos[3:7] = q
    d.qpos[7:][r.p2j] = pos[0]
    if seed:
        d.qpos[7:] += rng.uniform(-.05, .05, 23)
    mujoco.mj_forward(r.model, d)
    front = np.zeros(9)
    mujoco.mju_quat2Mat(front, d.qpos[3:7])
    out = {"run": seed, "start_height_m": d.qpos[2], "chest_points_up_at_start": bool(front.reshape(3, 3)[2, 0] > 0.7)}

    def show(phase):
        if on_state:
            on_state(r, phase)
    up = None
    for k in range(325):  # 4.5 s clip, then 2 s on its last frame
        i = min(k, len(pos) - 1)
        f = r.frame(np.zeros(3))
        obs = np.concatenate([pos[i], vel[i], f[:6], f[9:]]).astype(np.float32)
        r.last = net.run(None, {net.get_inputs()[0].name: obs[None]})[0][0].astype(float)
        r.target = r.default.copy()
        r.target[r.p2j] += r.scale * r.last
        r.physics()
        good = d.qpos[2] > 0.6 and r.gravity_b()[2] < -0.9
        up = (up or d.time) if good else None
        show("getup")
    out |= {"upright_from_s": up, "height_after_getup_m": d.qpos[2], "gravity_z_after_getup": r.gravity_b()[2]}
    fell = None
    p0 = d.qpos[:2].copy()
    r.last[:] = 0
    r.hist = None
    for k in range(500):  # walking policy: 2 s standing, 8 s forward
        r.act(np.array([0.5 if k >= 100 else 0.0, 0, 0]))
        r.physics()
        if fell is None and (d.qpos[2] < 0.5 or r.gravity_b()[2] > -0.7):
            fell = d.time
        show("walk")
    out |= {"fell_after_handover_at_s": fell, "walked_m": np.hypot(*(d.qpos[:2] - p0))}
    return json.loads(json.dumps(out, default=float))


if __name__ == "__main__":
    res = [getup(s) for s in range(10)]
    (Path(sys.argv[1] if len(sys.argv) > 1 else "results") / "getup.json").write_text(json.dumps(res, indent=1))
    for x in res:
        print(x)
