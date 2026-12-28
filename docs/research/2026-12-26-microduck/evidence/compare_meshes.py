"""Outside sizes: the volunteer's September copies against the maker's current meshes.
Usage: compare_meshes.py STEP_SET/01_STL_original MICRODUCK_RL/src/mjlab_microduck/robot/microduck/assets"""
import numpy as np,sys,struct
from pathlib import Path
old, new = map(Path, sys.argv[1:])
def load(p):
    b=p.read_bytes(); n=struct.unpack('<I',b[80:84])[0]
    a=np.frombuffer(b[84:84+50*n],dtype=np.dtype([('n','<3f4'),('v','<9f4'),('a','<u2')]))['v'].reshape(-1,3)
    return n,np.sort(np.ptp(a,axis=0))*1000
N={p.name.lower():p for p in new.rglob('*.stl')}; O={p.name.lower().split('__')[0]+'.stl':p for p in old.rglob('*.stl')}
same=size=gone=samesize=0
for k,p in sorted(O.items()):
    n,s=load(p); s = s/1000 if s.max()>5000 else s
    if k not in N: gone+=1; print('gone',k); continue
    m,t=load(N[k]); d=np.abs(s-t).max()
    if N[k].read_bytes()==p.read_bytes(): same+=1; tag='identical'
    elif d>0.1: size+=1; tag='size differs'
    else: samesize+=1; tag='same outer size'
    over1 = globals().get('over1',0)+(d>1); print(tag,k,n,m,s.round(1),t.round(1))
print(len(O),'old',len(N),'new; identical',same,'size>0.1mm',size,'same size other triangles',samesize,'gone',gone,'| of the changed, over 1 mm:',over1)
