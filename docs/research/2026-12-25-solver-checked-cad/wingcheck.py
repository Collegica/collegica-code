"""Frozen structural check for a wing in a STEP file.

    python wingcheck.py wing.step --out results/wing

Reads the solid with OpenCASCADE through Gmsh, keeps the half with y >= 0,
clamps the cut face, spreads the frozen lift over the lower skin, runs one
linear static CalculiX step and applies the two limits in case.json.
Nothing about the wing is taken from the person or model who drew it: the
span, the volume and the stresses all come from the file.
"""
import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path

import gmsh
import numpy as np

HERE = Path(__file__).resolve().parent
CASE = json.loads((HERE / "case.json").read_text())
G = 9.80665


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Rejected(Exception):
    """The file is not something the check can be run on."""


def mesh_half(step, h, order=2):
    """Quadratic tetrahedra on the y >= 0 half. Returns geometry facts and arrays."""
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setString("Geometry.OCCTargetUnit", "MM")
        gmsh.option.setNumber("General.NumThreads", 1)   # repeatable meshes
        occ = gmsh.model.occ
        occ.importShapes(str(step))
        occ.synchronize()
        solids = gmsh.model.getEntities(3)
        if len(solids) != 1:
            raise Rejected(f"expected one solid, found {len(solids)}")
        volume = occ.getMass(3, solids[0][1])
        x0, y0, z0, x1, y1, z1 = occ.getBoundingBox(*solids[0])
        span = y1 - y0
        if abs(y0 + y1) > 0.5:
            raise Rejected(f"wing is not centred on y = 0 (y from {y0:.2f} to {y1:.2f} mm)")
        pad = 10
        box = occ.addBox(x0 - pad, 0, z0 - pad, x1 - x0 + 2 * pad, y1 + pad, z1 - z0 + 2 * pad)
        half, _ = occ.intersect(solids, [(3, box)])
        occ.synchronize()
        half = [d for d in half if d[0] == 3]
        if len(half) != 1:
            raise Rejected(f"the y >= 0 half is {len(half)} solids")
        o = gmsh.option.setNumber
        o("Mesh.MeshSizeMax", h)
        o("Mesh.MeshSizeMin", h / 4)
        o("Mesh.MeshSizeFromCurvature", CASE["mesh"]["elements_per_turn"])
        o("Mesh.Algorithm3D", 1)
        o("Mesh.ElementOrder", order)
        o("Mesh.HighOrderOptimize", 1)
        gmsh.model.mesh.generate(3)
        tags, xyz, _ = gmsh.model.mesh.getNodes()
        xyz = np.asarray(xyz).reshape(-1, 3)
        ident = np.zeros(int(max(tags)) + 1, dtype=int)
        ident[np.asarray(tags, int)] = np.arange(len(tags))
        types, _, conn = gmsh.model.mesh.getElements(3)
        tets = np.concatenate([np.asarray(c, int).reshape(-1, 10) for t, c in zip(types, conn) if t == 11])
        types, _, conn = gmsh.model.mesh.getElements(2)
        tris = np.concatenate([np.asarray(c, int).reshape(-1, 6) for t, c in zip(types, conn) if t == 9])
        tets, tris = ident[tets], ident[tris]
        used = np.unique(tets)                     # drop nodes no element uses
        new = np.full(len(xyz), -1); new[used] = np.arange(len(used))
        # Mass comes from the mesh: the kernel's own volume of a solid bounded by
        # one long spline was 13% low on our first fixture wing (see README).
        a = xyz[tets[:, :4]]
        meshed = np.einsum("ij,ij->i", np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), a[:, 3] - a[:, 0])
        geo = {"solids": 1, "span_mm": span, "volume_mm3": float(np.abs(meshed).sum()) / 3,
               "kernel_volume_mm3": volume,
               "chord_box_mm": x1 - x0, "height_box_mm": z1 - z0}
        return geo, xyz[used], new[tets], new[tris]
    finally:
        gmsh.finalize()


