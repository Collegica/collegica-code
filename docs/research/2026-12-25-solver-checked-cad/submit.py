"""The one tool the language model gets. One accepted call is one turn.

    python submit.py RUN_DIR wing.py --stress MPA --tip MM --verdict PASS|FAIL

Runs a build123d script that leaves the finished solid in a variable called
`wing` and its span in `SPAN`, exports STEP and STL, writes down the caller's
prediction, runs the frozen check and logs everything to RUN_DIR/log.jsonl.
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAX_TURNS = 4                                      # the first design and three revisions
BUILD = """
import runpy, sys
from build123d import Compound, export_step, export_stl
g = runpy.run_path(sys.argv[1])
w = g["wing"]
if not hasattr(w, "wrapped") or w.wrapped is None:
    w = Compound(list(w))
export_step(w, sys.argv[2] + "/wing.step"); export_stl(w, sys.argv[2] + "/wing.stl")
print("SPAN", float(g["SPAN"]))
"""

a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
a.add_argument("run"); a.add_argument("script")
a.add_argument("--stress", type=float, required=True, help="predicted peak von Mises stress, MPa")
a.add_argument("--tip", type=float, required=True, help="predicted tip deflection, mm")
a.add_argument("--verdict", choices=["PASS", "FAIL"], required=True)
a.add_argument("--note", default="", help="one line on why this design")
v = a.parse_args()
run = Path(v.run); run.mkdir(parents=True, exist_ok=True)
log = run / "log.jsonl"
past = [json.loads(s) for s in log.read_text().splitlines()] if log.exists() else []
done = [p for p in past if p["counted"]]
if len(done) >= MAX_TURNS or any(p["result"]["verdict"] == "PASS" and p["turn"] > 1 for p in done):
    sys.exit("No turns left: this run is over.")
turn, n = len(done) + 1, len(past) + 1
out = run / f"submission-{n}"; out.mkdir()
text = Path(v.script).read_text(); (out / "wing.py").write_text(text)
entry = {"submission": n, "turn": turn, "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "note": v.note, "predicted": {"stress_MPa": v.stress, "tip_mm": v.tip, "verdict": v.verdict}}


def finish(counted, message, **extra):
    entry.update(counted=counted, **extra)
    with open(log, "a") as f:
        f.write(json.dumps(entry) + "\n")
    print(message)
    sys.exit(0 if counted else 1)


b = subprocess.run([sys.executable, "-c", BUILD, str(out / "wing.py"), str(out)], capture_output=True, text=True, timeout=300)
if b.returncode:
    finish(False, "The script did not build a wing. No turn used.\n" + b.stderr[-1500:], error="build: " + b.stderr.strip().splitlines()[-1])
claimed = float(b.stdout.split("SPAN")[1])
c = subprocess.run([sys.executable, str(HERE / "wingcheck.py"), str(out / "wing.step"), "--out", str(out / "check")], capture_output=True, text=True, timeout=1500)
if c.returncode:
    finish(False, "The check could not run on this file. No turn used.\n" + c.stderr[-1500:], claimed_span_mm=claimed, error="check: " + c.stderr.strip().splitlines()[-1])
r = json.loads(c.stdout)
g = r["geometry"]
brief = {"span_mm": abs(g["span_mm"] - 1420) <= 7.1, "chord_box_mm": g["chord_box_mm"] <= 180.5,
         "height_box_mm": g["height_box_mm"] <= 27.2, "mass_kg": g["mass_kg"] <= 1.5} if turn > 1 else None
finish(True, json.dumps({"turn": turn, "turns_left": 0 if turn > 1 and r["verdict"] == "PASS" else MAX_TURNS - turn,
                         "result": r, "design_brief_met": brief}, indent=1),
       claimed_span_mm=claimed, result=r, design_brief_met=brief)
