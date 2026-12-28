"""Figures and summary from results/. Usage: plots.py RESULTS OUT_DIR"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("svg")
import matplotlib.pyplot as plt
import numpy as np

res, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
INK, MUTED, GRID, BLUE, AMBER, PAPER = "#26304f", "#5d6377", "#dcd8cd", "#2f5fa8", "#b8650b", "#fbfaf7"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Inter", "DejaVu Sans"], "font.size": 13,
                     "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.edgecolor": GRID, "figure.facecolor": PAPER, "axes.facecolor": PAPER,
                     "svg.hashsalt": "roboto", "axes.spines.top": False, "axes.spines.right": False})
walks = [np.loadtxt(res / f"csv/main-walk-{i}.csv", delimiter=",", skiprows=1) for i in range(10)]

fig, ax = plt.subplots(figsize=(9, 4.4))
ax.axhspan(-1, 1, color="#e9e4d6", lw=0)
for i, a in enumerate(walks):
    w = a[100:1101]
    h, d = w[0, 4], w[:, 1:3] - w[0, 1:3]
    f, s = np.cos(h) * d[:, 0] + np.sin(h) * d[:, 1], -np.sin(h) * d[:, 0] + np.cos(h) * d[:, 1]
    wide = abs(s[-1]) >= 1
    ax.plot(f, s, color=AMBER if wide else BLUE, lw=2, solid_capstyle="round")
    if wide:
        ax.annotate(f"run {i}: {s[-1]:.2f} m", (f[-1], s[-1]), (6, 0), textcoords="offset points", va="center",
                    color=AMBER, fontsize=12)
ax.text(0.1, 0.86, "within 1 m of straight", color=MUTED, fontsize=12, va="top")
ax.set(xlim=(0, 11.9), ylim=(-1.5, 2.7), xlabel="metres forward", ylabel="metres sideways")
ax.set_aspect("equal")
fig.tight_layout()
fig.savefig(out / "walk-paths.svg", metadata={"Date": None})

fig, ax = plt.subplots(figsize=(9, 3.6))
t = walks[0][:, 0]
v = np.array([a[:, 6] for a in walks])
cmd = np.where((t >= 2) & (t < 22), 0.5, 0)
ax.fill_between(t, v.min(0), v.max(0), color=BLUE, alpha=.25, lw=0)
ax.plot(t, v.mean(0), color=BLUE, lw=2)
ax.step(t, cmd, where="post", color=AMBER, lw=2, ls=(0, (5, 3)))
ax.text(12, .27, "robot: average of ten runs, with the spread", color=BLUE, ha="center")
ax.text(12, .73, "command: 0.5 m/s", color=AMBER, ha="center")
ax.grid(axis="y", color=GRID, lw=.8)
ax.set(xlim=(0, 32), ylim=(-.15, .82), xlabel="seconds", ylabel="forward speed, m/s")
fig.tight_layout()
fig.savefig(out / "walk-speed.svg", metadata={"Date": None})

runs = json.loads((res / "runs.json").read_text())["runs"]
pick = lambda v, t: [r for r in runs if r["variant"] == v and r["test"] == t]
stand, turn = pick("main", "stand"), pick("main", "turn")
lines = [f"Stand: run 0 {'fell' if stand[0]['fell_at_s'] else 'upright'}; fallen {sum(r['fell_at_s'] is not None for r in stand)}/10; "
         f"lowest base {min(r['min_height_m'] for r in stand):.3f} m",
         f"Turn: run 0 {turn[0]['turned_deg']:.0f} deg of 286 commanded; all runs {min(r['turned_deg'] for r in turn):.0f} to "
         f"{max(r['turned_deg'] for r in turn):.0f}; fallen {sum(r['fell_at_s'] is not None for r in turn)}/10", "",
         "variant | fallen | forward m | speed m/s | runs with drift < 1 m | largest drift m | fell while stopping"]
for v in ("main", "extra-ankle54", "extra-amp", "extra-hard"):
    w = pick(v, "walk")
    f = [r["forward_m"] for r in w]; s = [r["speed_mps"] for r in w]; y = [abs(r["sideways_m"]) for r in w]
    lines.append(f"{v} | {sum(r['fell_at_s'] is not None for r in w)}/10 | {min(f):.2f} to {max(f):.2f} | {min(s):.3f} to {max(s):.3f} | "
                 f"{sum(q < 1 for q in y)}/10 | {max(y):.2f} | {sum(r['fell_stopping_at_s'] is not None for r in w)}/10")
rt = [r["sim_s"] / r["wall_s"] for r in runs if r["variant"] == "main"]
lines += ["", f"Speed against real time, one CPU core per run, four runs at once: {min(rt):.0f}x to {max(rt):.0f}x"]
(res / "summary.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
