"""Draw the cover from the solver's own shapes. Colours are decorative.

    python cover.py SHORT_DIR LONG_DIR
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from figures import project

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "website/robotics/solver-checked-cad"
LOGO = ROOT / "docs/research/2026-11-30-acuila-designer/collegica-cover-lockup.png"
W, H, S = 1774, 887, 2
PAPER, NAVY, AMBER, INK = "#FBFAF7", "#1F2A4D", "#C46F17", "#4A5168"
AZ, EL = 50, 24


def face(name, size):
    return ImageFont.truetype(f"/usr/share/fonts/opentype/inter/{name}.otf", size * S)


def blend(stops, t):
    c = np.array([[int(s[i:i + 2], 16) for i in (1, 3, 5)] for s in stops], float)
    t = np.clip(t, 0, 1) * (len(c) - 1); i = np.minimum(t.astype(int), len(c) - 2)
    return c[i] + (c[i + 1] - c[i]) * (t - i)[:, None]


def wing(im, folder, at, scale, stops, top, bend=1.0, floor=95):
    f = np.load(Path(folder) / "fields.npz")
    xyz, u, vm, t = f["xyz"], f["u"], f["vm"], f["tris"][:, :3]
    mid = [xyz[:, 0].mean(), 0, 0]
    p = np.concatenate([(xyz + bend * u) * [1, s, 1] - mid for s in (1, -1)])
    tri = np.concatenate([t, t + len(xyz)]); value = np.concatenate([vm, vm])[tri].mean(1)
    X, Y, D, view = project(p, AZ, EL)
    sx, sy = (at[0] + X * scale) * S, (at[1] - Y * scale) * S
    flat = p.copy(); flat[:, 2] = -floor
    fx, fy, *_ = project(flat, AZ, EL)
    fx, fy = (at[0] + fx * scale) * S, (at[1] - fy * scale) * S
    shadow = Image.new("L", im.size, 0); g = ImageDraw.Draw(shadow)
    for k in tri:
        g.polygon([(fx[i], fy[i]) for i in k], fill=88)
    shadow = shadow.filter(ImageFilter.GaussianBlur(11 * S))
    im.paste(Image.new("RGB", im.size, "#6F6A5E"), (0, 0), shadow)
    n = np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]])
    n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
    n[(n @ view) > 0] *= -1
    lit = 0.62 + 0.40 * np.clip(n @ np.array([-0.52, -0.15, 0.84]), 0, 1)
    c = blend(stops, value / top) * lit[:, None]
    d = ImageDraw.Draw(im)
    for k in np.argsort(-D[tri].mean(1)):
        col = tuple(int(min(255, v)) for v in c[k])
        d.polygon([(sx[i], sy[i]) for i in tri[k]], fill=col, outline=col)


def main(short, long):
    im = Image.new("RGB", (W * S, H * S), PAPER)
    d = ImageDraw.Draw(im)
    d.polygon([(860 * S, H * S), (1240 * S, 0), (W * S, 0), (W * S, H * S)], fill="#EFEAE0")
    wing(im, long, (1268, 318), 0.92, ["#EAF0F4", "#8FB3C4", "#2F6378"], 11)
    wing(im, short, (1190, 690), 0.92, ["#F6E3C6", "#E9A652", "#B4481C"], 25)
    rng = np.random.default_rng(308)                # a little paper grain
    grain = Image.fromarray(rng.integers(116, 140, (H, W), dtype=np.uint8)).resize(im.size, Image.Resampling.BICUBIC)
    im = Image.blend(im, Image.merge("RGB", [grain] * 3), 0.035)
    d = ImageDraw.Draw(im)
    logo = Image.open(LOGO).convert("RGBA")
    logo = logo.resize((logo.width * S, logo.height * S), Image.Resampling.LANCZOS)
    im.paste(logo, (86 * S, 80 * S), logo)
    x = 90 * S
    for ch in "ROBOTICS":
        d.text((x, 292 * S), ch, font=face("Inter-SemiBold", 24), fill=AMBER)
        x += d.textlength(ch, font=face("Inter-SemiBold", 24)) + 9 * S
    d.text((86 * S, 342 * S), "Will This", font=face("InterDisplay-SemiBold", 112), fill=NAVY)
    d.text((86 * S, 464 * S), "Wing Hold?", font=face("InterDisplay-SemiBold", 112), fill=AMBER)
    d.text((90 * S, 622 * S), "An AI assistant, a solver", font=face("Inter-Medium", 33), fill=INK)
    d.text((90 * S, 666 * S), "and a second opinion.", font=face("Inter-Medium", 33), fill=INK)
    for w in (W, 900):
        im.resize((w, 887 if w == W else 450), Image.Resampling.LANCZOS).save(
            OUT / f"hero{'' if w == W else '-900'}.jpg", quality=90, optimize=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
