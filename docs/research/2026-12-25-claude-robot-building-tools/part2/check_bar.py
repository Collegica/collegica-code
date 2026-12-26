"""Mark a light bar: does it fit, does it hold, what does it weigh? The assistants never see this file.
Usage: python check_bar.py bar.step [mesh_mm]     Gmsh meshes the STEP, CalculiX solves it, trimesh measures walls."""
import json, math, os, subprocess, sys, tempfile
from pathlib import Path
import build123d as bd, gmsh, numpy as np, trimesh
E, NU, YIELD, RHO = 2346.5, .35, 49.5, 1.24e-3          # MPa, -, MPa, g/mm3
LIM_S, LIM_U, WALL = YIELD/2, 2.0, 1.2
BOX = np.array([[-13, -13, 0], [113, 13, 12]], float)

def shape(step):
    s = bd.import_step(str(step)); sol = s.solids(); r = dict(solids=len(sol))
    if len(sol) != 1: return dict(r, fits=False), None
    b = sol[0].bounding_box(); lo, hi = np.array(tuple(b.min)), np.array(tuple(b.max)); r["inside_box"] = bool((lo >= BOX[0]-.05).all() and (hi <= BOX[1]+.05).all())
    def full(tool, want): x = sol[0] & tool; return abs(sum(k.volume for k in x.solids()) if x else 0) / want
    cyl = lambda d: bd.Pos(0, 0, 6)*bd.Cylinder(d/2, 12); sq = lambda w: bd.Pos(100, 0, 6)*bd.Box(w, w, 12)
    r["elbow_hole_open"] = full(cyl(7.9), cyl(7.9).volume) < .001; r["elbow_ring_solid"] = full(cyl(20) - cyl(8.1), (cyl(20) - cyl(8.1)).volume) > .99
    r["guide_hole_open"] = full(sq(6.5), sq(6.5).volume) < .001; r["guide_wall_solid"] = full(sq(12.6) - sq(6.7), (sq(12.6) - sq(6.7)).volume) > .99
    r["mass_g"] = sol[0].volume*RHO
    with tempfile.TemporaryDirectory() as t:
        bd.export_stl(sol[0], f"{t}/a.stl", tolerance=.02, angular_tolerance=.2); m = trimesh.load(f"{t}/a.stl")
    r["mesh_mass_g"] = float(m.volume*RHO); np.random.seed(0); p, f = trimesh.sample.sample_surface(m, 6000, seed=0); n = -m.face_normals[f]
    loc, ray, _ = m.ray.intersects_location(p + n*.01, n, multiple_hits=False); th = np.full(len(p), np.inf); th[ray] = np.linalg.norm(loc - p[ray], axis=1)
    r["thin_area_percent"] = round(float((th < WALL - .05).mean()*100), 2); r["walls_ok"] = r["thin_area_percent"] <= 1.0
    r["fits"] = all(v for k, v in r.items() if k in ("inside_box", "elbow_hole_open", "elbow_ring_solid", "guide_hole_open", "guide_wall_solid", "walls_ok")); return r, sol[0]

