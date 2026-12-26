import pickle, json, struct, collections, numpy as np
# independent raw count of MCAP message records
b=open('recording/bag.mcap','rb').read();cnt=collections.Counter();comp=set();msgs=0
def scan(buf,p):
    global msgs
    while p+9<=len(buf):
        op=buf[p];n=struct.unpack_from('<Q',buf,p+1)[0]
        cnt[op]+=1
        if op==5: msgs+=1
        if op==6:
            q=p+9+8+8+8+4;l=struct.unpack_from('<I',buf,q)[0];c=buf[q+4:q+4+l].decode();comp.add(c);q+=4+l
            m=struct.unpack_from('<Q',buf,q)[0]
            if c=='': scan(buf[q+8:q+8+m],0)
        p+=9+n
        if op==2 and buf is b: break
    return p
end=scan(b,8);print('raw records',dict(cnt),'compression',comp,'messages',msgs,'end',end,len(b))
D=pickle.load(open('d.pkl','rb'))
J=D['/joint_states'];g=lambda n:np.array([x[2][2][x[2][1].index(n)] for x in J])
sh=g('shoulder');li=g('lift');t=np.array([x[0] for x in J])
B=D['/battery'];V=np.array([x[2][1] for x in B],float);I=np.array([x[2][2] for x in B],float);tb=np.arange(1200)*.5
ok=np.isfinite(V)&(V>1);Vf=np.interp(tb,tb[ok],V[ok]);P=-Vf*I
E=P.sum()*.5/3600
print('bad V',(~ok).sum(),'E rect',E,'trapz 599.5s',np.trapezoid(P,tb)/3600,'E dropping bad',P[ok].sum()*.5/3600,'dropped but scaled',P[ok].mean()*600/3600)
c={}
for x in D['/detections']: c[x[1]]=min(c.get(x[1],1<<63),x[0])
d=np.array([v-k for k,v in c.items()])/1e6
Q=np.array([x[2][1:5] for x in D['/base_imu']]);z=1-2*(Q[:,0]**2+Q[:,1]**2)
A=dict(shoulder_max_deg=float(np.degrees(np.abs(sh).max())),lift_travel_mm=float(np.abs(np.diff(li)).sum()*1000),
 lowest_volts=float(V[ok].min()),energy_wh=float(E),delay_median_ms=float(np.median(d)),delay_max_ms=float(d.max()),
 frames_without_detection=6000-len(c),max_tilt_deg=float(np.degrees(np.arccos(z.min()))),driver_gap_s=float(np.diff(t).max()/1e9),
 fault_code='E17',messages=sum(map(len,D.values())))
A={k:round(v,4) if isinstance(v,float) else v for k,v in A.items()}
json.dump(A,open('answers.json','w'),indent=1);print(json.dumps(A,indent=1))
from scipy.spatial.transform import Rotation as R
print('tilt check',np.degrees(np.arccos(R.from_quat(Q).apply([0,0,1])[:,2].min())))
w=np.array([x[2][2] for x in J]);print('naive shoulder',np.degrees(abs(w[:,0]).max()),'naive lift',abs(np.diff(w[:,2])).sum()*1000,'break mm',abs(np.diff(li)).max()*1000)
