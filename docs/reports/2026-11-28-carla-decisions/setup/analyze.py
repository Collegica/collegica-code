"""Tables for the COL-9 article, computed from results/*.jsonl and summary.jsonl.  python3 analyze.py [results-dir]"""
import collections, json, math, statistics, sys
from pathlib import Path

d = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "results")
rows = [json.loads(l) for l in (d / "summary.jsonl").open()]
SC = ("open", "red", "blocked", "blocked-no-detour")
lat = collections.defaultdict(list); rejected = collections.Counter()
runs = {}
for r in rows:
    p = "rule" if r["policy"] == "rule" else "model"
    log = [json.loads(l) for l in (d / f"{p}-{r['scenario']}-{r['seed']}.jsonl").open()]
    runs[p, r["scenario"], r["seed"]] = (r, log)
    for x in log:
        lat[p].append(x["latency_s"])
        if x["rejected"]: rejected[p, x["rejected"]] += 1
print("runs", len(rows))
for sc in SC:
    for p in ("rule", "model"):
        rs = [runs[p, sc, s][0] for s in range(1, 6)]
        t = [r["sim_s"] for r in rs if r["completed"]]
        print(f"{sc:18} {p:5} completed {sum(r['completed'] for r in rs)}/5 collisions {sum(r['collisions'] for r in rs)} "
              f"redviol {sum(r['red_light_violation'] for r in rs)} detoured {sum(r['detoured'] for r in rs)} "
              f"time {f'{min(t)}-{max(t)}' if t else '-'} median {statistics.median(t) if t else '-'} starts {len({tuple(r['start_xy']) for r in rs})}")
for p, v in lat.items():
    v = sorted(v)
    print(p, "decisions", len(v), "median", round(statistics.median(v), 3), "p95", round(v[math.ceil(.95*len(v))-1], 3), "max", round(v[-1], 3))
print("rejected", dict(rejected))
for sc in SC[1:]:
    print("--", sc)
    for p in ("rule", "model"):
        for s in range(1, 6):
            r, log = runs[p, sc, s]
            first = next((x for x in log if x["action"] != "continue"), None)
            o = first and first["obs"]
            act = collections.Counter(x["action"] for x in log)
            if sc == "red":
                green = [x for x in log if x["t"] < r["green_after_s"]]
                last = green[-1]["obs"]
                print(p, s, "first", first and (first["t"], first["action"], o["traffic_light"]["stop_line_m"], o["speed_kmh"]),
                      "| last-before-green line", last["traffic_light"]["stop_line_m"], "speed", last["speed_kmh"],
                      "| stops before green", sum(x["action"] == "stop" for x in green), "/", len(green),
                      "| stops after green", sum(x["action"] == "stop" for x in log) - sum(x["action"] == "stop" for x in green), "green", r["green_after_s"])
            else:
                gaps = [x["obs"]["obstacle_ahead_m"] for x in log if x["obs"]["obstacle_ahead_m"] is not None]
                avail = sum(x["obs"]["detour_available"] for x in log)
                print(p, s, "first", first and (first["t"], first["action"], o["obstacle_ahead_m"], o["speed_kmh"]),
                      "| min", min(gaps), "last", log[-1]["obs"]["obstacle_ahead_m"], "speed", log[-1]["obs"]["speed_kmh"],
                      "|", dict(act), "avail", avail, "/", len(log))
