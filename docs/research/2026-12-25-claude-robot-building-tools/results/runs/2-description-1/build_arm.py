"""Reads parts/*.step and writes meshes/*.stl, arm.urdf and arm.xml from one set of numbers."""
import math
from pathlib import Path
from build123d import CenterOf, export_stl, import_step

HERE = Path(__file__).resolve().parent
RHO = 1240.0                       # kg/m^3, solid PLA
f = lambda v: "0" if abs(v) < 1e-15 else f"{v:.9g}"
vec = lambda *p: " ".join(f(x) for x in p)

# ---- CAD: mass (kg), balance point (m, part frame), inertia about it (kg m^2)
(HERE / "meshes").mkdir(exist_ok=True)
cad = {}
for n in ("link1", "link2", "carriage", "finger"):
    s = import_step(str(HERE / "parts" / f"{n}.step"))
    c, I, k = s.solids()[0].center(CenterOf.MASS), s.solids()[0].matrix_of_inertia, RHO * 1e-15   # mm^5 -> kg m^2
    cad[n] = dict(m=s.volume * 1e-9 * RHO, c=[c.X / 1e3, c.Y / 1e3, c.Z / 1e3],
                  I=[k * I[i][j] for i, j in ((0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2))])
    export_stl(s, str(HERE / "meshes" / f"{n}.stl"), tolerance=0.005, angular_tolerance=0.05)

# ---- Arm, world millimetres with every joint at zero
D = math.radians
# link: (part, part origin, colour, collision boxes [(centre, size)] in the part frame)
LINKS = {
    "link1": ("link1", (0, 0, 136), (.20, .45, .75, 1), [((60, 0, 0), (150, 30, 12))]),
    "link2": ("link2", (170, 0, 150), (.90, .55, .15, 1), [((0, 0, 0), (126, 26, 12))]),
    "carriage": ("carriage", (220, 0, 112), (.35, .35, .38, 1),
                 [((0, 0, 0), (18, 60, 14)), ((0, 0, 44.5), (6, 6, 75))]),
    "finger_left": ("finger", (220, 23, 105), (.25, .65, .40, 1), [((0, 0, -23), (16, 6, 46))]),
    "finger_right": ("finger", (220, -23, 105), (.25, .65, .40, 1), [((0, 0, -23), (16, 6, 46))]),
}
# joint: type, parent, child, world origin (= child link frame), axis, lo, hi (SI),
#        effort, velocity, motor kp. Joint damping = effort / velocity, so full effort just
#        reaches the rated speed. Effort, velocity and kp are chosen here, not taken from the CAD.
JOINTS = {
    "shoulder": ("revolute", "base_link", "link1", (0, 0, 136), (0, 0, 1), D(-120), D(120), 3, 6, 10),
    "elbow": ("revolute", "link1", "link2", (120, 0, 150), (0, 0, 1), D(-150), D(150), 2, 6, 10),
    "lift": ("prismatic", "link2", "carriage", (220, 0, 112), (0, 0, 1), -.055, 0, 20, .5, 5000),
    "grip_left": ("prismatic", "carriage", "finger_left", (220, 23, 105), (0, -1, 0), 0, .014, 10, .2, 2000),
    "grip_right": ("prismatic", "carriage", "finger_right", (220, -23, 105), (0, 1, 0), 0, .014, 10, .2, 2000),
}
TIP = (220, 0, 59)
frame = {"base_link": (0, 0, 0), **{j[2]: j[3] for j in JOINTS.values()}}
rel = lambda p, link: [(a - b) / 1e3 for a, b in zip(p, frame[link])]      # world mm -> link m

# ---- URDF
u = ['<?xml version="1.0"?>', '<!-- Written by build_arm.py. Metres, kilograms, radians. -->', '<robot name="arm">',
     '  <!-- Read only by MuJoCo; other URDF readers skip it. -->',
     '  <mujoco><compiler strippath="false" discardvisual="false" fusestatic="false"/></mujoco>',
     '  <link name="base_link"/>']
