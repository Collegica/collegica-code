"""Session B: is our runner wired up right? Run before judging the policy."""
import ast
import sys

import numpy as np
import mujoco

from rpo_runner import MJCF, UP, Robot

r = Robot()
m, d = r.model, r.data
ok = {}

print(f"loaded: nq {m.nq}, nv {m.nv}, motors {m.nu}, mass {m.body_subtreemass[0]:.2f} kg, "
      f"step {m.opt.timestep}, base z {m.body('base_link').pos[2]}")

print("\n1. motor order equals hinge order")
motors = [m.joint(m.actuator_trnid[i, 0]).name for i in range(m.nu)]
ok[1] = motors == r.hinges
print("  ", ok[1])

print("\n2. policy-to-joint mapping is a permutation, and matches the training code's own list")
src = (UP / "robolab/robolab/assets/robots/roboparty.py").read_text()
train = next(ast.literal_eval(n.value) for n in ast.parse(src).body
             if isinstance(n, ast.Assign) and n.targets[0].id == "RPO_JOINT_ORDER")
mapped = [r.hinges[j] for j in r.p2j]
ok[2] = sorted(r.p2j) == list(range(23)) and mapped == list(train)
print("  ", ok[2])
for i, j in enumerate(r.p2j):
    print(f"   policy {i:2d} -> joint {j:2d} {r.hinges[j]}")

print("\n3. default pose, base held in the air: set angles, then 3 s on the gains")
ranges = m.jnt_range[1:]
inside = np.all((r.default >= ranges[:, 0]) & (r.default <= ranges[:, 1]))
exact = all(d.joint(n).qpos[0] == a for n, a in zip(r.hinges, r.default))
# Bolt the base down by removing its free joint; resetting a free base every step
# would leave the robot in free fall and hide any sag.
spec = mujoco.MjSpec.from_file(str(MJCF))
spec.delete(spec.joint("floating_base_joint"))
spec.body("base_link").pos = [0, 0, 1.5]
fm = spec.compile()
fd = mujoco.MjData(fm)
fd.qpos[:] = r.default
for _ in range(600):
    fd.ctrl[:] = np.clip(r.kp * (r.default - fd.qpos) - r.kd * fd.qvel, -r.tau_max, r.tau_max)
    mujoco.mj_step(fm, fd)
sag = fd.qpos - r.default
for n, a, s in zip(r.hinges, r.default, sag):
    print(f"   {n:26s} default {a:+.2f}  after 3 s {a + s:+.4f}")
ok[3] = bool(inside and exact and np.abs(sag).max() < 0.1)
print(f"   {ok[3]} (inside limits {inside}, exact when set {exact}, largest sag {np.abs(sag).max():.4f} rad)")

print("\n4. moving one joint changes one matching observation entry")
r.reset()
f0, good = r.frame(np.zeros(3)), True
for i, j in enumerate(r.p2j):
    r.reset()
    d.qpos[7 + j] += 0.1
    d.qvel[6 + j] += 0.2
    diff = r.frame(np.zeros(3)) - f0
    want = np.zeros(78)
    want[9 + i], want[32 + i] = 0.1, 0.2
    good &= np.allclose(diff, want, atol=1e-12)
r.reset()
a = 0.1  # nose down by 0.1 rad about +y
d.qpos[3:7] = np.cos(a / 2), 0, np.sin(a / 2), 0
d.qvel[3:6] = 0.1, 0.2, 0.3
mujoco.mj_forward(m, d)
g = r.gravity_b()
R = np.zeros(9)
mujoco.mju_quat2Mat(R, d.sensor("orientation").data)
imu = (np.allclose(g, -R.reshape(3, 3)[2]) and np.allclose(d.sensor("angular-velocity").data, d.qvel[3:6]))
one, two = np.full(78, 1.0), np.full(78, 2.0)
r.hist = None
r.stack(one)
s = r.stack(two)
hist = bool(np.all(s[:-78] == 1) and np.all(s[-78:] == 2) and s.size == 780)
ok[4] = bool(good and imu and g[0] > 0 and hist)
print(f"   {ok[4]} (joints {good}, matches the model's IMU sensors {imu}, "
      f"nose-down gravity {np.round(g, 3)}, history oldest first {hist})")

print("\n5. standing on the gains alone, no policy, base free, 5 s (recorded, not scored)")
r.reset()
fell = None
for k in range(1000):
    r.physics(1)
    if fell is None and (d.qpos[2] < 0.5 or r.gravity_b()[2] > -0.7):
        fell = d.time
print(f"   fell at {fell:.2f} s" if fell else f"   still up, base height {d.qpos[2]:.3f} m, gravity z {r.gravity_b()[2]:.3f}")

print("\n6. policy output is finite and 23 long")
r.reset()
z = r.infer(np.zeros(780))
s = r.infer(r.stack(r.frame(np.zeros(3))))
ok[6] = bool(z.shape == s.shape == (23,) and np.isfinite(z).all() and np.isfinite(s).all())
print(f"   {ok[6]} (largest output: zero input {np.abs(z).max():.3f}, standing input {np.abs(s).max():.3f})")

print("\nscored checks:", ok)
sys.exit(not all(ok.values()))
