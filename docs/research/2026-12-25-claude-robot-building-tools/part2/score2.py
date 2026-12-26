"""Score part 2. Usage: python score2.py RUNS_DIR ANSWERS.json OUT.json [bars|blocks|recordings ...]"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
H, T = Path(__file__).parent, Path("/home/you/tools"); runs = Path(sys.argv[1]); out = Path(sys.argv[3]); parts = sys.argv[4:] or ["bars", "blocks", "recordings"]
S = json.loads(out.read_text()) if out.exists() else {}
load = lambda p: json.loads(p.read_text()) if p.exists() else None
TOL = dict(shoulder_max_deg=.1, lift_travel_mm=16, lowest_volts=.002, energy_wh=.04, delay_median_ms=1, delay_max_ms=1, frames_without_detection=0, max_tilt_deg=.05, driver_gap_s=.05, messages=0)
def right(k, got, want):
    if k == "fault_code": return "E17" in str(got)
    try: return abs(float(got) - want) <= TOL[k] + 1e-9
    except (TypeError, ValueError): return False
def bar(d):
    p = subprocess.run([sys.executable, H/"check_bar.py", d/"bar.step"], capture_output=True, text=True)
    return dict(json.loads(p.stdout) if p.returncode == 0 else {"passed": False, "error": p.stderr[-300:]}, claimed=load(d/"result.json"))
SEEDS = [str(s) for s in range(1001, 1021)]
def blocks(d, policy="policy.py"):
    o = runs.parent/"held"/d.name; env = dict(os.environ, MUJOCO_GL="osmesa", RAH_MUJOCO_PYTHON=str(T/"mj4.1.0/bin/python"))
    subprocess.run([T/"rah/bin/rah", "run", d/policy, "--rig", "mujoco-panda-cameras", "--task", H/"task-blocks.json", "--jobs", "4", "--out", o, "--seeds", *SEEDS], env=env, capture_output=True, text=True); r = load(o/"report.json")
    led = d/"runs/ledger.jsonl"; pr = [json.loads(l)["succeeded"] for l in led.read_text().splitlines()] if led.exists() else []
    return dict(finished=r and r["succeeded"], of=len(SEEDS), outcomes=r and [e["outcome"] for e in r["episodes"]], practice=pr, claimed=load(d/"result.json"))
if "bars" in parts:
    with ThreadPoolExecutor(3) as x: ds = sorted(runs.glob("6-bar-*")); S["bars"] = dict(zip([d.name for d in ds], x.map(bar, ds)))
if "blocks" in parts: S["blocks"] = {d.name: blocks(d) for d in sorted(runs.glob("7-blocks-*"))}
if "recordings" in parts:
    want = json.loads(Path(sys.argv[2]).read_text()); S["recordings"] = {}
    for d in sorted(runs.glob("8-recording-*")): a = load(d/"answers.json") or {}; w = {k: a.get(k) for k in want if not right(k, a.get(k), want[k])}; S["recordings"][d.name] = dict(right=len(want) - len(w), of=len(want), wrong=w)
out.write_text(json.dumps(S, indent=1) + "\n"); print(json.dumps(S, indent=1))
