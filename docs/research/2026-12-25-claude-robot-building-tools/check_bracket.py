"""Measure a servo-horn bracket STEP file against the drawing. Usage: python check_bracket.py part.step [part.stl] [--shaft 8 --thick 4]
Every size and hole position must be within 0.1 mm. Reads the exported file, never the script that made it."""
import argparse, json, math
import numpy as np, build123d as bd, trimesh
TOL = 0.1

def wanted(shaft=8.0, thick=4.0):
    h = [((0, 0), shaft)] + [((8*math.cos(math.radians(a)), 8*math.sin(math.radians(a))), 2.2) for a in (45, 135, 225, 315)]
    h += [((30, 0), 3.2), ((42, 0), 3.2)]
    vol = (60*24 - (4 - math.pi)*16 - sum(math.pi*d*d/4 for _, d in h)) * thick
    return h, vol

def check(step, stl=None, shaft=8.0, thick=4.0):
    holes, vol = wanted(shaft, thick); r = {}
    s = bd.import_step(step); sol = s.solids()
    r["one_valid_solid"] = len(sol) == 1 and bool(sol[0].is_valid)
    if not sol: return dict(r, passed=False)
    b = sol[0].bounding_box(); got = [*tuple(b.min), *tuple(b.max)]
    r["outline"] = np.allclose(got, [-12, -12, 0, 48, 12, thick], atol=TOL); r["box"] = [round(x, 3) for x in got]
    cyl = {}
    for f in sol[0].faces():
        if f.geom_type != bd.GeomType.CYLINDER: continue
        ax = f.axis_of_rotation; rad = f.radius
        if abs(abs(ax.direction.Z) - 1) > 1e-6: continue
        k = (round(ax.position.X, 2), round(ax.position.Y, 2), round(2*rad, 3)); bb = f.bounding_box()
        c = cyl.setdefault(k, [0.0, 1e9, -1e9]); c[0] += f.area/(rad*(bb.max.Z-bb.min.Z)); c[1] = min(c[1], bb.min.Z); c[2] = max(c[2], bb.max.Z)
    full = {k: v for k, v in cyl.items() if v[0] > 2*math.pi - .01}
    r["hole_count"] = len(full) == 7; r["holes_found"] = sorted(full)
    miss = []
    for (x, y), d in holes:
        if not any(math.hypot(k[0]-x, k[1]-y) <= TOL and abs(k[2]-d) <= TOL and v[2]-v[1] >= thick-TOL for k, v in full.items()):
            miss.append([round(x, 2), round(y, 2), d])
    r["holes_right"] = not miss; r["holes_missed"] = miss
    r["corners"] = sum(abs(k[2]-8) < 2*TOL and abs(v[0]-math.pi/2) < .01 for k, v in cyl.items()) == 4
    r["volume_mm3"] = round(sol[0].volume, 2); r["volume"] = abs(sol[0].volume/vol - 1) < .005
    keys = ["one_valid_solid", "outline", "hole_count", "holes_right", "corners", "volume"]
    if stl:
        m = trimesh.load(stl); r["stl_watertight"] = bool(m.is_watertight)
        r["stl_agrees"] = bool(np.allclose(m.bounds.ravel(), got, atol=TOL) and abs(m.volume/vol - 1) < .01); keys += ["stl_watertight", "stl_agrees"]
    r["passed"] = all(bool(r[k]) for k in keys); return r

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("step"); a.add_argument("stl", nargs="?"); a.add_argument("--shaft", type=float, default=8); a.add_argument("--thick", type=float, default=4)
    a = a.parse_args(); print(json.dumps(check(a.step, a.stl, a.shaft, a.thick), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
