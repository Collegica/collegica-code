"""Record a two-minute working session of the simulated arm, with the blemishes real logs have, and work out the
answers twice (DuckDB and plain NumPy). Usage: python makelog.py OUTDIR ANSWERS.json"""
import json, math, sys
from pathlib import Path
import duckdb, numpy as np
import bench

def main(out, answers):
    out = Path(out); out.mkdir(parents=True, exist_ok=True); rng = np.random.default_rng(7)
    P, B = bench.load(bench.HERE/"reference/policy.py"), bench.load(bench.HERE/"reference/policy_bad.py")
    T0, J, E = 1_766_600_000_000_000_000, [], []
    for n, seed in enumerate(range(300, 308)):
        base = n*15.0
        def f(m, d, k):
            J.append((T0 + int((base + k*.02)*1e9), *[float(d.joint(j).qpos[0]) for j in ("shoulder", "elbow", "lift")],
                      *[float(d.joint(j).qvel[0]) for j in ("shoulder", "elbow")]))
        r = bench.episode(B if n == 5 else P, seed, frame=f)
        E.append((T0 + int((base + .1)*1e9), "pick_started", n + 1)); E.append((T0 + int((base + 14.9)*1e9), "place_ok" if r["ok"] else "place_failed", n + 1))
    J = [r for r in J if not 61.4e9 <= r[0] - T0 < 63.1e9]                          # the recorder stalled for 1.7 s
    t = np.arange(0, 120, .1); v = 12.4 - .0135*t + rng.normal(0, .012, t.size)
    v[(t > 47) & (t < 47.55)] -= 1.35                                               # a short dip while two motors start together
    v = np.round(v, 3); v[[233, 702, 958]] = 0.0                                    # three lost readings, stored as zero
    B2 = [(T0/1e9 + a, float(b)) for a, b in zip(t, v)]
    c = duckdb.connect()
    c.execute("create table joint_states(t_ns bigint, shoulder double, elbow double, lift double, shoulder_vel double, elbow_vel double)"); c.executemany("insert into joint_states values (?,?,?,?,?,?)", J)
    c.execute("create table battery(stamp double, volts double)"); c.executemany("insert into battery values (?,?)", B2)
    c.execute("create table events(t_ns bigint, event varchar, peg integer)"); c.executemany("insert into events values (?,?,?)", E)
    for n in ("joint_states", "battery", "events"): c.execute(f"copy {n} to '{out/n}.parquet' (format parquet)")
    q = lambda s: c.execute(s).fetchone()
    a = {"rows": [q(f"select count(*) from {n}")[0] for n in ("joint_states", "battery", "events")],
         "lowest_real_volts": q("select min(volts) from battery where volts > 0")[0], "zero_readings": q("select count(*) from battery where volts = 0")[0],
         "below_11v5_for_1s_from_s": q("""with b as (select stamp - (select min(stamp) from battery) s, volts from battery where volts > 0),
             w as (select s, max(volts) over (order by s range between current row and 1.0 following) hi, max(s) over () last from b)
             select min(s) from w where hi < 11.5 and s <= last - 1.0""")[0],
         "placed": q("select count(*) from events where event = 'place_ok'")[0], "failed_peg": q("select peg from events where event = 'place_failed'")[0],
         "fastest_shoulder_deg_s": q("select max(abs(shoulder_vel))*180/pi() from joint_states")[0],
         "gap_s": q("select max(g)/1e9 from (select t_ns - lag(t_ns) over (order by t_ns) g from joint_states)")[0]}
    good = np.array([(x - T0/1e9, y) for x, y in B2 if y > 0]); jt = np.array([r[0] for r in J]); s0 = None
    for i, (x, y) in enumerate(good):
        w = good[(good[:, 0] >= x) & (good[:, 0] <= x + 1.0000001)]
        if w[:, 1].max() < 11.5: s0 = x; break
    b = {"lowest_real_volts": good[:, 1].min(), "below_11v5_for_1s_from_s": s0, "fastest_shoulder_deg_s": max(abs(r[4]) for r in J)*180/math.pi, "gap_s": np.diff(jt).max()/1e9}
    for k, x in b.items(): assert abs(a[k] - x) < 1e-3, (k, a[k], x)
    Path(answers).write_text(json.dumps(a, indent=1)); print(json.dumps(a))
main(*sys.argv[1:3])
