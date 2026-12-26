"""Builds meshes/, arm.urdf and arm.xml from parts/*.step.  Run from this folder."""
import math, os
import numpy as np
from build123d import import_step, export_stl, CenterOf

RHO = 1240e-9                       # kg per mm^3
os.makedirs('meshes', exist_ok=True)

def cad(name):
    s = import_step(f'parts/{name}.step')
    export_stl(s, f'meshes/{name}.stl', tolerance=0.005, angular_tolerance=0.05)
    c = s.center(CenterOf.MASS)
    I = np.array(s.solids()[0].matrix_of_inertia) * RHO * 1e-6      # about the balance point, kg m^2
    return dict(m=s.volume*RHO, com=np.array([c.X, c.Y, c.Z]), I=I)
P = {n: cad(n) for n in ('link1', 'link2', 'carriage', 'finger')}

# link, mesh, where the part sits, joint, type, joint/link frame in world, axis, limits, parent,
# URDF effort + velocity, motor kp kv force, colour.   All mm / degrees, at zero pose.
L = [
 ('link1','link1',(0,0,136),'shoulder','revolute',(0,0,136),(0,0,1),(-120,120),'base_link',5,6, 20,1.0,'0.20 0.45 0.80 1'),
 ('link2','link2',(170,0,150),'elbow','revolute',(120,0,150),(0,0,1),(-150,150),'link1',3,6, 10,0.4,'0.95 0.60 0.15 1'),
 ('carriage','carriage',(220,0,112),'lift','prismatic',(220,0,112),(0,0,1),(-55,0),'link2',20,0.5, 10000,300,'0.35 0.70 0.40 1'),
 ('finger_left','finger',(220,23,105),'grip_left','prismatic',(220,23,105),(0,-1,0),(0,14),'carriage',10,0.2, 1000,30,'0.80 0.25 0.25 1'),
 ('finger_right','finger',(220,-23,105),'grip_right','prismatic',(220,-23,105),(0,1,0),(0,14),'carriage',10,0.2, 1000,30,'0.80 0.25 0.25 1'),
]
TIP = np.array((220,0,59.))
# plain boxes for contact, in part coordinates: centre, full size (holes and slot are filled in)
BOX = {'link1':[((60,0,0),(150,30,12))], 'link2':[((0,0,0),(126,26,12))],
       'carriage':[((0,0,0),(18,60,14)),((0,0,44.5),(6,6,75))], 'finger':[((0,0,-23),(16,6,46))]}

def f(v, k=1.0): return ' '.join(f'{(x*k if abs(x*k)>1e-15 else 0):.9g}' for x in np.atleast_1d(v))
frame = {'base_link': np.zeros(3), **{r[0]: np.array(r[5], float) for r in L}}
def lim(t, r): return [math.radians(x) if t=='revolute' else x/1000 for x in r]

# ---------------------------------------------------------------- URDF
u = ['<?xml version="1.0"?>','<!-- Made by make_description.py from parts/*.step. Metres, kilograms, radians. -->','<robot name="arm">',
 '  <!-- Only MuJoCo reads this block; other tools skip it. -->',
 '  <mujoco><compiler strippath="false" discardvisual="false" fusestatic="false" balanceinertia="false"/></mujoco>','',
 '  <link name="base_link"/>']
for (ln,mesh,at,jn,jt,fr,ax,rg,par,eff,vel,kp,kv,col) in L:
    p=P[mesh]; off=np.array(at)-frame[ln]; I=p['I']; lo,hi=lim(jt,rg)
    u += ['',f'  <link name="{ln}">','    <inertial>',
     f'      <origin xyz="{f(off+p["com"],1e-3)}" rpy="0 0 0"/>',f'      <mass value="{p["m"]:.9g}"/>',
     f'      <inertia ixx="{f(I[0,0])}" ixy="{f(I[0,1])}" ixz="{f(I[0,2])}" iyy="{f(I[1,1])}" iyz="{f(I[1,2])}" izz="{f(I[2,2])}"/>',
     '    </inertial>','    <visual>',f'      <origin xyz="{f(off,1e-3)}" rpy="0 0 0"/>',
     f'      <geometry><mesh filename="meshes/{mesh}.stl" scale="0.001 0.001 0.001"/></geometry>',
     f'      <material name="{ln}_colour"><color rgba="{col}"/></material>','    </visual>']
    for c,s in BOX[mesh]:
        u += ['    <collision>',f'      <origin xyz="{f(off+c,1e-3)}" rpy="0 0 0"/>',f'      <geometry><box size="{f(s,1e-3)}"/></geometry>','    </collision>']
    u += ['  </link>',f'  <joint name="{jn}" type="{jt}">',f'    <parent link="{par}"/>',f'    <child link="{ln}"/>',
     f'    <origin xyz="{f(frame[ln]-frame[par],1e-3)}" rpy="0 0 0"/>',f'    <axis xyz="{f(ax)}"/>',
     f'    <limit lower="{lo:.9g}" upper="{hi:.9g}" effort="{eff}" velocity="{vel}"/>','  </joint>']
