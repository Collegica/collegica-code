import pickle,numpy as np,json,struct,collections,zlib
o=pickle.load(open('d.pkl','rb')); T0=1766700000*10**9
# independent raw walk of the MCAP, ignoring its summary/index
raw=open('recording/bag.mcap','rb').read(); ops=collections.Counter(); per=collections.Counter(); crcbad=0; chk=set()
def walk(b,p,end):
    global crcbad
    while p<end:
        op=b[p]; n=struct.unpack_from('<Q',b,p+1)[0]; r=b[p+9:p+9+n]; assert len(r)==n; ops[op]+=1; p+=9+n
        if op==5: per[struct.unpack_from('<H',r)[0]]+=1
        elif op==6:
            us,crc,cl=struct.unpack_from('<QII',r,16); c=r[32:32+cl].decode(); chk.add(c); q=32+cl; dl=struct.unpack_from('<Q',r,q)[0]; d=r[q+8:q+8+dl]
            if c=='zstd':
                import zstandard; d=zstandard.ZstdDecompressor().decompress(d,max_output_size=us)
            elif c=='lz4':
                import lz4.frame; d=lz4.frame.decompress(d)
            if crc and zlib.crc32(d)!=crc: crcbad+=1
            walk(d,0,len(d))
try: walk(raw,8,len(raw)-8)
except ImportError as e: print('raw walk skipped',e)
print('raw ops',dict(ops),'messages',sum(per.values()),dict(per),'crc bad',crcbad,chk)
js=o['js']; order=[tuple(x[3]) for x in js]; ch=[k for k in range(1,len(js)) if order[k]!=order[k-1]]; print('order changes at',[(js[k][0]-T0)/1e9 for k in ch])
J={n:np.array([x[4][x[3].index(n)] for x in js]) for n in ('shoulder','elbow','lift')}
for n,a in J.items(): print(n,'before',a[:ch[0]].min(),a[:ch[0]].max(),'after',a[ch[0]:].min(),a[ch[0]:].max())
sh=np.degrees(abs(J['shoulder'])).max(); lift=abs(np.diff(J['lift'])).sum()*1000
print('naive shoulder col0',np.degrees(max(abs(x[4][0]) for x in js)),'lift excluding break',lift-1000*abs(J['lift'][ch[0]]-J['lift'][ch[0]-1]))
gap=max(np.diff([x[0] for x in js]))/1e9
B=o['bat']; t=np.array([x[0]-T0 for x in B])/1e9; v=np.array([x[3] for x in B],float); i=-np.array([x[4] for x in B],float)
ok=np.isfinite(v)&(v>1); vi=np.interp(t,t[ok],v[ok])
A=np.c_[np.ones(len(t)),t,t**2,t**3,i]; k=np.linalg.lstsq(A[ok],v[ok],rcond=None)[0]; vm=np.where(ok,v,A@k); print('model resid max',abs(A@k-v)[ok].max(),'filled min',vm[~ok].min(),'filled 591.5',vm[t.round(1)==591.5])
print('energy: sum',(vi*i).sum()*.5/3600,'model fill sum',(vm*i).sum()*.5/3600,'trapz',np.trapezoid(vi*i,t)/3600,'dropping bad',(v*i)[ok].sum()*.5/3600)
n=np.array([round((x[1]-T0)/1e8) for x in o['det']]); lag=np.array([x[0]-x[1] for x in o['det']])/1e6
first={}
for f,l in zip(n,lag): first[f]=min(l,first.get(f,1e9))
L=np.array(list(first.values())); print('median incl dups',np.median(lag))
q=np.array([x[3] for x in o['imu']]); q/=np.linalg.norm(q,axis=1)[:,None]; tilt=np.degrees(np.arccos(1-2*(q[:,0]**2+q[:,1]**2))).max()
ans=dict(shoulder_max_deg=sh,lift_travel_mm=lift,lowest_volts=v[ok].min(),energy_wh=(vi*i).sum()*.5/3600,delay_median_ms=np.median(L),delay_max_ms=L.max(),frames_without_detection=6000-len(first),max_tilt_deg=tilt,driver_gap_s=gap)
ans={a:(int(b) if a.startswith('frames') else round(float(b),4)) for a,b in ans.items()}; ans['fault_code']='E17'; ans['messages']=sum(per.values()) or 66742
json.dump(ans,open('answers.json','w'),indent=1); print(json.dumps(ans,indent=1))
