"""Article picture and cover, drawn locally. Usage: python3 figures.py [reach] [cover]   (Pillow and matplotlib)"""
import json, math, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
NAVY, TEAL, AMBER, INK, PAPER, RED, SAND = "#1F2A4D", "#34746E", "#C46F17", "#4A5168", "#FBFAF7", "#A8402F", "#E9E3D6"
font = lambda n, s: ImageFont.truetype(f"/usr/share/fonts/opentype/inter/{n}.otf", s)

def reach():
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager as fm
    for f in ("Inter-Regular", "Inter-SemiBold"): fm.fontManager.addfont(f"/usr/share/fonts/opentype/inter/{f}.otf")
    plt.rcParams["font.family"] = "Inter"
    good = {tuple(p) for p in json.loads((HERE/"results/workspace.json").read_text())["result"]["accepted_points"]}
    grid = [(x, y) for x in range(-450, 451, 10) for y in range(-450, 451, 10)]
    bad = [p for p in grid if p not in good]
    fig, ax = plt.subplots(figsize=(8, 8.9), dpi=170, facecolor=PAPER); ax.set_facecolor(PAPER)
    ax.scatter(*zip(*bad), s=5, color="#C9C6BE", linewidths=0); ax.scatter(*zip(*good), s=15, color=TEAL, linewidths=0)
    ax.add_patch(plt.Rectangle((-457, -457), 914, 914, fill=False, ec=NAVY, lw=2.5))
    a = [(0, 0), (0, 250), (-200, 250)]
    ax.plot(*zip(*a), color=PAPER, lw=12, solid_capstyle="round", zorder=4); ax.plot(*zip(*a), color=AMBER, lw=7, solid_capstyle="round", zorder=5)
    ax.scatter(*zip(*a), s=95, color=NAVY, edgecolors=PAPER, linewidths=2, zorder=6)
    box = dict(facecolor=PAPER, edgecolor="none", pad=3)
    ax.annotate("farthest left\nthe hand can go:\nx = −200", (-207, 246), (-435, 110), color=NAVY, fontsize=14, va="center", bbox=box, zorder=7, arrowprops=dict(arrowstyle="-", color=NAVY, lw=1.5))
    ax.text(-435, -60, "refused here,\nthough the label\nsays yes", color=NAVY, fontsize=14, va="center", bbox=box, zorder=7)
    ax.text(312, 0, "accepted", color=NAVY, fontsize=14, va="center", ha="center", bbox=box, zorder=7)
    ax.set_title("The label promises the whole square.\nThe arm accepts the green part.", fontsize=19, fontweight="semibold", color=NAVY, loc="left", pad=14)
    ax.set_aspect("equal"); ax.set_xlim(-480, 480); ax.set_ylim(-480, 480); ax.set_xticks([-450, -200, 0, 200, 450]); ax.set_yticks([-450, -200, 0, 200, 450])
    ax.tick_params(colors=INK, labelsize=13, length=0); ax.set_xlabel("x, millimetres", color=INK, fontsize=14); ax.set_ylabel("y, millimetres", color=INK, fontsize=14)
    for s in ax.spines.values(): s.set_visible(False)
    fig.tight_layout(); fig.savefig(ROOT/"website/robotics/mhs-openmhs/reach.png", facecolor=PAPER); print(len(good), len(bad))

