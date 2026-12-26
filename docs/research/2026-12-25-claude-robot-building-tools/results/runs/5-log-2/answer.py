"""Answers the six questions from log/*.parquet. Run from this folder."""
import duckdb, json
q=lambda s: duckdb.sql(s).fetchall()
J,B,E=("'log/%s.parquet'"%n for n in ('joint_states','battery','events'))

# 1. rows
rows={n:q(f"select count(*) from {f}")[0][0] for n,f in (('joint_states',J),('battery',B),('events',E))}

# 2. lowest voltage, leaving out the isolated 0.0 V samples (sensor dropouts)
lowest=q(f"select min(volts) from {B} where volts > 0")[0][0]
dropouts=q(f"select round(stamp-(select min(stamp) from {B}),1), volts from {B} where volts <= 0 order by 1")

# 3. first unbroken run below 11.5 V lasting >= 1 s (dropouts left out)
runs=q(f"""
with b as (select stamp-min(stamp) over () t, volts from {B}),
g as (select t, volts, volts<11.5 low,
        sum(case when volts<11.5 then 0 else 1 end) over (order by t) grp from b where volts>0)
select round(min(t),1), round(max(t),1), count(*), min(volts) from g where low group by grp order by 1""")
below=next(r[0] for r in runs if r[1]-r[0] >= 1.0-1e-6)

# 4. pegs
placed=q(f"select count(distinct peg) from {E} where event='place_ok'")[0][0]
failed=[r[0] for r in q(f"select peg from {E} where event='place_failed'")]

# 5. shoulder speed (magnitude)
speed,at=q(f"""select degrees(abs(shoulder_vel)), (t_ns-(select min(t_ns) from {J}))/1e9
from {J} order by 1 desc limit 1""")[0]
check=q(f"""with d as (select t_ns, shoulder-lag(shoulder) over w ds, (t_ns-lag(t_ns) over w)/1e9 dt,
 (t_ns-min(t_ns) over ())/1e9 t from {J} window w as (order by t_ns))
select max(degrees(abs(ds/dt))) from d where t between 60.1 and 61.38""")[0][0]

# 6. holes: steps between joint samples far above the usual 0.02 s
gaps=q(f"""with d as (select (t_ns-min(t_ns) over ())/1e9 t, (t_ns-lag(t_ns) over (order by t_ns))/1e9 dt from {J})
select t-dt, t, dt, round(dt/0.02)-1 from d where dt>0.03 order by t""")

print('rows',rows); print('lowest',lowest,'dropouts',dropouts); print('low runs (start,end,n,min)',runs)
print('placed',placed,'failed',failed); print('shoulder',speed,'at',at,'from angles',check); print('gaps',gaps)
assert len(failed)==1 and len(gaps)==1
json.dump(dict(rows=rows,lowest_volts=lowest,below_from_s=below,placed=placed,failed_peg=failed[0],
  shoulder_deg_s=round(speed,2),gap_s=round(gaps[0][2],3)),open('answers.json','w'),indent=2)
print(open('answers.json').read())
