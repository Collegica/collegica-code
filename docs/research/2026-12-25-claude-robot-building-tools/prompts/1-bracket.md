Make this 3D-printed bracket. It joins a hobby servo's round horn to a robot arm. All sizes are in millimetres.

- A flat plate, 60 long (X), 24 wide (Y), 4 thick (Z), with its four upright corners rounded to a 4 radius.
- The origin is the centre of the shaft hole, on the underside. The plate runs from X -12 to X 48, Y -12 to Y 12, Z 0 to Z 4.
- One shaft hole, 8 diameter, at the origin.
- Four horn screw holes, 2.2 diameter, on a 16 bolt circle around the shaft hole, at 45, 135, 225 and 315 degrees.
- Two arm screw holes, 3.2 diameter, on the centre line at X 30 and X 42.
- Every hole goes straight through.

Write bracket.py so that this makes both files:
  python bracket.py --out bracket          (writes bracket.step and bracket.stl)
I will want to change the shaft hole and the thickness later, so accept --shaft-diameter and --thickness too.
Run it once with the sizes above and leave bracket.step and bracket.stl in the folder.
