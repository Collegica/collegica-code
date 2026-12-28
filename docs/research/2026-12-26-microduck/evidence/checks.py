"""Check our wiring before judging the robot. No walking happens here."""
import numpy as np, onnxruntime as ort, mujoco
from duck import Duck, BRAINS, brain, HOME
d = Duck(); ok = []
def say(name, good, detail=""):
    ok.append(good); print(f"{'ok  ' if good else 'FAIL'} {name} {detail}")
u = [d.names[i] for i in d.use]
for b in ("alpha_stand", "alpha_walking", "alpha_sitstand"):
    md = ort.InferenceSession(str(BRAINS / f"{b}.onnx")).get_modelmeta().custom_metadata_map
    say(f"{b}: joint order", md["joint_names"].split(",") == u)
    rest = np.array([float(x) for x in md["default_joint_pos"].split(",")])
    e = np.abs(rest - np.array([HOME[n] for n in u])).max()
    say(f"{b}: rest pose", e < 0.001, f"largest difference {e:.4f} rad")
base = d.obs()
for k, i in enumerate(d.use):
    d.place(); d.d.qpos[d.q[i]] += 0.1; mujoco.mj_forward(d.m, d.d)
    ch = np.flatnonzero(np.abs(d.obs() - base) > 1e-6)
    if list(ch) != [6 + k]: say(f"moving {d.names[i]}", False, str(ch)); break
else: say("moving one joint changes only its own input", True, "14 joints")
d.place(); a = 0.2; d.d.qpos[d.fq + 3:d.fq + 7] = [np.cos(a / 2), 0, np.sin(a / 2), 0]; mujoco.mj_forward(d.m, d.d)
g = d.gravity(); say("tilting 0.2 rad nose-down moves gravity forward", abs(g[0] - np.sin(a)) < 1e-6, np.round(g, 3))
d.place(); out = brain("alpha_stand")(d.obs()); say("standing brain gives ordinary answers", np.isfinite(out).all() and np.abs(out).max() < 3, np.round(out, 2))
mass = d.m.body_subtreemass[d.trunk]; print(f"model mass {mass:.3f} kg, servos {len(d.names)}")
print({m: d.motors.count(m) for m in set(d.motors)}); raise SystemExit(not all(ok))