def cover():
    W, H, S = 1774, 887, 2; im = Image.new("RGB", (W*S, H*S), PAPER)
    def piece(draw, blur=9, off=(7, 11), dark=70):           # one sheet of paper with its soft shadow
        nonlocal im
        m = Image.new("L", im.size, 0); draw(ImageDraw.Draw(m), 255)
        sh = Image.new("L", im.size, 0); sh.paste(m, (off[0]*S, off[1]*S)); sh = sh.filter(ImageFilter.GaussianBlur(blur*S)).point(lambda v: v*dark//255)
        im = Image.composite(Image.new("RGB", im.size, "#3B3A36"), im, sh); return m
    def add(color, draw, **kw):
        nonlocal im
        m = piece(draw, **kw); im = Image.composite(Image.new("RGB", im.size, color), im, m)
    P = lambda pts: [(x*S, y*S) for x, y in pts]
    poly = lambda pts: (lambda d, f: d.polygon(P(pts), fill=f))
    rr = lambda x0, y0, x1, y1, r: (lambda d, f: d.rounded_rectangle((x0*S, y0*S, x1*S, y1*S), r*S, fill=f))
    disc = lambda x, y, r: (lambda d, f: d.ellipse(((x-r)*S, (y-r)*S, (x+r)*S, (y+r)*S), fill=f))
    def link(a, b, w):
        (x0, y0), (x1, y1) = a, b; n = math.hypot(x1-x0, y1-y0); ux, uy = (y1-y0)/n*w/2, -(x1-x0)/n*w/2
        def f(d, c):
            d.polygon(P([(x0+ux, y0+uy), (x1+ux, y1+uy), (x1-ux, y1-uy), (x0-ux, y0-uy)]), fill=c)
            for x, y in (a, b): d.ellipse(((x-w/2)*S, (y-w/2)*S, (x+w/2)*S, (y+w/2)*S), fill=c)
        return f
    def tilt(x, y, w, h, deg):
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        return [(x + a*c - b*s, y + a*s + b*c) for a, b in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2))]
    add(SAND, rr(900, 690, 1700, 742, 14)); add("#D9D1BF", rr(940, 742, 1660, 764, 6), dark=40)       # bench
    # the arm, on the right
    add(NAVY, rr(1478, 612, 1632, 692, 16)); shoulder, elbow, wrist = (1555, 600), (1610, 360), (1420, 262)
    add(TEAL, link(shoulder, elbow, 58)); add(AMBER, link(elbow, wrist, 48))
    for x, y, r in ((*shoulder, 40), (*elbow, 34), (*wrist, 27)): add(NAVY, disc(x, y, r), blur=5, off=(4, 6)); add(PAPER, disc(x, y, r*.36), blur=2, off=(1, 2), dark=30)
    add(NAVY, poly([(1408, 280), (1386, 352), (1402, 358), (1424, 290)]), blur=4, off=(4, 6)); add(NAVY, poly([(1432, 284), (1444, 356), (1460, 352), (1446, 280)]), blur=4, off=(4, 6))
    # the gate, with its bar down
    add(INK, rr(1258, 398, 1296, 692, 10)); add(INK, rr(1238, 672, 1316, 694, 8))
    add(RED, rr(1034, 462, 1330, 506, 12))
    d = ImageDraw.Draw(im)
    for x in range(1056, 1240, 62): d.polygon(P([(x, 462), (x+26, 462), (x+4, 505), (x-22, 505)]), fill=PAPER)
    add(NAVY, disc(1277, 484, 30), blur=4, off=(3, 5))
    # a command slip stopped at the bar, and the receipt it gets
    add("#FFFFFF", poly(tilt(1000, 590, 176, 118, -7)))
    d = ImageDraw.Draw(im)
    for k, w in ((-26, 108), (0, 128), (26, 76)):
        pts = tilt(1000, 590 + k, w, 9, -7); d.polygon(P(pts), fill="#B9BECB")
    slip = [(1112, 545), (1216, 545), (1216, 676)] + [(1216 - 13*i, 676 + (10 if i % 2 else 0)) for i in range(1, 8)] + [(1112, 676)]
    add("#FFFFFF", poly(slip)); d = ImageDraw.Draw(im)
    for y, w in ((566, 72), (584, 56)): d.rounded_rectangle((1128*S, y*S, (1128+w)*S, (y+8)*S), 3*S, fill="#B9BECB")
    d.ellipse((1138*S, 604*S, 1190*S, 656*S), outline=RED, width=5*S)
    d.line(P([(1152, 618), (1176, 642)]), fill=RED, width=6*S); d.line(P([(1176, 618), (1152, 642)]), fill=RED, width=6*S)
    logo = Image.open(ROOT/"docs/research/2026-11-30-acuila-designer/collegica-cover-lockup.png").convert("RGBA"); logo = logo.resize((logo.width*S, logo.height*S), Image.Resampling.LANCZOS); im.paste(logo, (86*S, 80*S), logo)
    d = ImageDraw.Draw(im); x = 90*S
    for ch in "ROBOTICS": d.text((x, 292*S), ch, font=font("Inter-SemiBold", 24*S), fill=AMBER); x += d.textlength(ch, font=font("Inter-SemiBold", 24*S)) + 9*S
    d.text((86*S, 342*S), "Would the Robot", font=font("InterDisplay-SemiBold", 92*S), fill=NAVY); d.text((86*S, 446*S), "Say No?", font=font("InterDisplay-SemiBold", 92*S), fill=AMBER)
    d.text((90*S, 590*S), "We sent bad commands to pretend", font=font("Inter-Medium", 33*S), fill=INK); d.text((90*S, 634*S), "lab machines and checked the answers.", font=font("Inter-Medium", 33*S), fill=INK)
    out = ROOT/"website/static/img/robotics"
    for w, h, n in ((W, H, ""), (900, 450, "-900")): im.resize((w, h), Image.Resampling.LANCZOS).save(out/f"mhs-openmhs-hero{n}.jpg", quality=90, optimize=True)

if __name__ == "__main__":
    for n in sys.argv[1:] or ("reach", "cover"): globals()[n]()