def solve(step, size=1.6):
    with tempfile.TemporaryDirectory() as t:
        gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0); gmsh.model.occ.importShapes(str(step)); gmsh.model.occ.synchronize()
        for k, v in {"Mesh.MeshSizeMax": size, "Mesh.MeshSizeMin": .4, "Mesh.MeshSizeFromCurvature": 12, "Mesh.ElementOrder": 2, "Mesh.HighOrderOptimize": 2, "Mesh.Algorithm3D": 10, "General.NumThreads": 2}.items(): gmsh.option.setNumber(k, v)
        gmsh.model.mesh.generate(3); tags, xyz, _ = gmsh.model.mesh.getNodes(); xyz = xyz.reshape(-1, 3); et, eid, en = gmsh.model.mesh.getElements(3); en = en[0].reshape(-1, 10)
        idx = {int(k): i for i, k in enumerate(tags)}
        def on(test):      # surface triangles whose three corners satisfy test, with lumped area per node
            a = {}
            for ty, _, nn in zip(*gmsh.model.mesh.getElements(2)):
                if ty != 9: continue
                for q in nn.reshape(-1, 6):
                    c = xyz[[idx[int(k)] for k in q[:3]]]
                    if test(c).all():
                        s = np.linalg.norm(np.cross(c[1]-c[0], c[2]-c[0]))/2
                        for k in q[3:]: a[int(k)] = a.get(int(k), 0) + s/3
                        for k in q[:3]: a.setdefault(int(k), 0)
            return a
        hold = on(lambda c: abs(np.hypot(c[:, 0], c[:, 1]) - 4) < .06)
        side = lambda y: on(lambda c: (abs(c[:, 1] - y) < .02) & (abs(c[:, 0] - 100) < 3.35))
        left, right = side(3.3), side(-3.3); gmsh.finalize()
        if not (hold and left and right): return dict(error="a held or loaded face is missing")
        order = [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]; L = ["*NODE,NSET=ALL"] + [f"{int(k)},{x:.8g},{y:.8g},{z:.8g}" for k, (x, y, z) in zip(tags, xyz)] + ["*ELEMENT,TYPE=C3D10,ELSET=E"]
        L += [f"{int(i)}," + ",".join(str(int(q[j])) for j in order) for i, q in zip(eid[0], en)]
        L += ["*NSET,NSET=HOLD"] + [f"{k}," for k in hold] + ["*MATERIAL,NAME=PLA", "*ELASTIC", f"{E},{NU}", "*SOLID SECTION,ELSET=E,MATERIAL=PLA", "*STEP", "*STATIC", "*BOUNDARY", "HOLD,1,3", "*CLOAD"]
        for a, F in ((left, -60.), (right, 30.)): A = sum(a.values()); L += [f"{k},3,{F*s/A:.8g}" for k, s in a.items() if s]
        L += ["*NODE FILE", "U", "*EL FILE", "S", "*END STEP"]; (Path(t)/"j.inp").write_text("\n".join(L) + "\n")
        o = subprocess.run([os.environ.get("CCX", "ccx"), "-i", "j"], cwd=t, capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "OMP_NUM_THREADS": "2"}, timeout=500); frd = Path(t)/"j.frd"
        U, S, mode = {}, {}, None
        for l in frd.read_text().splitlines():
            if l.startswith(" -4"): mode = l.split()[1]
            elif l.startswith(" -1") and mode in ("DISP", "STRESS"):
                v = [float(l[13+12*j:25+12*j]) for j in range(3 if mode == "DISP" else 6)]; (U if mode == "DISP" else S)[int(l[3:13])] = v
            elif l.startswith(" -3"): mode = None
        u = max(np.linalg.norm(v) for v in U.values())
        worst, at = 0, None
        for k, (a, b, c, d, e, f) in S.items():
            x, y, z = xyz[idx[k]]
            if abs(np.hypot(x, y) - 4) < 1.0 or (abs(x - 100) < 4.3 and abs(y) < 4.3): continue
            vm = math.sqrt(.5*((a-b)**2 + (b-c)**2 + (c-a)**2) + 3*(d*d + e*e + f*f))
            if vm > worst: worst, at = vm, [round(float(q), 1) for q in (x, y, z)]
        return dict(stress_MPa=worst, at=at, moves_mm=u, elements=len(en))

def mark(step, size=1.6):
    r, s = shape(step)
    if s is None: return dict(r, holds=False, passed=False)
    try: r.update(solve(step, size))
    except Exception as e: r["error"] = f"{type(e).__name__}: {e}"
    r["holds"] = "error" not in r and r["stress_MPa"] <= LIM_S and r["moves_mm"] <= LIM_U; r["passed"] = r["fits"] and r["holds"]; return {k: bool(v) if isinstance(v, np.bool_) else v for k, v in r.items()}
if __name__ == "__main__": print(json.dumps(mark(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 1.6), indent=1))
