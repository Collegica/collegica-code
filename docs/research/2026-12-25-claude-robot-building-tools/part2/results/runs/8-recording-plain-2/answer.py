import pickle,json,struct,numpy as np
from collections import Counter
D=pickle.load(open('d.pkl','rb'))
# independent raw count of MCAP message records
b=open('recording/bag.mcap','rb').read(); ops=Counter(); comp=Counter()
def walk(buf,p,end):
    while p+9<=end:
        op,n=struct.unpack_from('<BQ',buf,p); p+=9; ops[op]+=1
        if op==6:
            k=struct.unpack_from('<I',buf,p+28)[0]; name=buf[p+32:p+32+k].decode(); comp[name]+=1
            q=p+32+k; m=struct.unpack_from('<Q',buf,q)[0]; ch=buf[q+8:q+8+m]
            if name=='zstd':
                import zstandard; ch=zstandard.ZstdDecompressor().decompress(ch,max_output_size=struct.unpack_from('<Q',buf,p+16)[0])
            elif name: raise SystemExit('compression '+name)
            walk(ch,0,len(ch))
        elif op==11: print('stats msgs',struct.unpack_from('<Q',buf,p)[0])
        p+=n
    print('left',end-p) if buf is b else None
walk(b,8,len(b)-8); print('raw message records',ops[5],dict(ops),comp)
J=D['/joint_states'];j=lambda n:np.array([r[4][r[3].index(n)] for r in J])
t=np.array([r[0] for r in J]);s=np.array([r[1] for r in J])
B=D['/battery'];V=np.array([r[3] for r in B],float);I=np.array([r[4] for r in B],float);tb=np.array([r[1]-B[0][1] for r in B])/1e9
ok=np.isfinite(V)&(V>1);Vf=np.interp(tb,tb[ok],V[ok]);P=-Vf*I
print('energy: 0.5s*sum',P.sum()*.5/3600,'trapz 599.5s',np.trapezoid(P,tb)/3600,'skip bad',P[ok].sum()*.5/3600,'mean*600',P[ok].mean()/6)
first={}
for r in D['/detections']: first.setdefault(r[1],(r[0]-r[1])/1e6)
dl=np.array(list(first.values())); al=np.array([(r[0]-r[1])/1e6 for r in D['/detections']]); print('median with copies',np.median(al))
q=np.array([r[3] for r in D['/base_imu']]);x,y,z,w=(q/np.linalg.norm(q,axis=1)[:,None]).T
tilt=np.degrees(np.arccos(np.clip(1-2*(x*x+y*y),-1,1)))
sh=j('shoulder'); wrong=np.array([r[4][0] for r in J]);wl=np.array([r[4][2] for r in J])
print('by position instead of name: shoulder',np.degrees(abs(wrong).max()),'lift',1e3*abs(np.diff(wl)).sum())
l=j('lift');print('lift jump over break mm',1e3*abs(np.diff(l))[np.diff(t).argmax()],'stamp gap',np.diff(s).max()/1e9)
A=dict(shoulder_max_deg=round(float(np.degrees(abs(sh).max())),4),lift_travel_mm=round(float(abs(np.diff(l)).sum()*1e3),3),
 lowest_volts=round(float(V[ok].min()),4),energy_wh=round(float(P.sum()*.5/3600),4),
 delay_median_ms=round(float(np.median(dl)),3),delay_max_ms=round(float(dl.max()),3),
 frames_without_detection=6000-len(first),max_tilt_deg=round(float(tilt.max()),4),
 driver_gap_s=round(float(np.diff(t).max()/1e9),4),fault_code='E17',messages=sum(map(len,D.values())))
json.dump(A,open('answers.json','w'),indent=2);print(open('answers.json').read())
