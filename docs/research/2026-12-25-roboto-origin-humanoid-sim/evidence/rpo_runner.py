"""Run a published Roboto Origin policy in plain MuJoCo.

Written for this test. The observation layout, history order and torque law
were checked against RoboParty's configs (roboparty_inference) and its
BSD-3-Clause sim2sim_rpo.py (robolab 6b1c3d9); no upstream code is copied.
"""
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import mujoco
import numpy as np
import onnxruntime as ort
import yaml

UP = Path(os.environ.get("RPO_UP", "up"))
MJCF = UP / "rpo_description/mjcf/rpo.xml"
URDF = UP / "rpo_description/urdf/rpo.urdf"
RPO = UP / "roboparty_inference/robots/rpo"
FIELDS = (3, 3, 3, 23, 23, 23)  # ang_vel, gravity, command, q, dq, last action
DECIMATION = 4


def load_config(name="default"):
    text = (RPO / f"configs/{name}.yaml").read_text()
    return yaml.safe_load(text)["inference_node"]["ros__parameters"]


def urdf_effort():
    return {j.get("name"): float(j.find("limit").get("effort"))
            for j in ET.parse(URDF).getroot().iter("joint")
            if j.get("type") == "revolute"}


def yaw_of(q):
    w, x, y, z = q
    return np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


class Robot:
    def __init__(self, config="default", ankle=None, model=None):
        self.cfg = c = load_config(config)
        self.model = model or mujoco.MjModel.from_xml_path(str(MJCF))
        self.data = mujoco.MjData(self.model)
        self.hinges = [self.model.joint(i).name for i in range(1, self.model.njnt)]
        self.p2j = np.array(c["usd2urdf"])  # policy index -> robot joint index
        self.default = np.array(c["joint_default_angle"])
        self.kp, self.kd = np.array(c["kp"]), np.array(c["kd"])
        self.scale = c["action_scale"][0]
        lim = np.array(c["clip_cmd"]).reshape(3, 2)
        self.cmd_lo, self.cmd_hi = lim[:, 0], lim[:, 1]
        effort = urdf_effort()
        self.tau_max = np.array([effort[n] for n in self.hinges])
        if ankle:
            self.tau_max[["ankle" in n for n in self.hinges]] = ankle
        self.frames = c["frame_stacks"][0]
        self.order = c["obs_stack_orders"][0]
        so = ort.SessionOptions()
        so.intra_op_num_threads = 1
        self.net = ort.InferenceSession(str(RPO / "models" / c["model_names"][0]), so,
                                        providers=["CPUExecutionProvider"])
        self.net_in = self.net.get_inputs()[0].name
        self.noise = None
        self.reset()

    def reset(self, seed=0, joint=0.05, vel=0.1, spin=(0, 0, 0)):
        d = self.data
        mujoco.mj_resetData(self.model, d)
        d.qpos[7:] = self.default
        if seed:
            r = np.random.default_rng(seed)
            d.qpos[7:] += r.uniform(-joint, joint, 23)
            d.qvel[:2] = r.uniform(-vel, vel, 2)
            a = r.uniform(-np.pi, np.pi)
            d.qpos[3:7] = np.cos(a / 2), 0, 0, np.sin(a / 2)
            if any(spin):
                d.qvel[3:6] = r.uniform(-1, 1, 3) * spin
        mujoco.mj_forward(self.model, d)
        self.last = np.zeros(23)
        self.hist = None
        self.target = self.default.copy()
        self.tau = np.zeros(23)

    def gravity_b(self):
        w, x, y, z = self.data.qpos[3:7]
        # third row of the body-to-world rotation, negated
        return -np.array([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)])

    def frame(self, cmd):
        d = self.data
        cmd = np.clip(cmd, self.cmd_lo, self.cmd_hi)
        q = (d.qpos[7:] - self.default)[self.p2j]
        dq = d.qvel[6:][self.p2j]
        parts = [d.qvel[3:6].copy(), self.gravity_b(), cmd, q, dq, self.last]
        if self.noise is not None:
            for i, s in ((0, .2), (1, .05), (3, .03), (4, 1.75)):
                parts[i] = parts[i] + self.noise.uniform(-s, s, parts[i].shape)
        return np.concatenate(parts)

    def stack(self, f):
        """Oldest frame first; the first frame fills the history."""
        self.hist = (np.tile(f, (self.frames, 1)) if self.hist is None
                     else np.vstack([self.hist[1:], f]))
        if self.order == "frame_major":
            return self.hist.ravel()
        cuts = np.cumsum(FIELDS)[:-1]  # obs_major: each field's history together
        return np.concatenate([p.ravel() for p in np.split(self.hist, cuts, axis=1)])

    def infer(self, obs):
        return self.net.run(None, {self.net_in: obs[None].astype(np.float32)})[0][0].astype(float)

    def act(self, cmd):
        self.last = self.infer(self.stack(self.frame(cmd)))
        self.target = self.default.copy()
        self.target[self.p2j] += self.scale * self.last

    def physics(self, n=DECIMATION):
        d = self.data
        for _ in range(n):
            tau = self.kp * (self.target - d.qpos[7:]) - self.kd * d.qvel[6:]
            self.tau = np.clip(tau, -self.tau_max, self.tau_max)
            d.ctrl[:] = self.tau
            mujoco.mj_step(self.model, d)

    def state(self):
        d = self.data
        yaw = yaw_of(d.qpos[3:7])
        c, s = np.cos(yaw), np.sin(yaw)
        vx, vy = d.qvel[0], d.qvel[1]
        return (d.time, d.qpos[0], d.qpos[1], d.qpos[2], yaw, self.gravity_b()[2],
                c * vx + s * vy, -s * vx + c * vy, d.qvel[5],
                np.abs(self.tau / self.tau_max).max())


COLUMNS = "t,x,y,z,yaw,gravity_z,v_forward,v_left,yaw_rate,torque_fraction".split(",")
