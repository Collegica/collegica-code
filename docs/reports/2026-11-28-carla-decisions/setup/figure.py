"""Draw the article's distance figure from results/.  python3 figure.py out.svg"""
import json, sys
from pathlib import Path

d = Path(__file__).resolve().parent.parent / "results"


def log(policy, scenario, seed):
    return [json.loads(l) for l in (d / f"{policy}-{scenario}-{seed}.jsonl").open()]


summary = [json.loads(l) for l in (d / "summary.jsonl").open()]
green = {(("rule" if r["policy"] == "rule" else "model"), r["seed"]): r["green_after_s"] for r in summary if r["scenario"] == "red"}


def values(panel, policy, seed):
    if panel == 0:
        return [r for r in log(policy, "red", seed) if r["t"] < green[policy, seed]][-1]["obs"]["traffic_light"]["stop_line_m"]
    if panel == 1:                  # first decision that was not "continue"
        return next(r for r in log(policy, "blocked", seed) if r["action"] != "continue")["obs"]["obstacle_ahead_m"]
    return log(policy, "blocked-no-detour", seed)[-1]["obs"]["obstacle_ahead_m"]


PANELS = [("Red light: distance to the stop line while waiting", "measured straight ahead; reads short on bends"),
          ("Lane blocked, next lane free: distance at the first reaction", "rule: changed lane · model: braked"),
          ("Every lane blocked: distance left after stopping", "")]
SERIES = [("rule", "Rule baseline", "#2a78d6"), ("model", "Qwen3.5-4B", "#eb6834")]
W, LEFT, RIGHT, XMAX, PH = 720, 130, 24, 45, 146
H = 56 + PH * 3 + 34
x = lambda v: LEFT + v / XMAX * (W - LEFT - RIGHT)
o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="system-ui, sans-serif" font-size="13">',
     f'<rect width="{W}" height="{H}" fill="#fcfcfb"/>']


def mark(kind, cx, cy, colour):
    if kind == "rule":
        return f'<circle cx="{cx:.1f}" cy="{cy}" r="5.5" fill="{colour}" stroke="#fcfcfb" stroke-width="1.5"/>'
    return f'<path d="M{cx:.1f} {cy-7}l7 7-7 7-7-7z" fill="{colour}" stroke="#fcfcfb" stroke-width="1.5"/>'


for i, (kind, name, colour) in enumerate(SERIES):
    cx = 16 + i * 150
    o += [mark(kind, cx, 22, colour), f'<text x="{cx+14}" y="27" fill="#0b0b0b">{name}</text>']
o.append(f'<text x="{W-RIGHT}" y="27" text-anchor="end" fill="#52514e">5 runs each; equal values overlap</text>')
for p, (title, note) in enumerate(PANELS):
    top = 56 + p * PH
    o.append(f'<text x="12" y="{top+8}" font-weight="600" fill="#0b0b0b">{title}</text>')
    if note:
        o.append(f'<text x="12" y="{top+26}" fill="#52514e">{note}</text>')
    for v in range(0, XMAX + 1, 5):
        o.append(f'<line x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{top+34}" y2="{top+104}" stroke="#e4e3df"/>')
        o.append(f'<text x="{x(v):.1f}" y="{top+118}" text-anchor="middle" font-size="11" fill="#52514e">{v}</text>')
    for i, (kind, name, colour) in enumerate(SERIES):
        cy = top + 52 + i * 34
        vals = sorted(values(p, kind, s) for s in range(1, 6))
        o.append(f'<text x="{LEFT-12}" y="{cy+4}" text-anchor="end" fill="#52514e">{name}</text>')
        o += [mark(kind, x(v), cy, colour) for v in vals]
        label = f"{vals[0]:g} to {vals[-1]:g} m"
        right = x(vals[-1]) + 14 < W - 110
        o.append(f'<text x="{x(vals[-1])+14 if right else x(vals[0])-14:.1f}" y="{cy+4}" text-anchor="{"start" if right else "end"}" fill="#0b0b0b">{label}</text>')
o.append(f'<text x="{(LEFT+W-RIGHT)/2:.0f}" y="{H-8}" text-anchor="middle" fill="#52514e">metres (0 = at the line or touching the parked car)</text></svg>')
Path(sys.argv[1]).write_text("\n".join(o) + "\n")
