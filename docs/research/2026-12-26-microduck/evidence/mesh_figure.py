"""A made-up bracket, drawn as a design and as a mesh. Usage: mesh_figure.py FONT_DIR OUT.svg"""
import sys
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, Circle
from matplotlib.tri import Triangulation
fonts, out = sys.argv[1:]
for f in Path(fonts).glob("IBMPlexSans-*.ttf"): fm.fontManager.addfont(str(f))
plt.rcParams.update({"font.family": "IBM Plex Sans", "font.size": 15, "svg.fonttype": "path", "svg.hashsalt": "microduck"})
INK, MUTE, PART, LINE, BG = "#26304F", "#5E6472", "#F3D9A8", "#B4521C", "#FFFDF8"
W, H, R = 40, 24, 5
fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4.6)); fig.patch.set_facecolor(BG)
for ax, t in ((a, "The design knows"), (b, "The mesh only shows")):
    ax.set(xlim=(-3, 43), ylim=(-9, 31)); ax.set_aspect("equal"); ax.axis("off"); ax.text(0, 27.5, t, color=INK, fontsize=18)
a.add_patch(FancyBboxPatch((R, R), W - 2 * R, H - 2 * R, boxstyle=f"round,pad={R}", fc=PART, ec=INK, lw=1.8))
for x in (10, 30): a.add_patch(Circle((x, 12), 3.4, fc=BG, ec=INK, lw=1.8))
a.annotate("", (0, -3), (W, -3), arrowprops=dict(arrowstyle="<->", color=LINE, lw=1.4)); a.text(20, -7.2, "40 mm, set by one number", ha="center", color=INK)
a.annotate("two holes, 6.8 mm,\nfor a bearing", (27.6, 13.9), (20, 18.1), ha="center", va="center", color=INK, fontsize=13, arrowprops=dict(arrowstyle="-", color=LINE, lw=1.2))
def ring(cx, cy, r, n, p=0): t = np.linspace(0, 2 * np.pi, n, endpoint=False) + p; return np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]
edge = np.vstack([np.c_[cx + R * np.cos(t), cy + R * np.sin(t)] for cx, cy, t0 in ((W - R, H - R, 0), (R, H - R, 90), (R, R, 180), (W - R, R, 270)) for t in [np.radians(np.linspace(t0, t0 + 90, 4))]])
holes = [ring(x, 12, 3.4, 8, .39) for x in (10, 30)]
pts = np.vstack([edge, *holes, [[20, 24], [20, 0], [20, 12], [0, 12], [40, 12], [10, 24], [30, 24], [10, 0], [30, 0]]])
tri = Triangulation(*pts.T); c = pts[tri.triangles].mean(1)
tri.set_mask(np.any([np.hypot(c[:, 0] - x, c[:, 1] - 12) < 3.0 for x in (10, 30)], axis=0))
b.tripcolor(tri, np.zeros(len(pts)), cmap=matplotlib.colors.ListedColormap([PART])); b.triplot(tri, color=INK, lw=1.2)
b.text(20, -7.2, f"{int((~tri.mask).sum())} triangles, and no reasons", ha="center", color=INK)
fig.tight_layout(); fig.savefig(out, metadata={"Date": None}); fig.savefig(out.replace(".svg", ".png"), dpi=90)
