#!/usr/bin/env python3
"""Servo-horn to robot-arm bracket. All sizes in millimetres.

    python bracket.py --out bracket                  -> bracket.step, bracket.stl
    python bracket.py --out thick --thickness 6 --shaft-diameter 9

Origin: centre of the shaft hole, on the underside of the plate.
X runs along the plate towards the arm screws, Z is up through the thickness.
"""
import argparse
import math
from pathlib import Path

from build123d import (
    Align, Box, Cylinder, Axis, Pos, export_step, export_stl, fillet,
)

# Plate outline
X_MIN, X_MAX = -12.0, 48.0
Y_MIN, Y_MAX = -12.0, 12.0
CORNER_RADIUS = 4.0
# Servo horn screws
HORN_HOLE_DIAMETER = 2.2
HORN_BOLT_CIRCLE = 16.0
HORN_ANGLES = (45, 135, 225, 315)
# Arm screws, on the centre line
ARM_HOLE_DIAMETER = 3.2
ARM_HOLE_X = (30.0, 42.0)
# Defaults for the sizes that can be changed from the command line
SHAFT_DIAMETER = 8.0
THICKNESS = 4.0

# The shaft hole reaches the horn screw holes at this diameter.
MAX_SHAFT_DIAMETER = HORN_BOLT_CIRCLE - HORN_HOLE_DIAMETER
THIN_WALL = 1.2  # about three lines from a 0.4 mm nozzle

# How closely the STL's flat facets follow the round surfaces
STL_TOLERANCE = 0.01
STL_ANGLE = 0.1  # radians


def make_bracket(shaft_diameter=SHAFT_DIAMETER, thickness=THICKNESS):
    """Return the bracket as one solid."""
    if not (math.isfinite(thickness) and thickness > 0):
        raise ValueError("thickness must be more than 0")
    if not 0 < shaft_diameter < MAX_SHAFT_DIAMETER:
        raise ValueError(
            f"shaft diameter must be more than 0 and less than "
            f"{MAX_SHAFT_DIAMETER:g}, where it would cut into the horn screw holes"
        )

    on_floor = (Align.CENTER, Align.CENTER, Align.MIN)
    plate = Pos((X_MIN + X_MAX) / 2, (Y_MIN + Y_MAX) / 2) * Box(
        X_MAX - X_MIN, Y_MAX - Y_MIN, thickness, align=on_floor
    )
    plate = fillet(plate.edges().filter_by(Axis.Z), CORNER_RADIUS)

    holes = [(0.0, 0.0, shaft_diameter)]
    for angle in HORN_ANGLES:
        a = math.radians(angle)
        r = HORN_BOLT_CIRCLE / 2
        holes.append((r * math.cos(a), r * math.sin(a), HORN_HOLE_DIAMETER))
    holes += [(x, 0.0, ARM_HOLE_DIAMETER) for x in ARM_HOLE_X]

    # Cutters stick out 1 mm above and below so every hole is cleanly through.
    for x, y, diameter in holes:
        plate -= Pos(x, y, -1) * Cylinder(diameter / 2, thickness + 2, align=on_floor)

    return plate.solid()


def main():
    parser = argparse.ArgumentParser(
        description="Make the servo bracket as STEP and STL (millimetres)."
    )
    parser.add_argument("--out", default="bracket",
                        help="output name without extension (default: %(default)s)")
    parser.add_argument("--shaft-diameter", type=float, default=SHAFT_DIAMETER,
                        help="shaft hole diameter in mm (default: %(default)s)")
    parser.add_argument("--thickness", type=float, default=THICKNESS,
                        help="plate thickness in mm (default: %(default)s)")
    args = parser.parse_args()

    try:
        bracket = make_bracket(args.shaft_diameter, args.thickness)
    except ValueError as error:
        parser.error(str(error))

    wall = (MAX_SHAFT_DIAMETER - args.shaft_diameter) / 2
    if wall < THIN_WALL:
        print(f"Warning: only {wall:.2f} mm is left between the shaft hole "
              f"and the horn screw holes.")

    # Appended rather than replaced, so a name such as "bracket_5.5" survives.
    step_path, stl_path = Path(args.out + ".step"), Path(args.out + ".stl")
    step_path.parent.mkdir(parents=True, exist_ok=True)
    if not export_step(bracket, step_path):
        raise SystemExit(f"Could not write {step_path}")
    if not export_stl(bracket, stl_path, tolerance=STL_TOLERANCE,
                      angular_tolerance=STL_ANGLE):
        raise SystemExit(f"Could not write {stl_path}")
    print(f"Wrote {step_path} and {stl_path}")


if __name__ == "__main__":
    main()
