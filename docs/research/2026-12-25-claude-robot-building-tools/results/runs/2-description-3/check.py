"""Checks arm.urdf and arm.xml against the brief and the CAD, without using build.py."""
import os, itertools, math, xml.etree.ElementTree as ET
import numpy as np, trimesh, mujoco
from build123d import CenterOf, import_step
os.chdir(os.path.dirname(os.path.abspath(__file__)))
ok = lambda name, err, tol: print(f"{'PASS' if err <= tol else 'FAIL'}  {name}: worst {err:.3g} (allowed {tol:g})")
rng = np.random.default_rng(1)
AT = dict(link1=(0,0,136), link2=(170,0,150), carriage=(220,0,112), finger_left=(220,23,105), finger_right=(220,-23,105))
PART = dict(link1='link1', link2='link2', carriage='carriage', finger_left='finger', finger_right='finger')
J = ['shoulder','elbow','lift','grip_left','grip_right']
LIM = np.array([[-120,120],[-150,150],[-55,0],[0,14],[0,14]], float); LIM[:2]=np.radians(LIM[:2]); LIM[2:]/=1000
def Rz(a,x):  # turn about the upright axis through (x,0), metres
    T=np.eye(4); c,s=math.cos(a),math.sin(a); T[:2,:2]=[[c,-s],[s,c]]; T[:2,3]=[x-c*x,-s*x]; return T
def Tr(*p): T=np.eye(4); T[:3,3]=p; return T
def expect(q):  # motion of each part away from its zero pose, straight from the brief
    a=Rz(q[0],0); b=a@Rz(q[1],.12); c=b@Tr(0,0,q[2])
    return dict(link1=a,link2=b,carriage=c,finger_left=c@Tr(0,-q[3],0),finger_right=c@Tr(0,q[4],0),tip=c)
cad={p:import_step(f'parts/{p}.step') for p in set(PART.values())}
mesh={p:trimesh.load(f'meshes/{p}.stl') for p in cad}
for p in cad:
    b=cad[p].bounding_box(); m=mesh[p]
    ok(f'mesh {p} box vs STEP, mm', np.abs(m.bounds-[[*b.min],[*b.max]]).max(), 1e-3)
    ok(f'mesh {p} volume vs STEP, ratio (closed: {m.is_watertight})', abs(m.volume/cad[p].volume-1), 1e-3)

# plain URDF reader
r=ET.parse('arm.urdf').getroot(); vec=lambda s:np.array([float(t) for t in s.split()])
uj={j.get('name'):j for j in r.findall('joint')}; ul={l.get('name'):l for l in r.findall('link')}
print('urdf links',list(ul)); print('urdf joints',{n:j.get('type') for n,j in uj.items()})
ok('urdf limits', max(np.abs([float(uj[n].find('limit').get(k)) for k in('lower','upper')]-LIM[i]).max() for i,n in enumerate(J)),1e-8)
def urdf_fk(q):
    T={'base_link':np.eye(4)}; val=dict(zip(J,q))
    for n,j in uj.items():
        A=T[j.find('parent').get('link')]@Tr(*vec(j.find('origin').get('xyz')))
        if n in val:
            ax=vec(j.find('axis').get('xyz'))
            A=A@(Rz(val[n]*ax[2],0) if j.get('type')=='revolute' else Tr(*(ax*val[n])))
        T[j.find('child').get('link')]=A
    return T
m=mujoco.MjModel.from_xml_path('arm.xml'); d=mujoco.MjData(m)
mu=mujoco.MjModel.from_xml_path('arm.urdf'); du=mujoco.MjData(mu)
nm=lambda t,n:[mujoco.mj_id2name(m,t,i) for i in range(n)]
O=mujoco.mjtObj; print('mjcf bodies',nm(O.mjOBJ_BODY,m.nbody),'joints',nm(O.mjOBJ_JOINT,m.njnt),'motors',nm(O.mjOBJ_ACTUATOR,m.nu),'sites',nm(O.mjOBJ_SITE,m.nsite))
ok('mjcf limits',np.abs(m.jnt_range-LIM).max(),1e-8)
ok('motors on same-named joint',max(m.actuator_trnid[m.actuator(n).id,0]!=m.joint(n).id for n in J),0)

def geomverts(md,dt,g):
    k=md.geom_dataid[g]; a=md.mesh_vertadr[k]; V=md.mesh_vert[a:a+md.mesh_vertnum[k]]
    return V@dt.geom_xmat[g].reshape(3,3).T+dt.geom_xpos[g]
def full(md,dt):
    M=np.zeros((5,5))
    for i in range(5): mujoco.mj_mulM(md,dt,M[i],np.eye(5)[i])
    return M
