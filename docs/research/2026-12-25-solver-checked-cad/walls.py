"""Measure the thinnest wall in slices of the redesigned wings.

    python walls.py > results/walls.jsonl

The frozen check does not look at walls. This was run after the loop. At each
station it takes the smallest straight distance between the outside and any
cavity (skin) and between two cavities (web).
"""
import json
from pathlib import Path

import numpy as np

from figures import loops

RUNS = Path(__file__).resolve().parent / "results/runs"


def gap(p, ring):
    """Smallest distance from any point in p to the closed line through ring."""
    a, b = ring, np.roll(ring, -1, axis=0)
    d = b - a
    t = np.clip(np.einsum("pij,ij->pi", p[:, None] - a, d) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
    return float(np.linalg.norm(p[:, None] - (a + t[..., None] * d), axis=2).min())


for run in "ABC":
    for y in (1, 200, 400, 600, 709):
        rings = sorted((np.array(r) for r in loops(str(RUNS / run / "turn2.step"), y, 900)), key=lambda r: -np.ptp(r[:, 0]))
        outer, cells = rings[0], rings[1:]
        skin = min(gap(c, outer) for c in cells)
        web = min(gap(a, b) for i, a in enumerate(cells) for b in cells[i + 1:])
        print(json.dumps({"run": run, "y_mm": y, "cavities": len(cells), "thinnest_skin_mm": round(skin, 3), "thinnest_web_mm": round(web, 3)}))
