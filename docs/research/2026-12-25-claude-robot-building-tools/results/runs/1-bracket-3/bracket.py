"""Servo-horn to robot-arm bracket. All sizes in millimetres.

    python bracket.py --out bracket                  -> bracket.step, bracket.stl
    python bracket.py --out b --shaft-diameter 9 --thickness 5

Origin: centre of the shaft hole, on the underside of the plate.
"""

import argparse
import math
import sys

from build123d import (
    BuildPart, BuildSketch, Circle, Locations, Mode, PolarLocations,
    RectangleRounded, export_step, export_stl, extrude,
)

X_MIN, X_MAX = -12.0, 48.0
WIDTH = 24.0
CORNER_RADIUS = 4.0
THICKNESS = 4.0

SHAFT_DIAMETER = 8.0
HORN_HOLE_DIAMETER = 2.2
HORN_BOLT_CIRCLE = 16.0
HORN_START_ANGLE = 45.0  # then every 90 degrees
ARM_HOLE_DIAMETER = 3.2
ARM_HOLE_X = (30.0, 42.0)

MIN_WALL = 0.8  # warn below this: about two lines from a 0.4 nozzle


def horn_wall(shaft_diameter):
    """Material left between the shaft hole and each horn screw hole."""
    return (HORN_BOLT_CIRCLE - HORN_HOLE_DIAMETER - shaft_diameter) / 2


def make_bracket(shaft_diameter=SHAFT_DIAMETER, thickness=THICKNESS):
    with BuildPart() as bracket:
        with BuildSketch():
            with Locations(((X_MIN + X_MAX) / 2, 0)):
                RectangleRounded(X_MAX - X_MIN, WIDTH, CORNER_RADIUS)
            Circle(shaft_diameter / 2, mode=Mode.SUBTRACT)
            with PolarLocations(HORN_BOLT_CIRCLE / 2, 4, HORN_START_ANGLE):
                Circle(HORN_HOLE_DIAMETER / 2, mode=Mode.SUBTRACT)
            with Locations(*[(x, 0) for x in ARM_HOLE_X]):
                Circle(ARM_HOLE_DIAMETER / 2, mode=Mode.SUBTRACT)
        extrude(amount=thickness)
    return bracket.part


def positive(text):
    value = float(text)
    if not (math.isfinite(value) and value > 0):
        raise argparse.ArgumentTypeError(f"must be a number above 0, got {text}")
    return value


def main():
    parser = argparse.ArgumentParser(description="Make the servo bracket (mm).")
    parser.add_argument("--out", default="bracket",
                        help="output name without extension (default: %(default)s)")
    parser.add_argument("--shaft-diameter", type=positive, default=SHAFT_DIAMETER,
                        help="shaft hole diameter (default: %(default)s)")
    parser.add_argument("--thickness", type=positive, default=THICKNESS,
                        help="plate thickness (default: %(default)s)")
    args = parser.parse_args()

    wall = horn_wall(args.shaft_diameter)
    if wall <= 0:
        limit = HORN_BOLT_CIRCLE - HORN_HOLE_DIAMETER
        parser.error(f"--shaft-diameter must be under {limit:g}, or the shaft "
                     "hole runs into the horn screw holes")
    if wall < MIN_WALL:
        print(f"warning: only {wall:.2f} mm left between the shaft hole and the "
              "horn screw holes; it may not print well", file=sys.stderr)

    part = make_bracket(args.shaft_diameter, args.thickness)
    step, stl = f"{args.out}.step", f"{args.out}.stl"
    if not export_step(part, step):
        sys.exit(f"could not write {step}")
    if not export_stl(part, stl, tolerance=0.01, angular_tolerance=0.1):
        sys.exit(f"could not write {stl}")
    print(f"wrote {step} and {stl}")


if __name__ == "__main__":
    main()
