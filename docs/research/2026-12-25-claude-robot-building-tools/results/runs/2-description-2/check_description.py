"""Independent checks of arm.urdf and arm.xml against parts/*.step and the numbers in JOB.md."""
import itertools, math, numpy as np, trimesh, mujoco, xml.etree.ElementTree as ET
from build123d import import_step
v=lambda s:np.array([float(a) for a in s.split()])
PLACE={'link1':('link1',(0,0,136)),'link2':('link2',(170,0,150)),'carriage':('carriage',(220,0,112)),
       'finger_left':('finger',(220,23,105)),'finger_right':('finger',(220,-23,105))}
J=['shoulder','elbow','lift','grip_left','grip_right']
bad=0
def ok(name,err,tol):
    global bad; g=err<=tol; bad+=not g; print('ok  ' if g else 'FAIL',f'{name}: {err:.3g} (limit {tol:g})')

def T(p,R=np.eye(3)): m=np.eye(4); m[:3,:3]=R; m[:3,3]=p; return m
def Rz(a): c,s=math.cos(a),math.sin(a); return np.array([[c,-s,0],[s,c,0],[0,0,1.]])
# expected motion, straight from the job text (metres)
def expect(q):
    sh=T((0,0,0),Rz(q[0])); el=sh@T((.12,0,0))@T((0,0,0),Rz(q[1]))@T((-.12,0,0)); ca=el@T((0,0,q[2]))
    return {'link1':sh,'link2':el,'carriage':ca,'finger_left':ca@T((0,-q[3],0)),'finger_right':ca@T((0,q[4],0)),'tip':ca}
# URDF read by hand
root=ET.parse('arm.urdf').getroot()
def urdf_fk(q):
    W={'base_link':np.eye(4)}; todo=root.findall('joint')
    while todo:
        for j in list(todo):
            pa=j.find('parent').get('link')
            if pa in W:
                M=W[pa]@T(v(j.find('origin').get('xyz'))); n=j.get('name')
                if n in J:
                    a=v(j.find('axis').get('xyz')); x=q[J.index(n)]
                    M=M@(T(a*x) if j.get('type')=='prismatic' else trimesh.transformations.rotation_matrix(x,a))
                W[j.find('child').get('link')]=M; todo.remove(j)
    return W
mx=mujoco.MjModel.from_xml_path('arm.xml'); mu=mujoco.MjModel.from_xml_path('arm.urdf')
nm=lambda m,t,n:[mujoco.mj_id2name(m,t,i) for i in range(n)]
print('MJCF bodies',nm(mx,mujoco.mjtObj.mjOBJ_BODY,mx.nbody),'joints',nm(mx,mujoco.mjtObj.mjOBJ_JOINT,mx.njnt),'motors',nm(mx,mujoco.mjtObj.mjOBJ_ACTUATOR,mx.nu),'sites',nm(mx,mujoco.mjtObj.mjOBJ_SITE,mx.nsite))
print('URDF links',[l.get('name') for l in root.findall('link')],'joints',[(j.get('name'),j.get('type')) for j in root.findall('joint')])
print('ranges',mx.jnt_range.tolist()); ok('ranges URDF vs MJCF',abs(mx.jnt_range-mu.jnt_range).max(),1e-8)

# CAD mass / balance / inertia by a second route: a fine triangle mesh integrated by trimesh
for ln,(part,at) in PLACE.items():
    s=import_step(f'parts/{part}.step'); V,F=s.tessellate(.0005,.01)
    t=trimesh.Trimesh([[p.X,p.Y,p.Z] for p in V],F); t.merge_vertices(); t.fix_normals(); t.density=1240e-9
    m,com,I=t.mass,(t.center_mass+at)/1000,t.moment_inertia*1e-6
    e=root.find(f"link[@name='{ln}']"); i=e.find('inertial'); a=i.find('inertia')
    A=np.array([[float(a.get('i'+''.join(sorted(p+q)))) for q in 'xyz'] for p in 'xyz'])
    ok(ln+' URDF mass',abs(float(i.find('mass').get('value'))/m-1),1e-4)
    ok(ln+' URDF balance point m',abs((urdf_fk([0]*5)[ln]@np.append(v(i.find('origin').get('xyz')),1))[:3]-com).max(),1e-7)
    ok(ln+' URDF inertia',abs(A-I).max()/I.max(),1e-4)
    for tag,M in(('MJCF',mx),('URDF-in-MuJoCo',mu)):
        d=mujoco.MjData(M); mujoco.mj_forward(M,d); b=M.body(ln).id
        R=d.ximat[b].reshape(3,3); IW=R @ np.diag(M.body_inertia[b])@R.T
        ok(f'{ln} {tag} mass/com/inertia',max(abs(M.body_mass[b]/m-1),abs(d.xipos[b]-com).max()*1e3,abs(IW-I).max()/I.max()),1e-4)

