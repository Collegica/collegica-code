"""Pictures for the second half. Usage: MUJOCO_GL=osmesa python figures2.py   (needs the runs' bar.step files in results/runs)"""
import os, sys, tempfile
os.environ.setdefault("MUJOCO_GL", "osmesa")
from pathlib import Path
import build123d as bd, mujoco, numpy as np
from PIL import Image, ImageDraw
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent)); from figures import font, grid, NAVY, INK, OUT

def render(solid, w, h):      # the cut face, at x = 40, is drawn in navy
    with tempfile.TemporaryDirectory() as t:
        bd.export_stl(solid, f"{t}/a.stl", tolerance=.03, angular_tolerance=.15); bd.export_stl(bd.Pos(-.3, 0, 0)*(solid & (bd.Pos(40.25, 0, 6)*bd.Box(.5, 60, 60))), f"{t}/b.stl")
        m = mujoco.MjModel.from_xml_string(f'''<mujoco><compiler meshdir="{t}"/><visual><global offwidth="{w}" offheight="{h}"/><headlight ambient=".42 .42 .42" diffuse=".38 .38 .38" specular="0 0 0"/><quality offsamples="8"/></visual>
          <asset><mesh name="a" file="a.stl" scale=".01 .01 .01" inertia="shell"/><mesh name="b" file="b.stl" scale=".01 .01 .01" inertia="shell"/><texture type="skybox" builtin="flat" rgb1=".984 .98 .969" rgb2=".984 .98 .969" width="8" height="8"/></asset>
          <worldbody><light pos="-.6 -2 3" dir=".2 .6 -1" diffuse=".45 .45 .45" castshadow="false"/><geom type="mesh" mesh="a" rgba=".85 .52 .16 1" contype="0" conaffinity="0"/><geom type="mesh" mesh="b" rgba=".12 .165 .30 1" contype="0" conaffinity="0"/></worldbody></mujoco>''')
    d = mujoco.MjData(m); mujoco.mj_forward(m, d); r = mujoco.Renderer(m, h, w); c = mujoco.MjvCamera(); c.lookat = [.70, 0, .06]; c.distance = .84; c.azimuth = 38; c.elevation = -26
    r.update_scene(d, c); im = Image.fromarray(r.render().copy()); r.close(); return im

def bars(runs):
    ring = bd.Pos(0, 0, 6)*bd.Cylinder(10, 12); guide = bd.Pos(100, 0, 6)*bd.Box(12.6, 12.6, 12); slab = bd.Pos(50, 0, 6)*bd.Box(100, 26, 12); disc = bd.Pos(0, 0, 6)*bd.Cylinder(13, 12)
    solid = (slab + disc + guide) - bd.Pos(0, 0, 6)*bd.Cylinder(4, 12) - bd.Pos(100, 0, 6)*bd.Box(6.6, 6.6, 12)
    show = [("Solid", "47 g", solid), ("The lightest", "15.5 g", bd.import_step(str(runs/"6-bar-plain-3/bar.step"))), ("With two walls", "16.2 g", bd.import_step(str(runs/"6-bar-t2c-3/bar.step")))]
    W, HH = 640, 290; o = Image.new("RGB", (1000, HH*3), (251, 250, 247)); q = ImageDraw.Draw(o)
    cut = bd.Pos(80, 0, 6)*bd.Box(80, 60, 60)                 # cut the bars open at x = 40 so that the inside shows
    for k, (name, mass, s) in enumerate(show):
        far = s & cut; far = max(far.solids(), key=lambda b: b.volume) if not isinstance(far, bd.Solid) else far
        o.paste(render(far, W, 380).crop((0, 72, W, 72 + HH)), (-60, k*HH)); q.text((500, k*HH + 95), name, font=font("Inter-SemiBold", 50), fill=NAVY); q.text((500, k*HH + 158), mass, font=font("Inter-Regular", 46), fill=INK)
    o.save(OUT/"three-bars.png", optimize=True)

def looks():
    box = (190, 135, 460, 375); tiles = [Image.open(H/f"pictures/look-{f}.png").convert("RGB").crop(box).resize((620, 551), Image.LANCZOS) for f in ("000", "003", "005", "008")]
    grid(list(zip(tiles, ("1. Look", "2. Blue has room", "3. Slide red clear", "4. Red fits now"))), "boxed-in.png", size=52)
if __name__ == "__main__": bars(H/"results/runs"); looks()
