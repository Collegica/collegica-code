"""Films of the measured runs, drawn with plain blocks. Usage: render.py OUT_DIR [still | replay POSES.json]

The maker's shape files are CC BY-NC-SA (non-commercial), so none is drawn. Each body part
is a box of the same mass spread, worked out from the Apache-2.0 robot description, plus a
beak and two feet of our own. Needs MUJOCO_GL=egl or osmesa, and ffmpeg.
"""
import subprocess, sys
from pathlib import Path
import mujoco, numpy as np
from duck import Duck, brain, EVERY, DT

W, H, FPS = 960, 540, 25
YELLOW, ORANGE, TEAL, NAVY, CREAM = (.93, .72, .25, 1), (.80, .42, .16, 1), (.36, .56, .53, 1), (.17, .21, .38, 1), (.95, .91, .82, 1)

def stage():
    """A bare floor and lights; the duck is painted on top of it."""
    s = mujoco.MjSpec.from_string('''<mujoco><statistic extent="1" center="0 0 .1"/><visual><headlight ambient=".45 .45 .46" diffuse=".35 .35 .35" specular="0 0 0"/><quality shadowsize="4096"/><map shadowclip="1"/><global offwidth="960" offheight="540"/></visual>
    <asset><texture type="skybox" builtin="gradient" rgb1=".98 .97 .95" rgb2=".82 .88 .91" width="256" height="256"/>
    <texture type="2d" name="t" builtin="checker" rgb1=".87 .85 .80" rgb2=".82 .80 .75" width="200" height="200"/><material name="m" texture="t" texuniform="true" texrepeat="10 10"/></asset>
    <worldbody><light directional="true" pos="0 0 3" dir="-.3 .4 -1" diffuse=".55 .54 .52" castshadow="true"/><geom type="plane" size="20 20 .1" material="m"/></worldbody></mujoco>''')
    return s.compile()

def color(name):
    if name == "trunk_base": return YELLOW
    if name == "bottom_head_shell": return YELLOW
    if "ankle" in name or name == "jaw": return ORANGE
    return TEAL

class Film:
    def __init__(self, path=None):
        self.m = stage(); self.d = mujoco.MjData(self.m); mujoco.mj_forward(self.m, self.d)
        self.r = mujoco.Renderer(self.m, H, W); self.cam = mujoco.MjvCamera()
        self.cam.distance, self.cam.azimuth, self.cam.elevation = .56, 118, -12
        self.at = None; self.boxes = None
        self.p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
             "-c:v", "libx264", "-crf", "29", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE) if path else None
    def add(self, size, pos, mat, rgba, kind=mujoco.mjtGeom.mjGEOM_BOX):
        g = self.r.scene.geoms[self.r.scene.ngeom]
        mujoco.mjv_initGeom(g, kind, np.asarray(size, float), np.asarray(pos, float), np.asarray(mat, float).ravel(), np.asarray(rgba, np.float32))
        self.r.scene.ngeom += 1
    def frame(self, duck):
        m, d = duck.m, duck.d; p = d.qpos[duck.fq:duck.fq + 3]
        goal = np.array([p[0], p[1], .105]); self.at = goal if self.at is None else self.at + .2 * (goal - self.at)
        self.cam.lookat[:] = self.at
        self.d.light_xpos[0] = self.at + [.6, -.8, 2.0]; self.r.update_scene(self.d, self.cam)
        for b in range(1, m.nbody):
            mass, I = m.body_mass[b], m.body_inertia[b]
            if mass < 1e-3: continue
            half = np.sqrt(np.maximum(1.5 * (I.sum() - 2 * I) / mass, 1e-8)); name = m.body(b).name
            half = np.clip(half, .004, None); self.add(half, d.xipos[b], d.ximat[b], color(name))
            if name == "bottom_head_shell":  # two eyes, on the sides of the head
                R, look = d.ximat[b].reshape(3, 3), d.xmat[m.body("trunk_base").id].reshape(3, 3)
                fwd, side = np.argmax(np.abs(R.T @ look[:, 0])), np.argmax(np.abs(R.T @ look[:, 1])); up = 3 - fwd - side
                for k in (-1, 1):
                    e = np.zeros(3); e[fwd] = .45 * half[fwd] * np.sign(R[:, fwd] @ look[:, 0]); e[side] = k * half[side]; e[up] = .25 * half[up] * np.sign(R[2, up])
                    self.add((.009, .009, .009), d.xipos[b] + R @ e, np.eye(3), NAVY, mujoco.mjtGeom.mjGEOM_SPHERE)
        for k in range(0, 9):  # a stripe across the floor every half metre
            self.add((.006, .30, .0006), (k * .5, 0, .0006), np.eye(3), NAVY if k % 2 == 0 else TEAL)
        for side in ("left", "right"):
            s = [i for i in range(m.nsite) if side in (m.site(i).name or "") and "foot" in m.site(i).name][0]
            self.add((.030, .020, .004), d.site_xpos[s] + d.site_xmat[s].reshape(3, 3) @ [0, 0, .004], d.site_xmat[s], ORANGE)
        return self.r.render()
    def shoot(self, duck): self.p.stdin.write(self.frame(duck).tobytes())
    def close(self):
        self.p.stdin.close(); self.p.wait()

def film(path, plan, pose="home", keep=None):
    """plan: list of (seconds, brain name or None, forward command)"""
    f = Film(path); d = Duck(seed=1000); d.place(pose); n = 0
    fs = {k: brain(k) for k in {p[1] for p in plan} if k}
    for secs, b, v in plan:
        for _ in range(round(secs / DT)):
            if n % EVERY == 0 and b: d.think(fs[b], (v, 0, 0))
            if n % (EVERY * 2) == 0: f.shoot(d)
            d.tick(); n += 1
    f.close(); print(path.name, np.round(d.state(), 3))

def replay(path, record, secs):
    """Draw a run of the maker's program from the poses it reported."""
    import json
    f = Film(path); d = Duck(); rec = json.load(open(record)); t0 = rec[0][0]; k = 0
    for n in range(int(secs * FPS)):
        while k + 1 < len(rec) and rec[k][0] < t0 + n / FPS: k += 1
        _, trunk, quat, joints = rec[k]; d.d.qpos[:] = 0
        d.d.qpos[d.fq:d.fq + 7] = trunk + quat; d.d.qpos[d.q] = joints; mujoco.mj_forward(d.m, d.d); f.shoot(d)
    f.close(); print(path.name)

if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    if "still" in sys.argv:
        from PIL import Image
        d = Duck(); print([d.m.body(b).name for b in range(d.m.nbody)], [d.m.site(i).name for i in range(d.m.nsite)])
        Image.fromarray(Film().frame(d)).save(out / "still.png"); d.place("sit"); Image.fromarray(Film().frame(d)).save(out / "sit.png")
    elif "replay" in sys.argv:
        replay(out / "microduck-getting-up.mp4", sys.argv[3], 9)
    else:
        S, WK = "alpha_stand", "alpha_walking"
        only = [a for a in sys.argv[2:]]
        if not only or "walk" in only: film(out / "microduck-walk.mp4", [(1.5, S, 0), (8, WK, .30), (1.5, S, 0)])
        if not only or "push-off" in only: film(out / "microduck-push-off.mp4", [(1, S, 0), (4, WK, .15), (2, WK, .30), (5, WK, .15)])
        if not only or "no-brain" in only: film(out / "microduck-no-brain.mp4", [(3, None, 0)])
