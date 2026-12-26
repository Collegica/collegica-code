"""Answers from log/. Run in this folder. Every answer is one SQL query."""
import duckdb, json
one = lambda s: duckdb.sql(s).fetchall()[0]
J, B, E = ("'log/%s.parquet'" % n for n in ("joint_states", "battery", "events"))
T0 = 1766600000000000000

rows = {n: one(f"select count(*) from 'log/{n}.parquet'")[0] for n in ("joint_states", "battery", "events")}

# 0.0 V readings are single-sample sensor dropouts, not real voltages (see check below)
raw_min, zeros = one(f"select min(volts), count(*) filter (volts = 0) from {B}")
lowest = one(f"select min(volts) from {B} where volts > 0")[0]

# runs of consecutive valid samples below 11.5 V; first run lasting >= 1 s, by its start
BELOW = """
with b as (select stamp - (select min(stamp) from {B}) t, volts,
                  row_number() over (order by stamp) i from {B} {w}),
r as (select *, i - row_number() over (partition by volts < 11.5 order by i) g from b)
select round(min(t),3), round(max(t),3), count(*) from r where volts < 11.5
group by g {h} order by 1"""
below = one(BELOW.format(B=B, w="where volts > 0", h="having max(t) - min(t) >= 1.0 - 1e-6"))
all_runs = duckdb.sql(BELOW.format(B=B, w="where volts > 0", h="")).fetchall()
with_zeros = one(BELOW.format(B=B, w="", h="having max(t) - min(t) >= 1.0 - 1e-6"))

placed = one(f"select count(*) from {E} where event = 'place_ok'")[0]
failed = duckdb.sql(f"select peg from {E} where event = 'place_failed'").fetchall()

speed, at = one(f"select degrees(abs(shoulder_vel)), (t_ns-{T0})/1e9 from {J} order by abs(shoulder_vel) desc limit 1")

GAP = f"""select (a-{T0})/1e9, (b-{T0})/1e9, (b-a)/1e9, round((b-a)/2e7)-1 from
 (select lag(t_ns) over (order by t_ns) a, t_ns b from {J}) where b-a > 30000000"""
gaps = duckdb.sql(GAP).fetchall()

ans = dict(rows=rows, lowest_volts=lowest, below_from_s=below[0], placed=placed,
           failed_peg=failed[0][0], shoulder_deg_s=round(speed, 2), gap_s=round(gaps[0][2], 3))
json.dump(ans, open("answers.json", "w"), indent=2)
print(json.dumps(ans, indent=2))
print("raw min", raw_min, "zero readings", zeros)
print("below-11.5 runs (start,end,n), zeros dropped:", all_runs, "| first long run with zeros kept:", with_zeros)
print("place_failed:", failed, "| peak speed at", at, "s | gaps (from,to,s,missing samples):", gaps)

print("\nchecks: speed near the gap (t, angle, deg/s)")
for r in duckdb.sql(f"select (t_ns-{T0})/1e9 t, shoulder, degrees(shoulder_vel) from {J} where t between 61.34 and 61.381 or t between 63.09 and 63.14 order by t").fetchall(): print(r)
print("angle steps that disagree with recorded speed")
for r in duckdb.sql(f"""select t, a, shoulder, shoulder_vel from (select (t_ns-{T0})/1e9 t, shoulder, shoulder_vel,
  lag(shoulder) over (order by t_ns) a from {J}) where abs(shoulder-a) > 0.045 order by t""").fetchall(): print(r)