# where every mesh point goes, both files, against STEP bounding shape moved per the job text
rng=np.random.default_rng(0); lo,hi=mx.jnt_range.T
Q=[np.zeros(5)]+[np.where(np.eye(5)[k]>0,b,0.) for k in range(5) for b in(lo,hi)]+list(rng.uniform(lo,hi,(40,5)))
w={'MJCF mesh':0,'URDF mesh':0,'URDF-in-MuJoCo mesh':0,'MJCF tip':0,'URDF tip':0}
stl={p:trimesh.load(f'meshes/{p}.stl') for p in('link1','link2','carriage','finger')}
for p,t in stl.items():
    b=import_step(f'parts/{p}.step').bounding_box(); ok(p+' mesh box vs STEP mm',abs(t.bounds-[[*b.min],[*b.max]]).max(),1e-3); assert t.is_watertight
for q in Q:
    E=expect(q); U=urdf_fk(q); tip0=np.array([.22,0,.059,1])
    w['URDF tip']=max(w['URDF tip'],abs(U['tip'][:3,3]-(E['tip']@tip0)[:3]).max())
    D={}
    for M in(mx,mu): D[id(M)]=d=mujoco.MjData(M); d.qpos[:]=q; mujoco.mj_forward(M,d)
    w['MJCF tip']=max(w['MJCF tip'],abs(D[id(mx)].site('tip').xpos-(E['tip']@tip0)[:3]).max())
    for ln,(p,at) in PLACE.items():
        pts=(stl[p].bounds+at)/1000; want=E[ln]@np.array([np.append(np.where(c,pts[1],pts[0]),1) for c in itertools.product((0,1),repeat=3)]).T
        vis=root.find(f"link[@name='{ln}']/visual"); sc=v(vis.find('geometry/mesh').get('scale')); o=v(vis.find('origin').get('xyz'))
        tt=trimesh.load(vis.find('geometry/mesh').get('filename')); B=tt.bounds*sc+o
        got=U[ln]@np.array([np.append(np.where(c,B[1],B[0]),1) for c in itertools.product((0,1),repeat=3)]).T
        w['URDF mesh']=max(w['URDF mesh'],abs(got-want).max())
        for tag,M in(('MJCF mesh',mx),('URDF-in-MuJoCo mesh',mu)):
            d=D[id(M)]; g=[g for g in range(M.ngeom) if M.geom_bodyid[g]==M.body(ln).id and M.geom_type[g]==mujoco.mjtGeom.mjGEOM_MESH]; assert len(g)==1
            k=M.geom_dataid[g[0]]; X=M.mesh_vert[M.mesh_vertadr[k]:][:M.mesh_vertnum[k]]@d.geom_xmat[g[0]].reshape(3,3).T+d.geom_xpos[g[0]]
            back=(np.linalg.inv(E[ln])@np.c_[X,np.ones(len(X))].T)[:3]
            w[tag]=max(w[tag],abs(np.array([back.min(1),back.max(1)])-pts).max())
for k,e in w.items(): ok(f'{k} position m over {len(Q)} poses',e,1e-6)

# contact boxes: nothing may touch anywhere in range
n=0; d=mujoco.MjData(mx)
for q in list(itertools.product(*zip(lo,hi)))+list(rng.uniform(lo,hi,(5000,5))): d.qpos[:]=q; mujoco.mj_forward(mx,d); n+=d.ncon
ok('self-contacts in range',n,0)

# motors, gravity on: one at a time, then all together, from zero, 2 s
def settle(c,t=2):
    d=mujoco.MjData(mx); d.ctrl[:]=c; pk=np.zeros(5)-9; mn=np.zeros(5)+9
    for _ in range(int(t/mx.opt.timestep)): mujoco.mj_step(mx,d); pk=np.maximum(pk,d.qpos); mn=np.minimum(mn,d.qpos)
    return d,pk,mn
W=np.zeros(5); vel=0; nw=0; over=0
for c in Q+[np.array(c) for c in itertools.product(*zip(lo,hi))]:
    d,pk,mn=settle(c); W=np.maximum(W,abs(d.qpos-c)); vel=max(vel,abs(d.qvel).max()); nw+=sum(x.number for x in d.warning)
    over=max(over,max((pk-np.maximum(c,0)).max(),(np.minimum(c,0)-mn).max()))
print('worst rest error rad,rad,m,m,m',W,'overshoot',over)
ok('hinges rest error rad',W[:2].max(),1e-3); ok('slides rest error m',W[2:].max(),1e-4); ok('still moving',vel,1e-4); ok('warnings',nw,0)
print('FAILED' if bad else 'ALL GOOD',bad)
