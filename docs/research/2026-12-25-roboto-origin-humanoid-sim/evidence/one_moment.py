"""The worked example in the article: one policy step of walk run 0, in numbers."""
import numpy as np

from rpo_runner import Robot

r = Robot()
j = r.hinges.index("left_knee_joint")
i = int(np.where(r.p2j == j)[0][0])
for k in range(513):
    cmd = np.array([0.5 if k >= 100 else 0, 0, 0])
    if k == 512:
        q, dq = r.data.qpos[7 + j], r.data.qvel[6 + j]
        r.act(cmd)
        t = r.target[j]
        raw = r.kp[j] * (t - q) - r.kd[j] * dq
        print(f"t={r.data.time:.2f}s knee {q:.3f} rad, speed {dq:.3f} rad/s; policy output {r.last[i]:.3f}; "
              f"target {r.default[j]} + 0.25*{r.last[i]:.3f} = {t:.3f}; "
              f"torque 150*({t:.3f}-{q:.3f}) - 5*{dq:.3f} = {raw:.1f} N m (limit {r.tau_max[j]:.0f})")
    else:
        r.act(cmd)
    r.physics()