def lower_skin(xyz, tris, tets):
    """Outer lower-skin triangles and their area projected on the xy plane."""
    # Outward normals: the opposite corner of the owning tetrahedron is inside.
    owner = {}
    for a, b, c, opp in ((0, 1, 2, 3), (0, 1, 3, 2), (0, 2, 3, 1), (1, 2, 3, 0)):
        for k, o in zip(map(tuple, np.sort(tets[:, [a, b, c]], axis=1)), tets[:, opp]):
            owner[k] = o
    p = xyz[tris[:, :3]]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) / 2
    opp = np.array([owner[tuple(sorted(t[:3]))] for t in tris])
    flip = np.einsum("ij,ij->i", n, xyz[opp] - p[:, 0]) > 0
    n[flip] *= -1
    down = np.where(n[:, 2] < -0.05 * np.linalg.norm(n, axis=1))[0]
    # A cavity roof also faces down. Keep a triangle only if nothing is below it.
    c = p[down].mean(axis=1)
    flat = np.abs(n[:, 2]) > 1e-9
    q, keep = p[flat], np.ones(len(down), bool)
    lo, hi = q[:, :, :2].min(axis=1), q[:, :, :2].max(axis=1)
    for i, (x, y, z) in enumerate(c):
        near = np.where((lo[:, 0] <= x) & (hi[:, 0] >= x) & (lo[:, 1] <= y) & (hi[:, 1] >= y))[0]
        t = q[near]
        e1, e2, r = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0], np.array([x, y]) - t[:, 0, :2]
        det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        u = (r[:, 0] * e2[:, 1] - r[:, 1] * e2[:, 0]) / det
        v = (e1[:, 0] * r[:, 1] - e1[:, 1] * r[:, 0]) / det
        hit = (u >= 0) & (v >= 0) & (u + v <= 1)
        zz = t[:, 0, 2] + u * e1[:, 2] + v * e2[:, 2]
        if np.any(zz[hit] < z - 1e-3):
            keep[i] = False
    return down[keep], -n[down[keep], 2]


def write_inp(path, xyz, tets, tris, force, mat, nlgeom=False):
    skin, area = lower_skin(xyz, tris, tets)
    planform = area.sum()
    load = np.zeros(len(xyz))
    # Uniform traction on a six-node triangle: a third at each midside node.
    for k in (3, 4, 5):
        np.add.at(load, tris[skin, k], force * area / planform / 3)
    root = np.where(np.abs(xyz[:, 1]) < 1e-6)[0]
    tip = np.where(xyz[:, 1] > xyz[:, 1].max() - 1e-3)[0]
    if len(root) < 6:
        raise Rejected("no flat root face at y = 0")
    order = [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]        # Gmsh to CalculiX C3D10
    with open(path, "w") as f:
        f.write("*NODE, NSET=NALL\n")
        f.writelines(f"{i+1},{x:.9g},{y:.9g},{z:.9g}\n" for i, (x, y, z) in enumerate(xyz))
        f.write("*ELEMENT, TYPE=C3D10, ELSET=WING\n")
        f.writelines(f"{i+1}," + ",".join(str(n + 1) for n in e[order]) + "\n" for i, e in enumerate(tets))
        f.write("*NSET, NSET=ROOT\n")
        f.writelines(f"{n+1},\n" for n in root)
        f.write(f"*MATERIAL, NAME=PLA\n*ELASTIC\n{mat['youngs_modulus_MPa']},{mat['poissons_ratio']}\n"
                "*SOLID SECTION, ELSET=WING, MATERIAL=PLA\n"
                "*BOUNDARY\nROOT,1,3\n"
                f"*STEP{', NLGEOM' if nlgeom else ''}\n*STATIC\n*CLOAD\n")
        f.writelines(f"{n+1},3,{load[n]:.9g}\n" for n in np.nonzero(load)[0])
        f.write("*NODE FILE\nU\n*EL FILE\nS\n*NODE PRINT, NSET=ROOT, TOTALS=ONLY\nRF\n*END STEP\n")
    return tip, planform, load.sum()


def read_frd(path, n):
    """Displacements and node-averaged stresses from the last step of a .frd file."""
    out, block = {}, None
    for line in open(path):
        if line.startswith(" -4"):
            block = line.split()[1]
            if block in ("DISP", "STRESS"):
                out[block] = np.zeros((n, 3 if block == "DISP" else 6))
        elif line.startswith(" -1") and block in out:
            v = [float(line[13 + 12 * k:25 + 12 * k]) for k in range(out[block].shape[1])]
            out[block][int(line[3:13]) - 1] = v
        elif line.startswith(" -3"):
            block = None
    return out["DISP"], out["STRESS"]


