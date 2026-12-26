"""Makes meshes/*.stl, arm.urdf and arm.xml from parts/*.step. Run: python build.py"""
import math, os
import numpy as np
from build123d import CenterOf, export_stl, import_step

HERE = os.path.dirname(os.path.abspath(__file__))
RHO = 1240.0                                   # kg/m^3, solid PLA
os.makedirs(f"{HERE}/meshes", exist_ok=True)

# --- CAD: mass, balance point (m, part frame), inertia about it (kg m^2) ---
props = {}
for part in ("link1", "link2", "carriage", "finger"):
    s = import_step(f"{HERE}/parts/{part}.step")
    export_stl(s, f"{HERE}/meshes/{part}.stl", tolerance=0.01, angular_tolerance=0.1)  # mm
    I = np.array(s.matrix_of_inertia) * RHO * 1e-15          # already about the centre of mass
    com = np.array([*s.center(CenterOf.MASS)]) * 1e-3
    com[abs(com) < 1e-12] = 0; I[abs(I) < 1e-15] = 0
    props[part] = (s.volume * RHO * 1e-9, com, I)

# --- Layout, mm, every joint at zero. "at" = part origin, "joint" = link frame ---
D = math.radians
LINKS = [  # link, part, parent, part origin, link frame, colour
    ("link1", "link1", "base_link", (0, 0, 136), (0, 0, 136), "0.20 0.45 0.75 1"),
    ("link2", "link2", "link1", (170, 0, 150), (120, 0, 150), "0.95 0.60 0.15 1"),
    ("carriage", "carriage", "link2", (220, 0, 112), (220, 0, 112), "0.35 0.65 0.35 1"),
    ("finger_left", "finger", "carriage", (220, 23, 105), (220, 23, 105), "0.80 0.25 0.25 1"),
    ("finger_right", "finger", "carriage", (220, -23, 105), (220, -23, 105), "0.80 0.25 0.25 1"),
]
TIP = (220, 0, 59)
JOINTS = {  # child: name, turning?, axis, low, high, force limit, speed limit, kp, kv
    "link1": ("shoulder", True, "0 0 1", D(-120), D(120), 3, 10, 10, 0.8),
    "link2": ("elbow", True, "0 0 1", D(-150), D(150), 1.5, 10, 5, 0.3),
    "carriage": ("lift", False, "0 0 1", -0.055, 0, 20, 1, 5000, 40),
    "finger_left": ("grip_left", False, "0 -1 0", 0, 0.014, 10, 0.5, 1500, 8),
    "finger_right": ("grip_right", False, "0 1 0", 0, 0.014, 10, 0.5, 1500, 8),
}
frame = {"base_link": np.zeros(3), **{l[0]: np.array(l[4]) / 1000 for l in LINKS}}
v = lambda a: " ".join(f"{float(x):.9g}" for x in np.atleast_1d(a) + 0.0)

# --- URDF ---
u = ['<?xml version="1.0"?>', '<!-- Written by build.py from parts/*.step. Units: m, kg, rad. -->',
     '<robot name="arm">',
     '  <!-- Only MuJoCo reads this block; other programs ignore it. -->',
     '  <mujoco><compiler strippath="false" discardvisual="false" fusestatic="false"/></mujoco>',
     '  <link name="base_link"/>']
for link, part, parent, at, _, rgba in LINKS:
    M, com, I = props[part]; off = np.array(at) / 1000 - frame[link]
    u += [f'  <link name="{link}">', '    <inertial>',
          f'      <origin xyz="{v(off + com)}" rpy="0 0 0"/>', f'      <mass value="{v(M)}"/>',
          f'      <inertia ixx="{v(I[0,0])}" ixy="{v(I[0,1])}" ixz="{v(I[0,2])}" '
          f'iyy="{v(I[1,1])}" iyz="{v(I[1,2])}" izz="{v(I[2,2])}"/>', '    </inertial>',
          '    <visual>', f'      <origin xyz="{v(off)}" rpy="0 0 0"/>',
          f'      <geometry><mesh filename="meshes/{part}.stl" scale="0.001 0.001 0.001"/></geometry>',
          f'      <material name="{link}_colour"><color rgba="{rgba}"/></material>',
          '    </visual>', '  </link>']
u.append('  <link name="tip"/>')
for link, _, parent, *_ in LINKS:
    n, rev, ax, lo, hi, F, V, *_ = JOINTS[link]
    u += [f'  <joint name="{n}" type="{"revolute" if rev else "prismatic"}">',
          f'    <parent link="{parent}"/>', f'    <child link="{link}"/>',
          f'    <origin xyz="{v(frame[link] - frame[parent])}" rpy="0 0 0"/>', f'    <axis xyz="{ax}"/>',
          f'    <limit lower="{v(lo)}" upper="{v(hi)}" effort="{F}" velocity="{V}"/>', '  </joint>']
tip = np.array(TIP) / 1000 - frame["carriage"]
u += ['  <joint name="tip_fixed" type="fixed">', '    <parent link="carriage"/>', '    <child link="tip"/>',
      f'    <origin xyz="{v(tip)}" rpy="0 0 0"/>', '  </joint>', '</robot>', '']
open(f"{HERE}/arm.urdf", "w").write("\n".join(u))

# --- MJCF ---
x = ['<!-- Written by build.py from parts/*.step. Units: m, kg, rad. -->', '<mujoco model="arm">',
     '  <compiler angle="radian" meshdir="meshes" autolimits="true"/>',
     '  <option timestep="0.001" gravity="0 0 -9.81" integrator="implicitfast"/>',
     '  <default>', '    <!-- The meshes are for show only: they do not collide. -->',
     '    <geom type="mesh" contype="0" conaffinity="0" group="2"/>', '  </default>', '  <asset>']
x += [f'    <mesh name="{p}" file="{p}.stl" scale="0.001 0.001 0.001"/>' for p in props]
x += ['  </asset>', '  <worldbody>', '    <light pos="0.1 -0.3 0.8" dir="0 0.3 -0.8"/>', '    <body name="base_link">']
def body(link, ind):
    _, part, parent, at, _, rgba = next(l for l in LINKS if l[0] == link)
    M, com, I = props[part]; off = np.array(at) / 1000 - frame[link]
    n, rev, ax, lo, hi, *_ = JOINTS[link]; s = " " * ind
    full = v([I[0,0], I[1,1], I[2,2], I[0,1], I[0,2], I[1,2]])
    out = [f'{s}<body name="{link}" pos="{v(frame[link] - frame[parent])}">',
           f'{s}  <inertial pos="{v(off + com)}" mass="{v(M)}" fullinertia="{full}"/>',
           f'{s}  <joint name="{n}" type="{"hinge" if rev else "slide"}" axis="{ax}" range="{v([lo, hi])}"/>',
           f'{s}  <geom name="{link}" mesh="{part}" pos="{v(off)}" rgba="{rgba}"/>']
    if link == "carriage": out.append(f'{s}  <site name="tip" pos="{v(tip)}" size="0.003" rgba="1 0 0 1"/>')
    for l in LINKS:
        if l[2] == link: out += body(l[0], ind + 2)
    return out + [f'{s}</body>']
x += body("link1", 6) + ['    </body>', '  </worldbody>', '  <actuator>']
for n, _, _, lo, hi, F, _, kp, kv in JOINTS.values():
    x.append(f'    <position name="{n}" joint="{n}" kp="{kp}" kv="{kv}" ctrlrange="{v([lo, hi])}" forcerange="-{F} {F}"/>')
x += ['  </actuator>', '</mujoco>', '']
open(f"{HERE}/arm.xml", "w").write("\n".join(x))
