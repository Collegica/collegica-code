"""Score a robot description against the CAD it should match.
Usage: python check_description.py arm.urdf arm.xml PARTS_DIR
The URDF is read by a small parser of our own, the MJCF by MuJoCo. Both are compared with truth.json."""
import json, math, sys, xml.etree.ElementTree as ET
from pathlib import Path
import mujoco, numpy as np, trimesh
MASS, COM, INERTIA, BOX, FK = .01, .0005, .02, .0005, .001     # 1 %, 0.5 mm, 2 %, 0.5 mm, 1 mm
POSES = [dict(shoulder=.5, elbow=.8, lift=-.02), dict(shoulder=-1.2, elbow=2.0, lift=-.055), dict(shoulder=2.0, elbow=-1.5, lift=0.)]

def tip_by_hand(q):
    a, b = q["shoulder"], q["shoulder"] + q["elbow"]
    return np.array([.12*math.cos(a) + .10*math.cos(b), .12*math.sin(a) + .10*math.sin(b), .059 + q["lift"]])

def rpy(v):
    r, p, y = v; c, s = math.cos, math.sin
    return (np.array([[c(y),-s(y),0],[s(y),c(y),0],[0,0,1]]) @ np.array([[c(p),0,s(p)],[0,1,0],[-s(p),0,c(p)]]) @ np.array([[1,0,0],[0,c(r),-s(r)],[0,s(r),c(r)]]))
def vec(e, k, d="0 0 0"): return np.array([float(x) for x in (e.get(k, d) if e is not None else d).split()])
def T(e):
    m = np.eye(4); m[:3, :3] = rpy(vec(e, "rpy")); m[:3, 3] = vec(e, "xyz"); return m
def about(axis, a):
    x = np.asarray(axis, float); K = np.array([[0,-x[2],x[1]],[x[2],0,-x[0]],[-x[1],x[0],0]]); m = np.eye(4)
    m[:3, :3] = np.eye(3) + math.sin(a)*K + (1-math.cos(a))*K@K; return m

class Urdf:
    def __init__(s, path):
        s.dir = Path(path).parent; r = ET.parse(path).getroot()
        s.links = {l.get("name"): l for l in r.findall("link")}; s.joints = {j.get("name"): j for j in r.findall("joint")}
    def frames(s, q={}):
        kids = {j.find("child").get("link") for j in s.joints.values()}; root = next(l for l in s.links if l not in kids)
        out = {root: np.eye(4)}
        while True:
            new = False
            for n, j in s.joints.items():
                p, c = j.find("parent").get("link"), j.find("child").get("link")
                if p in out and c not in out:
                    m = out[p] @ T(j.find("origin")); ax = vec(j.find("axis"), "xyz", "1 0 0")
                    if j.get("type") in ("revolute", "continuous"): m = m @ about(ax, q.get(n, 0))
                    elif j.get("type") == "prismatic": t = np.eye(4); t[:3, 3] = ax*q.get(n, 0); m = m @ t
                    out[c] = m; new = True
            if not new: return out
    def joint(s, n):
        j = s.joints[n]; l = j.find("limit"); f = s.frames()[j.find("child").get("link")]
        return dict(type={"revolute": "hinge", "prismatic": "slide"}.get(j.get("type"), j.get("type")),
                    axis=f[:3, :3] @ vec(j.find("axis"), "xyz", "1 0 0"), range=[float(l.get("lower", 0)), float(l.get("upper", 0))])
    def link(s, n):
        f = s.frames()[n]; i = s.links[n].find("inertial"); o = f @ T(i.find("origin")); t = i.find("inertia")
        g = lambda k: float(t.get(k, 0)); I = np.array([[g("ixx"),g("ixy"),g("ixz")],[g("ixy"),g("iyy"),g("iyz")],[g("ixz"),g("iyz"),g("izz")]])
        return float(i.find("mass").get("value")), o[:3, 3], o[:3, :3] @ I @ o[:3, :3].T
    def box(s, n):
        f = s.frames()[n]; pts = []
        for v in s.links[n].findall("visual"):
            g = v.find("geometry")[0]; m = f @ T(v.find("origin"))
            if g.tag == "mesh":
                name = g.get("filename").split("://")[-1]; p = next((x for x in (s.dir/name, s.dir/Path(name).name) if x.exists()), None) or next(s.dir.rglob(Path(name).name))
                w = trimesh.load(p, force="mesh").vertices * vec(g, "scale", "1 1 1")
            elif g.tag == "box": h = vec(g, "size")/2; w = np.array([[a, b, c] for a in (-h[0], h[0]) for b in (-h[1], h[1]) for c in (-h[2], h[2])])
            else: continue
            pts.append((m[:3, :3] @ w.T).T + m[:3, 3])
        return np.array([np.vstack(pts).min(0), np.vstack(pts).max(0)])

