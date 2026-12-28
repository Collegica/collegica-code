"""Lay the rendered scene, title and Collegica mark on a paper background.
Usage: hero_layout.py SCENE_PNG LOCKUP_PNG FONT_DIR OUT_STEM"""
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

scene, lockup, fonts, stem = sys.argv[1:]
W, H = 1774, 887
rng = np.random.default_rng(7)
grain = Image.fromarray((rng.normal(128, 26, (H, W))).clip(0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.3))
g = (np.asarray(grain).astype(float) - 128)[..., None] * 0.35
paper = Image.fromarray((np.array([248, 243, 232]) + g).clip(0, 255).astype("uint8")).convert("RGBA")
img = Image.alpha_composite(paper, Image.open(scene).convert("RGBA").resize((W, H)))
img.alpha_composite(Image.open(lockup).convert("RGBA"), (86, 80))
d = ImageDraw.Draw(img)
INK, RUST = (38, 48, 79), (156, 84, 26)
f = lambda n, s: ImageFont.truetype(f"{fonts}/{n}.ttf", s)
x = 94
for ch in "ROBOTICS":
    d.text((x, 288), ch, font=f("IBMPlexSans-Bold", 34), fill=RUST)
    x += d.textlength(ch, font=f("IBMPlexSans-Bold", 34)) + 9
d.text((90, 362), "Does the Open", font=f("InstrumentSerif-Regular", 110), fill=INK)
d.text((90, 470), "Humanoid Walk?", font=f("InstrumentSerif-Italic", 110), fill=RUST)
d.text((94, 672), "We ran its published files to find out", font=f("IBMPlexSans-Regular", 38), fill=INK)
rgb = img.convert("RGB")
rgb.save(f"{stem}.jpg", quality=88, optimize=True)
rgb.resize((900, 450), Image.LANCZOS).save(f"{stem}-900.jpg", quality=84, optimize=True)