poses=[np.zeros(5)]+[np.array(c) for c in itertools.product(*LIM)]+list(rng.uniform(LIM[:,0],LIM[:,1],(200,5)))
e=dict.fromkeys(['urdf mesh','mjcf mesh','urdf tip','mjcf tip','urdf balance point','mjcf balance point','mass matrix urdf vs mjcf'],0.)
from scipy.spatial import cKDTree
for q in poses:
    X=expect(q); T=urdf_fk(q); d.qpos[:]=q; mujoco.mj_forward(m,d); du.qpos[:]=q; mujoco.mj_forward(mu,du)
    ap=lambda T,P:P@T[:3,:3].T+T[:3,3]
    for l,p in PART.items():
        W=ap(X[l],(mesh[p].vertices+AT[l])/1000)
        vis=ul[l].find('visual'); sc=vec(vis.find('geometry/mesh').get('scale'))
        U=ap(T[l]@Tr(*vec(vis.find('origin').get('xyz'))),trimesh.load(vis.find('geometry/mesh').get('filename')).vertices*sc if q is poses[0] else mesh[p].vertices*sc)
        e['urdf mesh']=max(e['urdf mesh'],np.abs(U-W).max())
        e['mjcf mesh']=max(e['mjcf mesh'],cKDTree(geomverts(m,d,m.geom(l).id)).query(W)[0].max())
        C=ap(X[l],(np.array([*cad[p].center(CenterOf.MASS)])+AT[l])[None]/1000)[0]
        e['urdf balance point']=max(e['urdf balance point'],np.abs(ap(T[l],vec(ul[l].find('inertial/origin').get('xyz'))[None])[0]-C).max())
        e['mjcf balance point']=max(e['mjcf balance point'],np.abs(d.body(l).xipos-C).max())
    t=ap(X['tip'],np.array([[.22,0,.059]]))[0]
    e['urdf tip']=max(e['urdf tip'],np.abs(T['tip'][:3,3]-t).max()); e['mjcf tip']=max(e['mjcf tip'],np.abs(d.site('tip').xpos-t).max())
    A=full(m,d); B=full(mu,du)
    e['mass matrix urdf vs mjcf']=max(e['mass matrix urdf vs mjcf'],np.abs(A-B).max())
for k,x in e.items(): ok(f'{k} over {len(poses)} poses',x,2e-7)
for l,p in PART.items():  # mass and inertia against numbers trimesh works out from the mesh
    k=mesh[p].copy(); k.density=1240e-9; I=k.moment_inertia*1e-6
    n=ul[l].find('inertial'); g=n.find('inertia').attrib; f=lambda a:float(g[a])
    IU=np.array([[f('ixx'),f('ixy'),f('ixz')],[f('ixy'),f('iyy'),f('iyz')],[f('ixz'),f('iyz'),f('izz')]])
    R=np.zeros(9); mujoco.mju_quat2Mat(R,m.body(l).iquat); R=R.reshape(3,3); IM=R @ np.diag(m.body(l).inertia)@R.T
    M=cad[p].volume*1240e-9
    ok(f'{l} mass {M:.5f} kg',max(abs(float(n.find("mass").get("value"))/M-1),abs(m.body(l).mass[0]/M-1)),1e-6)
    ok(f'{l} inertia vs mesh, ratio',max(np.abs(IU-I).max(),np.abs(IM-I).max())/I.max(),1e-3)

# motors: step from random/corner starts to random/corner targets, gravity on
w=np.zeros(5); wt=0; over=np.zeros(5)
tg=[np.array(c) for c in itertools.product(*LIM)]+list(rng.uniform(LIM[:,0],LIM[:,1],(30,5)))+[np.zeros(5)]
mujoco.mj_resetData(m,d)
for q in tg:
    s=np.sign(q-d.qpos); d.ctrl[:]=q
    for i in range(2000):
        mujoco.mj_step(m,d); over=np.maximum(over,(d.qpos-q)*s*(s!=0))
        if i==999: wt=max(wt,np.abs(d.qpos-q).max())
    w=np.maximum(w,np.abs(d.qpos-q)); assert np.abs(d.qvel).max()<1e-3, d.qvel
print('worst settled error: shoulder %.2g deg, elbow %.2g deg, lift %.3f mm, grips %.2g %.2g mm'%(*np.degrees(w[:2]),*(w[2:]*1000)))
print('worst overshoot:',np.degrees(over[:2]).round(3),'deg',(over[2:]*1000).round(3),'mm; warnings',[int(x.number) for x in d.warning])