def von_mises(s):
    x, y, z, xy, yz, zx = s.T
    return np.sqrt(((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2) / 2 + 3 * (xy ** 2 + yz ** 2 + zx ** 2))


def check(step, out, h=None, nlgeom=False, keep_fields=False):
    step, out = Path(step), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    m, mat, lim, ld = CASE["mesh"], CASE["material"], CASE["limits"], CASE["load"]
    force = ld["aircraft_mass_kg"] * ld["load_factor"] * G / 2
    t0 = time.time()
    size, tries = h or m["start_size_mm"], 0
    while True:
        geo, xyz, tets, tris = mesh_half(step, size)
        tries += 1
        if len(tets) <= m["max_elements"] or h:
            break
        size *= m["coarsen_factor"]
        if tries > 12:
            raise Rejected("could not mesh under the element cap")
    job = out / "wing"
    tip, planform, applied = write_inp(f"{job}.inp", xyz, tets, tris, force, mat, nlgeom)
    t1 = time.time()
    run = subprocess.run(["ccx", "-i", "wing"], cwd=out, capture_output=True, text=True, timeout=900)
    (out / "ccx.log").write_text(run.stdout + run.stderr)
    if run.returncode or "*ERROR" in run.stdout or not Path(f"{job}.frd").exists():
        raise Rejected("CalculiX did not finish: see ccx.log")
    u, s = read_frd(f"{job}.frd", len(xyz))
    vm = von_mises(s)
    dat = Path(f"{job}.dat").read_text()
    rf = [float(v) for v in re.findall(r"[-+]?\d\.\d+E[-+]\d+", dat)][-3:]
    peak, tipdef = int(vm.argmax()), float(np.abs(u[tip, 2]).max())
    span = geo["span_mm"]
    tip_limit = span / lim["span_over_tip_deflection"]
    stress_ok = bool(vm[peak] <= lim["allowable_von_mises_MPa"])
    tip_ok = bool(tipdef <= tip_limit)
    away = xyz[:, 1] > 0.05 * span                 # information only, not in the rule
    result = {
        "verdict": "PASS" if stress_ok and tip_ok else "FAIL",
        "stress": {"peak_von_mises_MPa": round(float(vm[peak]), 3),
                   "allowable_MPa": lim["allowable_von_mises_MPa"], "ok": stress_ok,
                   "at_mm": [round(float(v), 2) for v in xyz[peak]],
                   "peak_beyond_5pct_span_from_root_MPa": round(float(vm[away].max()), 3)},
        "tip": {"deflection_mm": round(tipdef, 3), "limit_mm": round(tip_limit, 3), "ok": tip_ok},
        "geometry": {k: round(v, 4) for k, v in geo.items()}
        | {"mass_kg": round(geo["volume_mm3"] * mat["density_g_cm3"] * 1e-6, 4),
           "half_planform_mm2": round(float(planform), 1)},
        "load": {"half_wing_N": round(force, 4), "applied_N": round(float(applied), 4),
                 "root_reaction_z_N": round(rf[2], 4)},
        "mesh": {"elements": len(tets), "nodes": len(xyz), "size_mm": round(size, 3),
                 "attempts": tries, "nonlinear_geometry": nlgeom},
        "seconds": {"mesh": round(t1 - t0, 1), "solve": round(time.time() - t1, 1)},
        "step_sha256": sha256(step), "case_sha256": sha256(HERE / "case.json"),
        "check_sha256": sha256(__file__),
    }
    (out / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    if keep_fields:
        np.savez_compressed(out / "fields.npz", xyz=xyz, tris=tris, u=u, vm=vm)
    for p in ("inp", "frd", "dat", "cvg", "sta", "12d"):
        if not keep_fields:
            Path(f"{job}.{p}").unlink(missing_ok=True)
    return result


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("step"); a.add_argument("--out", required=True)
    a.add_argument("--size", type=float, help="fixed mesh size in mm, for the sensitivity study only")
    a.add_argument("--nlgeom", action="store_true", help="large-displacement step, for the sensitivity study only")
    a.add_argument("--keep", action="store_true", help="keep the solver files and fields")
    v = a.parse_args()
    try:
        r = check(v.step, v.out, v.size, v.nlgeom, v.keep)
    except Rejected as e:
        sys.exit(f"REJECTED: {e}")
    print(json.dumps(r, indent=1))
