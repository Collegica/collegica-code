import json,numpy as np
from pathlib import Path
from collections import Counter
from rosbags.rosbag2 import Reader
from rosbags.typesys import get_typestore,Stores
ts=get_typestore(Stores.ROS2_HUMBLE)
n=Counter();J=[];B=[];D={};I=[];logs=[];hd=Counter();last=0;ooo=0;dup=0
ns=lambda h:h.stamp.sec*10**9+h.stamp.nanosec
with Reader(Path('recording')) as r:
    for c,t,raw in r.messages():
        n[c.topic]+=1; ooo+=t<last; last=t
        m=ts.deserialize_cdr(raw,c.msgtype)
        if c.topic=='/joint_states': p=dict(zip(m.name,m.position)); J.append((t,p['shoulder'],p['elbow'],p['lift']))
        elif c.topic=='/battery': B.append((t,m.voltage,m.current))
        elif c.topic=='/base_imu':
            o=m.orientation; I.append((t,o.x,o.y,o.z,o.w))
        elif c.topic=='/detections':
            s=ns(m.header); dup+=s in D; D[s]=min(t,D.get(s,t))
        else: logs.append(m.msg)
t0=1766700000*10**9
jt=np.array([(j[0]-t0)/1e9 for j in J]); j=np.array([x[1:] for x in J])
print('counts',dict(n),sum(n.values()),'out of order',ooo,'dup det',dup)
st=np.abs(np.diff(j,axis=0)); g=np.diff(jt)
print('largest within-run steps',st[g<.03].max(0),'step over gap',st[g>.03],'gaps',g[g>.03])
b=np.array([(x[0]-t0)/1e9 for x in B]);v=np.array([x[1] for x in B],float);i=-np.array([x[2] for x in B],float)
ok=np.isfinite(v)&(v>1); vf=np.interp(b,b[ok],v[ok])
P=vf*i
print('energy hold',P.sum()*.5/3600,'trapz to last',np.trapezoid(P,b)/3600,'invalid',(~ok).sum(), 'batt dt',np.diff(b).min(),np.diff(b).max())
print('volts: biggest valid step',np.abs(np.diff(v[ok])).max())
d=np.array([(t-s)/1e6 for s,t in D.items()])
print('delays',np.sort(d)[-6:],'negatives',(d<0).sum())
q=np.array([x[1:] for x in I]); tilt=np.degrees(np.arccos(1-2*(q[:,0]**2+q[:,1]**2)))
k={round((s-t0)/1e8) for s in D}
print(logs)
a=dict(shoulder_max_deg=float(np.degrees(np.abs(j[:,0]).max())),
 lift_travel_mm=float(st[:,2].sum()*1000),lowest_volts=float(v[ok].min()),energy_wh=float(P.sum()*.5/3600),
 delay_median_ms=float(np.median(d)),delay_max_ms=float(d.max()),frames_without_detection=6000-len(k),
 max_tilt_deg=float(tilt.max()),driver_gap_s=float(g.max()),fault_code='E17',messages=sum(n.values()))
assert min(k)>=0 and max(k)<6000
a={x:(round(y,4) if isinstance(y,float) else y) for x,y in a.items()}
json.dump(a,open('answers.json','w'),indent=1); print(json.dumps(a,indent=1))
