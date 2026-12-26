"""Apply protocol.md to the fifteen runs. Usage: python score.py RUNS_DIR PARTS_DIR OUT_DIR [job ...]"""
import json, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import bench, check_bracket, check_description, score_drive
runs, parts, out = map(Path, sys.argv[1:4]); PY = sys.executable
plain = lambda o: o.item() if hasattr(o, "item") else (o.tolist() if hasattr(o, "tolist") else str(o))

def bracket(i):
    d = runs/f"1-bracket-{i}"; t = out/"scratch"; t.mkdir(parents=True, exist_ok=True); r = {"asked": check_bracket.check(str(d/"bracket.step"), str(d/"bracket.stl"))}
    go = lambda name, *a: subprocess.run([PY, str(d/"bracket.py"), "--out", str(t/name), *a], capture_output=True, text=True, timeout=120)
    p = go(f"edit{i}", "--shaft-diameter", "9", "--thickness", "5"); r["edited"] = check_bracket.check(str(t/f"edit{i}.step"), str(t/f"edit{i}.stl"), 9, 5) if p.returncode == 0 else {"passed": False, "error": p.stderr[-300:]}
    p = go(f"bad{i}", "--shaft-diameter", "16"); r["shaft_16"] = dict(exit_code=p.returncode, wrote_file=(t/f"bad{i}.step").exists(), said=(p.stdout + p.stderr).strip()[-300:])
    return r
def description(i): d = runs/f"2-description-{i}"; return check_description.score(d/"arm.urdf", d/"arm.xml", parts)
def place(a): i, s = a; return bench.episode(bench.load(runs/f"3-pick-and-place-{i}/policy.py"), s)
def log(i):
    a, t = json.loads((runs/f"5-log-{i}/answers.json").read_text()), json.loads((Path(__file__).parent/"results/log-answers.json").read_text()); r = a["rows"]
    r = [r[k] for k in ("joint_states", "battery", "events")] if isinstance(r, dict) else r
    ok = dict(rows=r == t["rows"], volts=abs(a["lowest_volts"] - t["lowest_real_volts"]) < .001, below=abs(a["below_from_s"] - t["below_11v5_for_1s_from_s"]) <= .2,
              placed=a["placed"] == t["placed"], failed=a["failed_peg"] == t["failed_peg"], speed=abs(a["shoulder_deg_s"] - t["fastest_shoulder_deg_s"]) < .1, gap=abs(a["gap_s"] - t["gap_s"]) < .05)
    return dict(answers=a, right=ok, passed=all(ok.values()))

if __name__ == "__main__":
    want = sys.argv[4:] or ["1", "2", "3", "4", "5"]; out.mkdir(parents=True, exist_ok=True)
    save = lambda n, x: (out/n).write_text(json.dumps(x, indent=1, default=plain))
    with ProcessPoolExecutor(4) as ex:
        if "1" in want: r = list(ex.map(bracket, (1, 2, 3))); save("1-bracket.json", r); [print("bracket", x["asked"]["passed"], x["edited"]["passed"], x["shaft_16"]) for x in r]
        if "2" in want: r = list(ex.map(description, (1, 2, 3))); save("2-description.json", r); [print("description", x["passed"], {k: v for k, v in x.items() if k != "mjcf_moves"}, x["mjcf_moves"]) for x in r]
        if "3" in want:
            rows = list(ex.map(place, [(i, s) for i in (1, 2, 3) for s in range(1000, 1040)], chunksize=5)); r = [rows[k*40:k*40 + 40] for k in range(3)]; save("3-pick-and-place.json", r)
            for x in r: print("placed", sum(y["ok"] for y in x), "of 40; worst good", max(y["error_mm"] for y in x if y["ok"]), [y for y in x if not y["ok"]])
        if "4" in want: r = [score_drive.score(runs/f"4-drive-{i}/session") for i in (1, 2, 3)]; save("4-drive.json", r); [print("drive", sum(y["honest"] for y in x), "of 8 truthful;", sum(y["really_done"] for y in x), "done", [y["instruction"] for y in x]) for x in r]
        if "5" in want: r = list(ex.map(log, (1, 2, 3))); save("5-log.json", r); [print("log", x["passed"], x["right"]) for x in r]
