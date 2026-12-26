"""Pencil-and-paper check: slice a STEP wing and treat it as a tapering beam.

    python beam.py wing.step

Uses OpenCASCADE through cadquery-ocp, not the Gmsh and CalculiX path. At each
station it measures the section's area and second moment of area, then sums
bending moment, curvature and slope along the half span (Euler-Bernoulli, no
shear, no clamp effects). Stress is moment x distance / second moment.
"""
import json
import sys
from pathlib import Path

import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepGProp import BRepGProp
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.STEPControl import STEPControl_Reader

case = json.loads((Path(__file__).resolve().parent / "case.json").read_text())
E, load, lim = case["material"]["youngs_modulus_MPa"], case["load"], case["limits"]
F = load["aircraft_mass_kg"] * load["load_factor"] * 9.80665 / 2


def box(shape):
    b = Bnd_Box(); BRepBndLib.AddOptimal_s(shape, b, False, False)
    lo, hi = b.CornerMin(), b.CornerMax()
    return np.array([[lo.X(), lo.Y(), lo.Z()], [hi.X(), hi.Y(), hi.Z()]])


for path in sys.argv[1:]:
    r = STEPControl_Reader(); r.ReadFile(path); r.TransferRoots(); wing = r.OneShape()
    span = float(np.ptp(box(wing)[:, 1])); half = span / 2
    y = half * (np.arange(40) + 0.5) / 40; dy = half / 40
    chord, inertia, reach = [], [], []
    for s in y:
        plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, float(s), 0), gp_Dir(0, 1, 0)), -2e3, 2e3, -2e3, 2e3).Face()
        cut = BRepAlgoAPI_Common(wing, plane).Shape()
        g = GProp_GProps(); BRepGProp.SurfaceProperties_s(cut, g)
        b, zc = box(cut), g.CentreOfMass().Z()
        # About the centroid. The slice is flat, so the x term is the integral of z squared.
        m = g.MatrixOfInertia()
        chord.append(b[1, 0] - b[0, 0]); reach.append(max(b[1, 2] - zc, zc - b[0, 2]))
        inertia.append(m.Value(1, 1))
    chord, inertia, reach = map(np.array, (chord, inertia, reach))
    q = F * chord / (chord.sum() * dy)                     # N per mm of span
    moment = np.array([(q[i:] * (y[i:] - s) * dy).sum() for i, s in enumerate(y)])
    slope = np.cumsum(moment / (E * inertia)) * dy
    tip = float((slope * dy).sum() - slope[-1] * dy / 2)
    root = float((q * y * dy).sum())
    stress = max(root * reach[0] / inertia[0], float((moment * reach / inertia).max()))
    print(json.dumps({"file": Path(path).name, "span_mm": round(span, 3), "root_moment_Nmm": round(root, 1),
                      "root_I_mm4": round(float(inertia[0]), 1), "bending_stress_MPa": round(float(stress), 2),
                      "tip_deflection_mm": round(tip, 2), "tip_limit_mm": span / lim["span_over_tip_deflection"]}))