u += ['','  <link name="tip"/>','  <joint name="tip_fixed" type="fixed">','    <parent link="carriage"/>','    <child link="tip"/>',
 f'    <origin xyz="{f(TIP-frame["carriage"],1e-3)}" rpy="0 0 0"/>','  </joint>','</robot>','']
open('arm.urdf','w').write('\n'.join(u))

# ---------------------------------------------------------------- MJCF
x = ['<!-- Made by make_description.py from parts/*.step. Metres, kilograms, radians. -->','<mujoco model="arm">',
 '  <compiler angle="radian" meshdir="meshes" autolimits="true" inertiafromgeom="false"/>',
 '  <option gravity="0 0 -9.81" timestep="0.001" integrator="implicitfast"/>','',
 '  <default>','    <default class="visual"><geom type="mesh" contype="0" conaffinity="0" group="2"/></default>',
 '    <default class="collision"><geom type="box" group="3" rgba="0.6 0.6 0.6 0.4"/></default>','  </default>','','  <asset>']
x += [f'    <mesh name="{n}" file="{n}.stl" scale="0.001 0.001 0.001"/>' for n in P]
x += ['  </asset>','','  <worldbody>','    <light pos="0.1 -0.3 0.8" dir="0 0.3 -0.8"/>']
def body(ln, ind):
    r=next(r for r in L if r[0]==ln); (_,mesh,at,jn,jt,fr,ax,rg,par,eff,vel,kp,kv,col)=r
    p=P[mesh]; off=np.array(at)-frame[ln]; I=p['I']; lo,hi=lim(jt,rg); s=' '*ind
    o=[f'{s}<body name="{ln}" pos="{f(frame[ln]-frame[par],1e-3)}">',
     f'{s}  <inertial pos="{f(off+p["com"],1e-3)}" mass="{p["m"]:.9g}" fullinertia="{f([I[0,0],I[1,1],I[2,2],I[0,1],I[0,2],I[1,2]])}"/>',
     f'{s}  <joint name="{jn}" type="{"hinge" if jt=="revolute" else "slide"}" axis="{f(ax)}" range="{lo:.9g} {hi:.9g}"/>',
     f'{s}  <geom class="visual" mesh="{mesh}" pos="{f(off,1e-3)}" rgba="{col}"/>']
    o+=[f'{s}  <geom class="collision" pos="{f(off+c,1e-3)}" size="{f(np.array(sz)/2,1e-3)}"/>' for c,sz in BOX[mesh]]
    if ln=='carriage': o.append(f'{s}  <site name="tip" pos="{f(TIP-frame[ln],1e-3)}" size="0.002" rgba="1 0 0 1"/>')
    for c in L:
        if c[8]==ln: o+=body(c[0],ind+2)
    return o+[f'{s}</body>']
x += ['    <body name="base_link">']+body('link1',6)+['    </body>','  </worldbody>','','  <actuator>']
for r in L:
    lo,hi=lim(r[4],r[7]); x.append(f'    <position name="{r[3]}" joint="{r[3]}" kp="{r[11]}" kv="{r[12]}" ctrlrange="{lo:.9g} {hi:.9g}" forcerange="-{r[9]} {r[9]}"/>')
x += ['  </actuator>','</mujoco>','']
open('arm.xml','w').write('\n'.join(x))
