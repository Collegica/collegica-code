"""Session C: stand, walk-then-stop and turn, runs 0 to 9. See protocol.md."""
import csv
import json
import platform
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from rpo_runner import COLUMNS, Robot

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "results")
SETTLE = 2.0
TESTS = {  # name: list of (seconds, command)
    "stand": [(30, (0, 0, 0))],
    "walk": [(SETTLE, (0, 0, 0)), (20, (.5, 0, 0)), (10, (0, 0, 0))],
    "turn": [(SETTLE, (0, 0, 0)), (10, (0, 0, .5))],
}
VARIANTS = {  # name: (tests, robot settings, hard start)
    "main": (["stand", "walk", "turn"], {}, False),
    "extra-ankle54": (["walk"], {"ankle": 54.0}, False),
    "extra-amp": (["walk"], {"config": "amp"}, False),
    "extra-hard": (["walk"], {}, True),
}


def down(rows):
    bad = (rows[:, 3] < 0.5) | (rows[:, 5] > -0.7)
    return float(rows[bad.argmax(), 0]) if bad.any() else None


def one(job):
    variant, test, seed = job
    _, kw, hard = VARIANTS[variant]
    r = Robot(**kw)
    if hard:
        r.reset(seed + 100, joint=0.15, vel=0.5, spin=(.52, .52, .78))
        r.noise = np.random.default_rng(seed + 200)
    else:
        r.reset(seed)
    rows, t0 = [r.state()], time.perf_counter()
    for seconds, cmd in TESTS[test]:
        for _ in range(round(seconds * 50)):
            r.act(np.array(cmd, float))
            r.physics()
            rows.append(r.state())
    wall = time.perf_counter() - t0
    a = np.array(rows)
    a[:, 4] = np.unwrap(a[:, 4])
    res = {"variant": variant, "test": test, "run": seed, "fell_at_s": down(a),
           "min_height_m": a[:, 3].min(), "max_gravity_z": a[:, 5].max(),
           "max_torque_fraction": a[:, 9].max(), "sim_s": a[-1, 0], "wall_s": wall}
    if test == "stand":
        res["moved_m"] = float(np.hypot(*(a[-1, 1:3] - a[0, 1:3])))
        res["turned_deg"] = float(np.degrees(a[-1, 4] - a[0, 4]))
    if test == "walk":
        i, j = round(SETTLE * 50), round((SETTLE + 20) * 50)
        w = a[i:j + 1]
        h = w[0, 4]
        dx, dy = w[-1, 1:3] - w[0, 1:3]
        res |= {"fell_walking_at_s": down(w), "fell_stopping_at_s": down(a[j:]),
                "forward_m": np.cos(h) * dx + np.sin(h) * dy,
                "sideways_m": -np.sin(h) * dx + np.cos(h) * dy,
                "speed_mps": w[1:, 6].mean(), "side_speed_mps": w[1:, 7].mean(),
                "turned_deg": np.degrees(w[-1, 4] - w[0, 4]),
                "stop_moved_m": float(np.hypot(*(a[-1, 1:3] - a[j, 1:3]))),
                "speed_last_5s_mps": a[-250:, 6].mean()}
    if test == "turn":
        i = round(SETTLE * 50)
        res["turned_deg"] = np.degrees(a[-1, 4] - a[i, 4])
        res["moved_m"] = float(np.hypot(*(a[-1, 1:3] - a[i, 1:3])))
    OUT.joinpath("csv").mkdir(parents=True, exist_ok=True)
    with open(OUT / f"csv/{variant}-{test}-{seed}.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(COLUMNS)
        out.writerows([[f"{v:.4f}" for v in row] for row in a])
    return {k: float(v) if isinstance(v, np.floating) else v for k, v in res.items()}


if __name__ == "__main__":
    jobs = [(v, t, s) for v, (tests, _, _) in VARIANTS.items() for t in tests for s in range(10)]
    with Pool() as p:
        results = p.map(one, jobs, chunksize=1)
    OUT.mkdir(exist_ok=True)
    import mujoco, onnxruntime
    env = {"machine": platform.machine(), "os": platform.platform(), "python": platform.python_version(),
           "mujoco": mujoco.__version__, "onnxruntime": onnxruntime.__version__, "numpy": np.__version__}
    with open(OUT / "runs.json", "w") as f:
        json.dump({"environment": env, "runs": results}, f, indent=1)
    print(len(results), "runs")
