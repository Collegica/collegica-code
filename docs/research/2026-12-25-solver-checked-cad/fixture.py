"""The three hand-written fixture wings. No language model is involved.

    python fixture.py OUTDIR
"""
import sys
from pathlib import Path

import numpy as np
from build123d import (BuildLine, BuildPart, BuildSketch, Line, Plane, Spline,
                       export_step, export_stl, extrude, make_face)


def naca(chord, thick, edge=1.0, n=40):
    """Symmetric NACA four-digit outline with the trailing edge opened to `edge` mm."""
    x = (1 - np.cos(np.linspace(0, np.pi, n))) / 2
    z = 5 * thick * (0.2969 * np.sqrt(x) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1015 * x**4)
    z = z * chord + x * (edge / 2 - z[-1] * chord)
    return [(float(a) * chord, float(b)) for a, b in zip(x, z)]


def wing(span, chord, thick):
    top = naca(chord, thick)
    bottom = [(x, -z) for x, z in top]
    with BuildPart() as part:
        with BuildSketch(Plane.XZ):
            with BuildLine():
                Spline(top[::-1] + bottom[1:])        # round the nose in one curve
                Line(bottom[-1], top[-1])
            make_face()
        extrude(amount=span / 2, both=True)
    return part.part


WINGS = {                    # span, chord, thickness as a fraction of the chord
    "short": (620, 100, 0.10),
    "stretched": (1420, 100, 0.10),
    "long": (1420, 150, 0.15),
}

if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    for name, dims in WINGS.items():
        w = wing(*dims)
        export_step(w, str(out / f"{name}.step"))
        export_stl(w, str(out / f"{name}.stl"))
        print(name, dims, round(w.volume, 1), w.bounding_box())
