"""The speed chart. Usage: plots.py results/extras.json FONT_DIR OUT.svg"""
import json, sys
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np
from matplotlib import font_manager as fm
src, fonts, out = sys.argv[1:]
for f in Path(fonts).glob("IBMPlexSans-*.ttf"): fm.fontManager.addfont(str(f))
plt.rcParams.update({"font.family": "IBM Plex Sans", "font.size": 14, "svg.fonttype": "path", "svg.hashsalt": "microduck"})
INK, MUTE, STILL, MOVING = "#26304F", "#5E6472", "#B4521C", "#1779A8"
rows = [r for r in json.load(open(src)) if r["servos"] == "bam"]
fig, ax = plt.subplots(figsize=(7.4, 5.4)); fig.patch.set_facecolor("#FFFDF8"); ax.set_facecolor("#FFFDF8")
ax.plot([0, .4], [0, .4], color="#A9ADB8", lw=1.5, ls=(0, (4, 4))); ax.text(.262, .292, "if it did exactly\nas asked", color=MUTE, ha="right", va="bottom", fontsize=13)
for kind, c, z, m, dx in (("still-start", STILL, 3, "o", 0), ("kick-start", MOVING, 4, "s", 0)):
    xs = sorted({r["asked"] for r in rows if r["kind"] == kind and (kind == "still-start" or r["asked"] <= .20)})
    ys = [np.median([r["speed"] for r in rows if r["kind"] == kind and r["asked"] == x]) for x in xs]
    ax.plot(xs, ys, color=c, lw=2, zorder=z); ax.scatter(xs, ys, s=70, marker=m, color=c, edgecolor="#FFFDF8", linewidth=2, zorder=z + 1)
ax.annotate("already walking", (.10, .066), (.02, .125), color=INK, fontsize=14, arrowprops=dict(arrowstyle="-", color=MOVING, lw=1.2))
ax.annotate("from a standstill", (.15, 0), (.19, .035), color=INK, fontsize=14, arrowprops=dict(arrowstyle="-", color=STILL, lw=1.2))
ax.set(xlim=(0, .42), ylim=(-.012, .41)); ax.set_xticks(np.arange(0, .41, .1)); ax.set_yticks(np.arange(0, .41, .1))
ax.set_xlabel("Speed we asked for (metres per second)", color=INK); ax.set_ylabel("Speed it walked", color=INK)
ax.grid(color="#E9E4D8", lw=1); ax.set_axisbelow(True); ax.tick_params(colors=MUTE, length=0)
for s in ax.spines.values(): s.set_visible(False)
fig.tight_layout(); fig.savefig(out, metadata={"Date": None}); fig.savefig(out.replace(".svg", ".png"), dpi=110)
