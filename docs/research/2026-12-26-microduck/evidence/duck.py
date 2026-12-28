"""A small runner for the simulated Microduck: maker's model + maker's brains + BAM servos.

Paths come from the environment: MICRODUCK_RL, BRAINS. Rhoban's bam must be importable.
"""
import os, sys
from pathlib import Path
import numpy as np, mujoco, onnxruntime as ort

RL = Path(os.environ["MICRODUCK_RL"]); BRAINS = Path(os.environ["BRAINS"])
sys.path.insert(0, str(RL / "src"))
from bam.model import load_model
from bam.mujoco import MujocoController
from mjlab_microduck import bam_servos

DT, EVERY = 0.005, 4
METAL = ((r"(left|right)_hip_pitch|(left|right)_knee|neck_pitch", "xl330m288t-MG"),)
SOLREF, SOLIMP = (-5.0e4, -2.0e2), (0.99, 0.9999, 0.001, 0.5, 2.0)
HOME = dict(left_hip_yaw=0.0, left_hip_roll=-0.0873, left_hip_pitch=-0.4579, left_knee=-0.0049,
            left_ankle=0.4530, neck_pitch=0.3491, head_pitch=0.3491, head_yaw=0.0, head_roll=0.0,
            mouth=0.0, right_hip_yaw=0.0, right_hip_roll=0.0873, right_hip_pitch=0.4579,
            right_knee=0.0049, right_ankle=-0.4530)
MOUTH_CLOSED = -0.0872664626
SCENES = Path(os.environ.get("BODY", RL / "src/mjlab_microduck/robot/microduck"))  # BODY: another revision of the model


def brain(name):
    o = ort.SessionOptions(); o.intra_op_num_threads = 1
    s = ort.InferenceSession(str(BRAINS / f"{name}.onnx"), o)
    return lambda obs: s.run(None, {"obs": obs[None].astype(np.float32)})[0][0]


class Duck:
    def __init__(self, scene="scene_backlash.xml", servos="bam", delay=(3, 6), seed=0, vin=7.4):
        self.rng = np.random.default_rng(seed); self.delay = delay; self.servos = servos
        spec = mujoco.MjSpec.from_file(str(SCENES / scene))
        acts = [a for a in spec.actuators if not str(a.target).startswith("passive_")]
        self.names = [a.name for a in acts]
        if servos == "bam":
            base = load_model(motor_name="xl330", model="m6")
            base.actuator.kp, base.actuator.vin, base.actuator.max_current = 200.0, vin, None
            car, per, self.motors = bam_servos.resolve_joint_models(self.names, "xl330", "m6", METAL, base)
            lim = max(vin * m.kt.value / m.R.value for m in per)
            car.actuator.kp, car.actuator.vin, car.actuator.max_current = 200.0, vin, None
            for a in acts:
                a.set_to_motor(); a.forcelimited = True; a.forcerange = (-lim, lim)
                a.ctrllimited = False; a.gear = [1.0, 0, 0, 0, 0, 0]
                j = next(j for j in spec.joints if j.name == a.name)
                j.damping = np.zeros((3, 1)); j.frictionloss = 0.0
                j.solref_friction, j.solimp_friction = SOLREF, SOLIMP
            bam_servos.vectorize_parameters(car, per)
        self.m = spec.compile(); self.m.opt.timestep = DT; self.d = mujoco.MjData(self.m)
        self.act = [self.m.actuator(n).id for n in self.names]
        jid = [self.m.joint(n).id for n in self.names]
        self.q, self.v = self.m.jnt_qposadr[jid], self.m.jnt_dofadr[jid]
        self.ctl = MujocoController(car, self.names, self.m, self.d, vin_drop_gain=0.1, vin_min=6.0) \
            if servos == "bam" else None
        self.use = [i for i, n in enumerate(self.names) if n != "mouth"]
        self.home = np.array([HOME[n] for n in self.names])
        free = self.m.joint("trunk_base_freejoint").id
        self.fq, self.fv = self.m.jnt_qposadr[free], self.m.jnt_dofadr[free]
        self.trunk = self.m.body("trunk_base").id
        self.gyro = self.m.sensor("imu_ang_vel").adr[0]
        self.place()

    def place(self, pose="home", jitter=0.0, push=0.0):
        d = self.d; mujoco.mj_resetData(self.m, d); self.last = np.zeros(14)
        d.qpos[self.fq:self.fq + 7] = [0, 0, 0.125, 1, 0, 0, 0]
        d.qpos[self.q] = self.home
        if pose == "sit":
            d.qpos[:] = self.m.key("SIT").qpos
        d.qpos[self.q] += self.rng.uniform(-jitter, jitter, len(self.names))
        d.qvel[self.fv:self.fv + 2] = self.rng.uniform(-push, push, 2)
        if "mouth" in self.names: d.qpos[self.q[self.names.index("mouth")]] = MOUTH_CLOSED  # the August body has none
        self.target = d.qpos[self.q].copy(); self.hist = [self.target.copy()] * (self.delay[1] + 1)
        if self.ctl: self.ctl.last_ts = 0.0; self.ctl.reset(d.qpos)
        mujoco.mj_forward(self.m, d)

    def gravity(self):
        return -self.d.xmat[self.trunk].reshape(3, 3)[2]

    def obs(self, cmd=(0, 0, 0)):
        d, u = self.d, self.use
        return np.concatenate([d.sensordata[self.gyro:self.gyro + 3], self.gravity(),
                               (d.qpos[self.q] - self.home)[u], d.qvel[self.v][u], self.last,
                               cmd, np.zeros(10)])

    def think(self, f, cmd=(0, 0, 0)):
        self.last = np.asarray(f(self.obs(cmd)), float)
        self.target[self.use] = self.home[self.use] + self.last

    def tick(self):
        """One 5 ms physics step."""
        self.hist = self.hist[1:] + [self.target.copy()]
        t = self.hist[-1 - int(self.rng.integers(self.delay[0], self.delay[1] + 1))]
        if self.ctl:
            self.ctl.q_target = t.copy(); self.ctl.update()
        else:
            self.d.ctrl[self.act] = t
        mujoco.mj_step(self.m, self.d)

    def state(self):
        g = self.gravity(); w, x, y, z = self.d.qpos[self.fq + 3:self.fq + 7]
        return (*self.d.qpos[self.fq:self.fq + 3], np.degrees(np.arccos(np.clip(-g[2], -1, 1))),
                np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
