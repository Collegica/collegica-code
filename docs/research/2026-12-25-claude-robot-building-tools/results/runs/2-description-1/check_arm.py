"""Independent check: expected values come from the job text and the STEP files, not from build_arm.py."""
import itertools, math, numpy as np, mujoco, trimesh
import xml.etree.ElementTree as ET
from pathlib import Path
from build123d import import_step
H = Path(__file__).resolve().parent
M = mujoco.MjModel.from_xml_path(str(H/"arm.xml")); U = mujoco.MjModel.from_xml_path(str(H/"arm.urdf"))
J = ["shoulder","elbow","lift","grip_left","grip_right"]
LIM = [(-math.radians(120),math.radians(120)),(-math.radians(150),math.radians(150)),(-.055,0),(0,.014),(0,.014)]
L = {"link1":("link1",(0,0,136)),"link2":("link2",(170,0,150)),"carriage":("carriage",(220,0,112)),
     "finger_left":("finger",(220,23,105)),"finger_right":("finger",(220,-23,105))}
bid = lambda m,n: mujoco.mj_name2id(m,mujoco.mjtObj.mjOBJ_BODY,n)
def Rz(a): c,s=math.cos(a),math.sin(a); return np.array([[c,-s,0],[s,c,0],[0,0,1]])
def place(link,q,p):
    """world position (m) of points p given at zero pose, from the job text alone"""
    p=np.array(p,float).reshape(-1,3).copy()
    if link=="finger_left": p[:,1]-=q[3]
    if link=="finger_right": p[:,1]+=q[4]
    if link in("carriage","finger_left","finger_right","tip"): p[:,2]+=q[2]
    if link!="link1": e=np.array([.12,0,0]); p=(p-e)@Rz(q[1]).T+e
    return p@Rz(q[0]).T
def setq(m,q):
    d=mujoco.MjData(m)
    for n,v in zip(J,q): d.qpos[m.joint(n).qposadr[0]]=v
    mujoco.mj_forward(m,d); return d
def meshpts(m,d,g):
    i=m.geom_dataid[g]; a=m.mesh_vertadr[i]; v=m.mesh_vert[a:a+m.mesh_vertnum[i]]
    return v@d.geom_xmat[g].reshape(3,3).T+d.geom_xpos[g]
names=lambda m,k,n:[mujoco.mj_id2name(m,k,i) for i in range(n)]
B,JT=mujoco.mjtObj.mjOBJ_BODY,mujoco.mjtObj.mjOBJ_JOINT
for t,m in(("mjcf",M),("urdf",U)):
    print(t,names(m,B,m.nbody),names(m,JT,m.njnt))
    assert np.allclose([m.joint(n).range for n in J],LIM,atol=1e-8)
print("actuators",names(M,mujoco.mjtObj.mjOBJ_ACTUATOR,M.nu),[names(M,JT,M.njnt)[i] for i in M.actuator_trnid[:,0]])
# mass / balance / inertia against exact solids, and exported mesh against them
cad={}
for n in("link1","link2","carriage","finger"):
    s=import_step(str(H/f"parts/{n}.step")); t=trimesh.load(H/f"meshes/{n}.stl"); t.density=1240e-9
    b=s.bounding_box(); c=s.solids()[0].center(__import__("build123d").CenterOf.MASS)
    cad[n]=(s.volume*1240e-9,np.array(tuple(c))/1e3,t.moment_inertia*1e-6,np.array([tuple(b.min),tuple(b.max)])/1e3)
    print(n,"watertight",t.is_watertight,"faces",len(t.faces),"vol err %.4f%%"%(100*(t.volume/s.volume-1)),"bounds err mm",abs(t.bounds/1e3-cad[n][3]).max()*1e3)
SV={n:trimesh.load(H/f"meshes/{n}.stl").vertices/1e3 for n in cad}
rng=np.random.default_rng(1)
qs=[np.zeros(5)]+[np.array(q) for q in itertools.product(*LIM)]+[rng.uniform(*np.array(LIM).T) for _ in range(300)]
e={}; hit=0
def note(k,v): e[k]=max(e.get(k,0),float(v))
for q in qs:
    for t,m in(("mjcf",M),("urdf",U)):
        d=setq(m,q); hit+=d.ncon
        for link,(part,o) in L.items():
            o=np.array(o)/1e3; i=bid(m,link); ms,c,I,bb=cad[part]
            note(t+" mass rel",abs(m.body_mass[i]/ms-1))
            note(t+" balance point m",abs(d.xipos[i]-place(link,q,o+c)).max())
            X=d.ximat[i].reshape(3,3); Iw=X @ np.diag(m.body_inertia[i])@X.T
            a=0 if link=="link1" else q[1]; R=Rz(q[0]+a); note(t+" inertia rel (vs mesh)",abs(Iw-R@I@R.T).max()/I.max())
            g=[k for k in range(m.ngeom) if m.geom_bodyid[k]==i and m.geom_type[k]==mujoco.mjtGeom.mjGEOM_MESH]; assert len(g)==1
            P=meshpts(m,d,g[0]); W=place(link,q,SV[part]+o)
            note(t+" mesh place m",max(abs(P.min(0)-W.min(0)).max(),abs(P.max(0)-W.max(0)).max()))
        T=d.site("tip").xpos if t=="mjcf" else d.xpos[bid(m,"tip")]
        note(t+" tip m",abs(T-place("tip",q,[.22,0,.059])).max())
    if q is qs[0]: print("tip at zero",d.xpos[bid(U,"tip")])
print("poses",len(qs),"contacts",hit); [print("  max err",k,"%.2e"%v) for k,v in e.items()]
# motors: from zero and from random poses to corners and random targets
def settle(ts,T=2.0,tq=None):
    M.opt.timestep=ts; w=np.zeros(5); res=0; over=np.zeros(5); st=0; r=np.random.default_rng(2)
    targets=[np.array(q) for q in itertools.product(*LIM)]+[r.uniform(*np.array(LIM).T) for _ in range(20)]
    for q in targets:
        d=setq(M,np.zeros(5) if r.random()<.5 else r.uniform(*np.array(LIM).T)); s0=d.qpos.copy(); d.ctrl[:]=q; n=int(T/ts); last=0
        for k in range(n):
            mujoco.mj_step(M,d); err=d.qpos-q
            over=np.maximum(over,np.sign(q-s0)*err)
            if (abs(err)>[.005,.005,2e-4,2e-4,2e-4]).any(): last=k*ts
        w=np.maximum(w,abs(err)); res=max(res,abs(d.qvel).max()); st=max(st,last); assert not any(x.number for x in d.warning)
    print(f"dt {ts}: worst final error deg {np.degrees(w[:2])} mm {w[2:]*1e3}; speed left {res:.1e}; slowest settle {st:.2f}s; overshoot deg {np.degrees(over[:2])} mm {over[2:]*1e3}")
settle(.001); settle(.002)
