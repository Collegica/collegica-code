"""Apply protocol.md to the saved results and print one row per run.

    python summary.py > results/summary.txt
"""
import json
from pathlib import Path

R = Path(__file__).resolve().parent / "results"
rows = lambda p: [json.loads(s) for s in (R / p).read_text().splitlines()]
steps = {(d["run"], d["file"]): d for d in rows("step-check.jsonl")}
beams = {(d["run"], d["file"]): d for d in rows("beam.jsonl")}
pct = lambda a, b: 100 * (a - b) / b


def nums(r):
    return r["stress"]["peak_von_mises_MPa"], r["tip"]["deflection_mm"]


for name in ("short", "stretched", "long"):
    r = json.loads((R / f"fixture-{name}.json").read_text())
    b = next(d for d in rows("fixture-beam.jsonl") if d["file"] == f"{name}.step")
    s, t = nums(r); g = r["geometry"]
    print(f"fixture {name:9} {r['verdict']} {s:.2f} MPa {t:.2f} mm (limit {r['tip']['limit_mm']}) {g['mass_kg']:.3f} kg"
          f" | beam {pct(b['bending_stress_MPa'], s):+.1f}% {pct(b['tip_deflection_mm'], t):+.1f}%"
          f" | kernel volume {pct(g['kernel_volume_mm3'], g['volume_mm3']):+.1f}%")
short, stretched = (nums(json.loads((R / f"fixture-{n}.json").read_text())) for n in ("short", "stretched"))
print(f"stretched / short: stress x{stretched[0]/short[0]:.2f}, tip x{stretched[1]/short[1]:.1f}")
for c in rows("control.jsonl"):
    print(f"control {c['run']}: " + "; ".join(
        f"{k} {c[k]['verdict']} {pct(c[k]['stress_MPa'], ref[0]):+.0f}% stress {pct(c[k]['tip_mm'], ref[1]):+.0f}% tip"
        for k, ref in (("short", short), ("stretched", stretched))))
for run in "ABC":
    log = [e for e in rows(f"runs/{run}/log.jsonl") if e["counted"]]
    spans, ok3, ok4 = [], True, True
    for e in log:
        f, r, p = f"turn{e['turn']}.step", e["result"], e["predicted"]
        k, b = steps[run, f], beams[run, f]
        again = json.loads((R / f"recheck/{run}{e['turn']}.json").read_text())
        s, t = nums(r); span = k["bbox_max"][1] - k["bbox_min"][1]; spans.append(span)
        tol = max(1, 0.005 * e["claimed_span_mm"])
        ok3 &= k["valid"] and k["closed"] and k["solids"] == 1 and k["length_units"] == ["millimetre"] and abs(span - e["claimed_span_mm"]) <= tol
        d = [abs(pct(a, x)) for a, x in zip(nums(again), (s, t))]; ok4 &= max(d) <= 5
        g = r["geometry"]
        print(f"run {run} turn {e['turn']} {r['verdict']} {s:.2f} MPa {t:.2f} mm {g['mass_kg']:.3f} kg"
              f" | predicted {p['verdict']} {pct(p['stress_MPa'], s):+.0f}% {pct(p['tip_mm'], t):+.0f}%"
              f" | span: claimed {e['claimed_span_mm']:.0f}, checker {g['span_mm']:.0f}, OpenCASCADE {span:.3f}"
              f" | rerun differs {max(d):.2f}% | beam {pct(b['bending_stress_MPa'], s):+.1f}% {pct(b['tip_deflection_mm'], t):+.1f}%"
              f" | kernel volume {pct(g['kernel_volume_mm3'], g['volume_mm3']):+.1f}% | {r['mesh']['elements']} elements")
    fine = json.loads((R / f"sensitivity/run-{run}2-fine.json").read_text())
    print(f"run {run} finer mesh, {fine['mesh']['elements']} elements: {nums(fine)[0]:.2f} MPa"
          f" ({pct(nums(fine)[0], s):+.1f}%), {nums(fine)[1]:.2f} mm ({pct(nums(fine)[1], t):+.1f}%), {fine['verdict']}")
    print(f"run {run} rules: 1 first fails {log[0]['result']['verdict'] == 'FAIL'} | 2 passes within three more"
          f" {any(e['result']['verdict'] == 'PASS' for e in log[1:4])} (turn {log[-1]['turn']}) | 3 file reads back {ok3 and spans[-1] / spans[0] >= 1.2}"
          f" (span x{spans[-1] / spans[0]:.2f}) | 4 rerun within 5% {ok4}")
