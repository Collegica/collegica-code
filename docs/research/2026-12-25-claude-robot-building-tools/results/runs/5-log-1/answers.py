"""Answers the six questions from log/*.parquet and writes answers.json."""
import json, math, os, duckdb
os.chdir(os.path.dirname(os.path.abspath(__file__)))
con = duckdb.connect()
for n in ("joint_states", "battery", "events"):
    con.execute(f"create view {n} as select * from 'log/{n}.parquet'")
one = lambda s: con.execute(s).fetchone()

# 1 rows
rows = {n: one(f"select count(*) from {n}")[0] for n in ("joint_states", "battery", "events")}

# 2 lowest voltage: lone 0.0 V samples are dropouts, not readings
raw_min, zeros = one("select min(volts), count(*) filter (volts <= 0) from battery")
lowest, lowest_t = one("""select volts, stamp - (select min(stamp) from battery)
                          from battery where volts > 0 order by volts limit 1""")

# 3 first run of real readings below 11.5 V lasting >= 1 s (first to last stamp)
below = one("""
with g as (select stamp, volts, stamp - (select min(stamp) from battery) t from battery where volts > 0),
     r as (select *, row_number() over (order by stamp)
                   - row_number() over (partition by volts < 11.5 order by stamp) grp from g)
select min(t), max(t), count(*) from r where volts < 11.5 group by grp
having max(t) - min(t) >= 1.0 - 1e-6 order by 1 limit 1""")

# 4 pegs
placed = one("select count(distinct peg) from events where event = 'place_ok'")[0]
failed = [r[0] for r in con.execute("select peg from events where event = 'place_failed'").fetchall()]

# 5 shoulder top speed (either direction)
deg_s, deg_t = one("""select degrees(abs(shoulder_vel)), (t_ns - (select min(t_ns) from joint_states))/1e9
                      from joint_states order by 1 desc limit 1""")

# 6 holes: any step longer than 1.5 normal periods
holes = con.execute("""
with d as (select t_ns, lead(t_ns) over (order by t_ns) - t_ns dt from joint_states),
     m as (select median(dt) p from d)
select (t_ns - (select min(t_ns) from joint_states))/1e9, dt/1e9, round(dt/p) - 1
from d, m where dt > 1.5*p order by 1""").fetchall()

assert len(failed) == 1 and len(holes) == 1
ans = dict(rows=rows, lowest_volts=lowest, below_from_s=round(below[0], 1), placed=placed,
           failed_peg=failed[0], shoulder_deg_s=round(deg_s, 2), gap_s=round(holes[0][1], 3))
json.dump(ans, open("answers.json", "w"), indent=2)
print(json.dumps(ans, indent=2))
print(f"raw min {raw_min} V from {zeros} zero samples; lowest real at {lowest_t:.1f} s")
print("below run (start, end, samples):", below)
print(f"shoulder peak at {deg_t:.2f} s; holes (start, length, missing samples): {holes}")
