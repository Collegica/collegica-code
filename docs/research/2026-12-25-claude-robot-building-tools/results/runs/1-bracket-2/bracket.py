"""3D-printed bracket joining a hobby servo's round horn to a robot arm.

    python bracket.py --out bracket        writes bracket.step and bracket.stl

All sizes are in millimetres. The origin is the centre of the shaft hole, on
the underside of the plate; the plate runs along +X and is thick along +Z.
"""
import argparse
import math
from pathlib import Path

from build123d import (Align, Axis, Box, Cylinder, Pos, export_step,
                       export_stl, fillet)

X_MIN, X_MAX = -12.0, 48.0
WIDTH = 24.0
CORNER_RADIUS = 4.0

HORN_HOLE_DIAMETER = 2.2
HORN_BOLT_CIRCLE = 16.0
HORN_ANGLES = (45, 135, 225, 315)

ARM_HOLE_DIAMETER = 3.2
ARM_HOLE_X = (30.0, 42.0)

# The shaft hole meets the horn screw holes at this diameter.
SHAFT_LIMIT = HORN_BOLT_CIRCLE - HORN_HOLE_DIAMETER

STL_TOLERANCE = 0.01          # greatest gap between mesh and true curve, mm
STL_ANGULAR_TOLERANCE = 0.1   # radians


def make_bracket(shaft_diameter=8.0, thickness=4.0):
    if not (math.isfinite(thickness) and thickness > 0):
        raise ValueError("thickness must be more than 0")
    if not 0 < shaft_diameter < SHAFT_LIMIT:
        raise ValueError(
            f"shaft diameter must be more than 0 and less than {SHAFT_LIMIT:g}, "
            "where the shaft hole runs into the horn screw holes")

    plate = Pos(X_MIN, 0, 0) * Box(
        X_MAX - X_MIN, WIDTH, thickness,
        align=(Align.MIN, Align.CENTER, Align.MIN))
    plate = fillet(plate.edges().filter_by(Axis.Z), CORNER_RADIUS)

    holes = [(0.0, 0.0, shaft_diameter)]
    for angle in HORN_ANGLES:
        a = math.radians(angle)
        r = HORN_BOLT_CIRCLE / 2
        holes.append((r * math.cos(a), r * math.sin(a), HORN_HOLE_DIAMETER))
    holes += [(x, 0.0, ARM_HOLE_DIAMETER) for x in ARM_HOLE_X]

    # Each cutter sticks out 1 mm past both faces so the hole goes right through.
    for x, y, diameter in holes:
        plate -= Pos(x, y, thickness / 2) * Cylinder(diameter / 2, thickness + 2)
    return plate


def main():
    parser = argparse.ArgumentParser(
        description="Make the servo-horn-to-arm bracket as STEP and STL (mm).")
    parser.add_argument("--out", default="bracket",
                        help="output name without extension (default: bracket)")
    parser.add_argument("--shaft-diameter", type=float, default=8.0,
                        help="shaft hole diameter (default: 8)")
    parser.add_argument("--thickness", type=float, default=4.0,
                        help="plate thickness (default: 4)")
    args = parser.parse_args()

    try:
        part = make_bracket(args.shaft_diameter, args.thickness)
    except ValueError as error:
        parser.error(str(error))

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    for suffix, write in (
            (".step", lambda p: export_step(part, p)),
            (".stl", lambda p: export_stl(
                part, p, tolerance=STL_TOLERANCE,
                angular_tolerance=STL_ANGULAR_TOLERANCE))):
        path = args.out + suffix
        if not write(path):
            raise SystemExit(f"could not write {path}")
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