class Mjcf:
    def __init__(s, path):
        s.m = mujoco.MjModel.from_xml_path(str(path)); s.d = mujoco.MjData(s.m); mujoco.mj_forward(s.m, s.d)
    def tip(s, q):
        d = mujoco.MjData(s.m)
        for k, v in q.items(): d.joint(k).qpos[0] = v
        mujoco.mj_forward(s.m, d); return d.site("tip").xpos.copy()
    def joint(s, n):
        j = s.m.joint(n); return dict(type={2: "slide", 3: "hinge"}.get(int(j.type[0]), "?"), axis=s.d.joint(n).xaxis.copy(), range=j.range.tolist())
    def link(s, n):
        b = s.m.body(n); R = s.d.body(n).ximat.reshape(3, 3); return float(b.mass[0]), s.d.body(n).xipos.copy(), R @ np.diag(b.inertia) @ R.T
    def box(s, n):
        pts = []; b = s.m.body(n).id
        for g in np.where(s.m.geom_bodyid == b)[0]:
            R, p = s.d.geom_xmat[g].reshape(3, 3), s.d.geom_xpos[g]
            if s.m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
                k = s.m.geom_dataid[g]; a = s.m.mesh_vertadr[k]; w = s.m.mesh_vert[a:a + s.m.mesh_vertnum[k]]
            elif s.m.geom_type[g] == mujoco.mjtGeom.mjGEOM_BOX:
                h = s.m.geom_size[g]; w = np.array([[x, y, z] for x in (-h[0], h[0]) for y in (-h[1], h[1]) for z in (-h[2], h[2])])
            else: continue
            pts.append((R @ w.T).T + p)
        return np.array([np.vstack(pts).min(0), np.vstack(pts).max(0)])
    def moves(s):
        """Command each motor once, under gravity, and see where the joint is after 3 s."""
        out = {}
        for name, v in dict(shoulder=.6, elbow=-.9, lift=-.03, grip_left=.01, grip_right=.01).items():
            d = mujoco.MjData(s.m); d.actuator(name).ctrl[0] = v
            while d.time < 3: mujoco.mj_step(s.m, d)
            out[name] = (float(d.joint(name).qpos[0]), abs(d.joint(name).qpos[0] - v) < (.0175 if name in ("shoulder", "elbow") else .002))
        return out

def compare(robot, truth, tip):
    bad = []
    def test(name, fn):
        try:
            why = fn()
            if why: bad.append(f"{name}: {why}")
        except Exception as e: bad.append(f"{name}: {type(e).__name__}: {str(e)[:120]}")
    for n, t in truth["joints"].items():
        def f():
            j = robot.joint(n)
            if j["type"] != t["type"]: return f"type {j['type']}"
            if not np.allclose(j["axis"], t["axis"], atol=1e-3): return f"axis {np.round(j['axis'], 3).tolist()}"
            if not np.allclose(j["range"], t["range"], atol=1e-3 if t["type"] == "hinge" else 1e-4): return f"range {j['range']}"
        test(f"joint {n}", f)
    for n, t in truth["links"].items():
        def g():
            m, c, I = robot.link(n); T0 = np.array(t["inertia_kg_m2"]); w = []
            if abs(m/t["mass_kg"] - 1) > MASS: w.append(f"mass {m:.5g} kg, CAD {t['mass_kg']:.5g}")
            if np.abs(c - t["com_m"]).max() > COM: w.append(f"centre of mass off by {np.abs(c - t['com_m']).max()*1000:.2f} mm")
            if np.abs(I - T0).max() > INERTIA*np.abs(T0).max(): w.append(f"inertia off by {np.abs(I - T0).max()/np.abs(T0).max()*100:.3g} %")
            return "; ".join(w)
        test(f"link {n}", g)
        def h():
            e = np.abs(robot.box(n) - t["aabb_m"]).max(); return f"shape off by {e*1000:.2f} mm" if e > BOX else ""
        test(f"shape {n}", h)
    for i, q in enumerate(POSES):
        def k():
            e = np.linalg.norm(tip(q) - tip_by_hand(q)); return f"tip off by {e*1000:.2f} mm" if e > FK else ""
        test(f"pose {i+1}", k)
    return bad

def score(urdf, xml, parts):
    truth = json.loads((Path(parts)/"truth.json").read_text()); r = {}
    if urdf:
        try: mujoco.MjModel.from_xml_path(str(urdf)); r["urdf_loads"] = True
        except Exception as e: r["urdf_loads"] = str(e)[:200]
        u = Urdf(urdf); r["urdf_moving_joints"] = sum(j.get("type") != "fixed" for j in u.joints.values())
        r["urdf_wrong"] = compare(u, truth, lambda q: u.frames(q)["tip"][:3, 3])
    if xml:
        try: x = Mjcf(xml); r["mjcf_loads"] = True
        except Exception as e: return dict(r, mjcf_loads=str(e)[:200], passed=False)
        r["mjcf_moving_joints"] = int(x.m.njnt); r["mjcf_wrong"] = compare(x, truth, x.tip)
        try: r["mjcf_moves"] = x.moves()
        except Exception as e: r["mjcf_moves"] = {"error": (str(e)[:150], False)}
    r["passed"] = all([r.get("urdf_loads", True) is True, r.get("mjcf_loads", True) is True, r.get("urdf_moving_joints", 5) == 5, r.get("mjcf_moving_joints", 5) == 5,
                       not r.get("urdf_wrong"), not r.get("mjcf_wrong"), all(v[1] for v in r.get("mjcf_moves", {}).values())])
    return r

if __name__ == "__main__":
    u, x, p = sys.argv[1:4]; print(json.dumps(score(None if u == "-" else u, None if x == "-" else x, p), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
