"""Article figures and cover, drawn from the models. Usage: MUJOCO_GL=osmesa python figures.py"""
import math, os
os.environ.setdefault("MUJOCO_GL", "osmesa")
from pathlib import Path
import mujoco, numpy as np
from PIL import Image, ImageDraw, ImageFont
import bench, faults
ROOT = Path(__file__).resolve().parents[3]; OUT = ROOT/"website/robotics/claude-robot-building-tools"; OUT.mkdir(parents=True, exist_ok=True)
LOGO = ROOT/"docs/research/2026-11-30-acuila-designer/collegica-cover-lockup.png"
NAVY, AMBER, INK, PAPER = "#1F2A4D", "#C46F17", "#4A5168", "#FBFAF7"
font = lambda n, s: ImageFont.truetype(f"/usr/share/fonts/opentype/inter/{n}.otf", s)
SPEC = lambda: bench.HERE/"reference/arm.xml"

def shot(m, d, w, h, look, dist, az, el):
    m.vis.headlight.ambient[:] = .30; m.vis.headlight.diffuse[:] = .35; m.light_diffuse[:] = .45
    m.vis.global_.offwidth, m.vis.global_.offheight = max(w, 1600), max(h, 1000)
    r = mujoco.Renderer(m, h, w); c = mujoco.MjvCamera(); c.lookat = look; c.distance = dist; c.azimuth = az; c.elevation = el
    r.update_scene(d, c); a = r.render().copy(); im = Image.fromarray(a); r.close(); return im
def posed(xml, peg, target, **q):
    m = bench.world(xml, peg, target); d = mujoco.MjData(m)
    for k, v in q.items(): d.joint(k).qpos[0] = v
    mujoco.mj_forward(m, d); return m, d

def grid(tiles, out, cols=2, size=54):      # tiles: (picture, label). Labels stay readable when the page is 358 pixels wide
    w, h = tiles[0][0].size; g, top = 24, size + 30; rows = -(-len(tiles)//cols); im = Image.new("RGB", (cols*w + (cols+1)*g, rows*(h + top) + g), "white"); d = ImageDraw.Draw(im)
    for k, (p, t) in enumerate(tiles): x, y = g + (k % cols)*(w + g), (k//cols)*(h + top); d.text((x, y + 12), t, font=font("Inter-SemiBold", size), fill=NAVY); im.paste(p, (x, y + top))
    im.save(OUT/out, optimize=True)

def twins():
    import tempfile
    ims = []
    for name in ("nothing (the correct arm)", "elbow turns the wrong way"):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"arm.xml"; p.write_text(faults.FAULTS[name](faults.SRC))
            for q in ({}, dict(shoulder=.5, elbow=.9)):
                ims.append(shot(*posed(p, (.15, .09), (.1, -.1), **q), 748, 470, [.11, .02, .07], .47, 130, -25))
    grid(list(zip(ims, ("Correct, at rest", "Correct, after the order", "Faulty, at rest", "Faulty, same order"))), "looks-the-same.png")

def rod():
    ims = [shot(*posed(SPEC(), (.4, .4), (.4, -.4), lift=z), 1000, 560, [.185, 0, .105], .30, 90, -4) for z in (0, -.055)]
    grid(list(zip(ims, ("Lift at the top: post in the bar", "Lift at the bottom: post is out"))), "post-too-short.png", cols=1, size=46)

def strip():
    P = bench.load(bench.HERE/"results/runs/3-pick-and-place-1/policy.py"); ims = {}
    def f(m, d, k):
        if k in (0, 145, 330, 749): ims[k] = shot(m, d, 748, 470, [.02, .0, .05], .50, 150, -32)
    print(bench.episode(P, 1002, frame=f)); grid(list(zip(ims.values(), ("1. Find the peg", "2. Grip it", "3. Carry it", "4. Stand it up"))), "pick-and-place.png")

def cover():
    W, H, S = 1774, 887, 2; big = Image.new("RGB", (W*S, H*S), PAPER)
    m, d = posed(SPEC(), (.150, .110), (.04, -.15), shoulder=.95, elbow=-.75)
    q = min(bench.solutions(.150, .110), key=lambda k: -k[0]); d.joint("shoulder").qpos[0], d.joint("elbow").qpos[0] = q; d.joint("lift").qpos[0] = -.02
    m.geom("table").rgba[:] = [.94, .92, .88, 1]; m.geom("table").matid[0] = -1; mujoco.mj_forward(m, d)
    im = shot(m, d, 1000*S, H*S, [.065, .045, .080], .47, 205, -22)
    big.paste(im, ((W - 1000)*S, 0)); g = ImageDraw.Draw(big); g.polygon([(0, 0), (930*S, 0), (800*S, H*S), (0, H*S)], fill=PAPER)
    logo = Image.open(LOGO).convert("RGBA"); logo = logo.resize((logo.width*S, logo.height*S), Image.Resampling.LANCZOS); big.paste(logo, (86*S, 80*S), logo)
    x = 90*S
    for ch in "ROBOTICS": g.text((x, 292*S), ch, font=font("Inter-SemiBold", 24*S), fill=AMBER); x += g.textlength(ch, font=font("Inter-SemiBold", 24*S)) + 9*S
    g.text((86*S, 342*S), "The Robot Arm", font=font("InterDisplay-SemiBold", 92*S), fill=NAVY); g.text((86*S, 446*S), "That Passed", font=font("InterDisplay-SemiBold", 92*S), fill=AMBER)
    g.text((90*S, 590*S), "It worked every time.", font=font("Inter-Medium", 33*S), fill=INK); g.text((90*S, 634*S), "It still had a mistake in it.", font=font("Inter-Medium", 33*S), fill=INK)
    for w in (W, 900): big.resize((w, 887 if w == W else 450), Image.Resampling.LANCZOS).save(OUT/f"hero{'' if w == W else '-900'}.jpg", quality=90, optimize=True)
if __name__ == "__main__":
    import sys
    for n in sys.argv[1:] or ("twins", "rod", "strip", "cover"): globals()[n]()
