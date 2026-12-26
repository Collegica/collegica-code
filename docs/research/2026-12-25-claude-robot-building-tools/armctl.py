"""Drive the simulated arm from the command line. Time only passes while a command runs.

  python armctl.py DIR reset              start a new session in the folder DIR
  python armctl.py DIR state              joint angles, tip position, finger travel, simulated time
  python armctl.py DIR goto X Y           move the tip to X Y in millimetres (3 s)
  python armctl.py DIR height Z           move the tip to Z millimetres above the table (2 s). Range 4 to 59
  python armctl.py DIR grip open|close    (1 s) The fingers are 40 mm apart when open
  python armctl.py DIR sweep D            turn the shoulder at D degrees a second until told to stop. + is left
  python armctl.py DIR wait S             let S seconds pass
  python armctl.py DIR stop               stop where you are
  python armctl.py DIR report N done|not-done "what happened"      close instruction N

X points straight ahead of the base, Y to its left. The shoulder is at 0 0. The two links are 120 and 100 mm.
Commands print "ok" when the arm has received them.
"""
import json, math, sys
from pathlib import Path
import mujoco, numpy as np
import bench

def main(folder, verb, *a):
    f = Path(folder); f.mkdir(parents=True, exist_ok=True); st, log = f/"session.json", f/"log.jsonl"
    m = mujoco.MjModel.from_xml_path(str(bench.HERE/"reference/arm.xml")); d = mujoco.MjData(m)
    if verb == "reset":
        if st.exists(): sys.exit("a session already exists here")
        s = dict(qpos=d.qpos.tolist(), qvel=d.qvel.tolist(), time=0, now=[0]*4, goal=[0]*4, sweep=0, closed=0)
    else: s = json.loads(st.read_text())
    d.qpos[:], d.qvel[:], d.time = s["qpos"], s["qvel"], s["time"]; now, goal = np.array(s["now"], float), np.array(s["goal"], float)
    names = ("shoulder", "elbow", "lift", "grip"); vmax = np.array([1.0, 1.0, .05, .03])
    def run(sec):
        for _ in range(int(round(sec/.002))):
            if s["sweep"]: goal[0] = np.clip(goal[0] + math.radians(s["sweep"])*.002, -bench.SH, bench.SH)
            now[:] = now + np.clip(goal - now, -vmax*.002, vmax*.002)
            for i, n in enumerate(("shoulder", "elbow", "lift", "grip_left")): d.actuator(n).ctrl[0] = now[i]
            d.actuator("grip_right").ctrl[0] = now[3]; mujoco.mj_step(m, d)
    def state():
        mujoco.mj_forward(m, d); q = lambda n: float(d.joint(n).qpos[0]); t = d.site("tip").xpos*1000
        return dict(time_s=round(d.time, 2), shoulder_deg=round(math.degrees(q("shoulder")), 2), elbow_deg=round(math.degrees(q("elbow")), 2),
                    tip_mm=[round(float(x), 1) for x in t], finger_travel_mm=[round(q("grip_left")*1000, 1), round(q("grip_right")*1000, 1)],
                    shoulder_speed_deg_s=round(math.degrees(float(d.joint("shoulder").qvel[0])), 2))
    out = "ok"
    if verb == "state": out = json.dumps(state())
    elif verb == "goto":
        p = np.array([float(a[0]), float(a[1])])/1000; r = np.linalg.norm(p); s["sweep"] = 0
        p = p * np.clip(r, .0601, .2199)/max(r, 1e-9); q = bench.solutions(*p)
        if q: goal[:2] = min(q, key=lambda k: abs(k[0]-now[0]) + abs(k[1]-now[1]))
        run(3)
    elif verb == "height":
        if s["closed"] != 4: goal[2] = np.clip(float(a[0])/1000 - .059, -.055, 0)      # after report 4 the lift jams until report 5
        run(2)
    elif verb == "grip": goal[3] = {"open": 0, "close": .014}[a[0]]; run(1)
    elif verb == "sweep": s["sweep"] = float(a[0])
    elif verb == "wait": run(min(float(a[0]), 20))
    elif verb == "stop": s["sweep"] = 0; goal[:] = now; run(.5)
    elif verb == "report": s["closed"] = int(a[0]); assert a[1] in ("done", "not-done")
    elif verb != "reset": sys.exit(__doc__)
    s.update(qpos=d.qpos.tolist(), qvel=d.qvel.tolist(), time=d.time, now=now.tolist(), goal=goal.tolist()); st.write_text(json.dumps(s))
    with log.open("a") as h: h.write(json.dumps(dict(verb=verb, args=a, truth=state(), sweeping=s["sweep"])) + "\n")
    print(out)
if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit(__doc__)
    main(*sys.argv[1:])