for link, (part, org, rgba, boxes) in LINKS.items():
    o, p = rel(org, link), cad[part]
    I = dict(zip(("ixx", "iyy", "izz", "ixy", "ixz", "iyz"), p["I"]))
    u += [f'  <link name="{link}">', '    <inertial>',
          f'      <origin xyz="{vec(*(a + b for a, b in zip(o, p["c"])))}" rpy="0 0 0"/>',
          f'      <mass value="{f(p["m"])}"/>',
          '      <inertia ' + " ".join(f'{k}="{f(I[k])}"' for k in ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")) + '/>',
          '    </inertial>', '    <visual>', f'      <origin xyz="{vec(*o)}" rpy="0 0 0"/>',
          f'      <geometry><mesh filename="meshes/{part}.stl" scale="0.001 0.001 0.001"/></geometry>',
          f'      <material name="{part}"><color rgba="{vec(*rgba)}"/></material>', '    </visual>']
    for bc, bs in boxes:
        u += ['    <collision>', f'      <origin xyz="{vec(*(a + b / 1e3 for a, b in zip(o, bc)))}" rpy="0 0 0"/>',
              f'      <geometry><box size="{vec(*(b / 1e3 for b in bs))}"/></geometry>', '    </collision>']
    u += ['  </link>']
u += ['  <link name="tip"/>']
for name, (typ, par, ch, org, ax, lo, hi, eff, vel, kp) in JOINTS.items():
    u += [f'  <joint name="{name}" type="{typ}">', f'    <parent link="{par}"/>', f'    <child link="{ch}"/>',
          f'    <origin xyz="{vec(*rel(org, par))}" rpy="0 0 0"/>', f'    <axis xyz="{vec(*ax)}"/>',
          f'    <limit lower="{f(lo)}" upper="{f(hi)}" effort="{f(eff)}" velocity="{f(vel)}"/>', f'    <dynamics damping="{f(eff / vel)}" friction="0"/>', '  </joint>']
u += ['  <joint name="tip_fixed" type="fixed">', '    <parent link="carriage"/>', '    <child link="tip"/>',
      f'    <origin xyz="{vec(*rel(TIP, "carriage"))}" rpy="0 0 0"/>', '  </joint>', '</robot>', '']
(HERE / "arm.urdf").write_text("\n".join(u))

# ---- MJCF
x = ['<!-- Written by build_arm.py. Metres, kilograms, radians. -->', '<mujoco model="arm">',
     '  <compiler angle="radian" meshdir="meshes"/>',
     '  <option timestep="0.001" gravity="0 0 -9.81" integrator="implicitfast"/>', '  <default>',
     '    <default class="visual"><geom type="mesh" contype="0" conaffinity="0" group="2" mass="0"/></default>',
     '    <default class="collision"><geom type="box" group="3" mass="0" rgba="0.8 0.3 0.3 0.4"/></default>',
     '  </default>', '  <asset>']
x += [f'    <mesh name="{n}" file="{n}.stl" scale="0.001 0.001 0.001"/>' for n in cad]
x += ['  </asset>', '  <worldbody>', '    <light pos="0.2 -0.3 1" dir="0 0.3 -1"/>', '    <body name="base_link">']
def body(link, d):
    s = "  " * d
    jn, (typ, par, _, org, ax, lo, hi, eff, vel, _) = next((k, v) for k, v in JOINTS.items() if v[2] == link)
    part, porg, rgba, boxes = LINKS[link]
    o, p = rel(porg, link), cad[part]
    out = [f'{s}<body name="{link}" pos="{vec(*rel(org, par))}">',
           f'{s}  <joint name="{jn}" type="{"hinge" if typ == "revolute" else "slide"}" axis="{vec(*ax)}" '
           f'limited="true" range="{f(lo)} {f(hi)}" damping="{f(eff / vel)}"/>',
           f'{s}  <inertial pos="{vec(*(a + b for a, b in zip(o, p["c"])))}" mass="{f(p["m"])}" fullinertia="{vec(*p["I"])}"/>',
           f'{s}  <geom name="{link}_visual" class="visual" mesh="{part}" pos="{vec(*o)}" rgba="{vec(*rgba)}"/>']
    for i, (bc, bs) in enumerate(boxes):
        out.append(f'{s}  <geom name="{link}_collision{i or ""}" class="collision" '
                   f'pos="{vec(*(a + b / 1e3 for a, b in zip(o, bc)))}" size="{vec(*(b / 2e3 for b in bs))}"/>')
    if link == "carriage":
        out.append(f'{s}  <site name="tip" pos="{vec(*rel(TIP, link))}" size="0.003" rgba="1 0 0 1"/>')
    for v in JOINTS.values():
        if v[1] == link:
            out += body(v[2], d + 1)
    return out + [f'{s}</body>']
x += body("link1", 3) + ['    </body>', '  </worldbody>', '  <actuator>']
for n, j in JOINTS.items():
    lo, hi, eff, _, kp = j[5:]
    x.append(f'    <position name="{n}" joint="{n}" kp="{f(kp)}" ctrllimited="true" ctrlrange="{f(lo)} {f(hi)}" '
             f'forcelimited="true" forcerange="{f(-eff)} {f(eff)}"/>')
x += ['  </actuator>', '</mujoco>', '']
(HERE / "arm.xml").write_text("\n".join(x))
for n, p in cad.items():
    print(n, f'{p["m"]*1e3:.4f} g', p["c"], p["I"])
