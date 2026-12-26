The four STEP files in the folder parts/ are the plastic parts of a small robot arm (millimetres). Write its description twice: arm.urdf and arm.xml (MuJoCo's MJCF). Both must match the CAD.

The arm lies flat like a SCARA: two bars swing about upright axes, then a carriage slides up and down with two fingers on it. X points ahead, Y left, Z up, and Z = 0 is the table. With every joint at zero the arm points straight along X:

- link1.step: the part's origin is on the shoulder axis, at mid-thickness. It sits at (0, 0, 136).
- link2.step: the part's origin is the middle of the bar, not a joint. It sits at (170, 0, 150). The elbow axis is at X 120.
- carriage.step: sits at (220, 0, 112).
- finger.step: used twice, at (220, 23, 105) for finger_left and (220, -23, 105) for finger_right.

Joints:
- shoulder: upright axis at X 0, Y 0. Turns left for positive. -120 to 120 degrees. Moves link1.
- elbow: upright axis at X 120, Y 0. Turns left for positive. -150 to 150 degrees. Moves link2.
- lift: straight up is positive. -55 to 0 mm. Moves carriage.
- grip_left and grip_right: each moves its finger towards the other. 0 to 14 mm.

Use exactly these names for links and joints, plus a fixed base called base_link. The tool point, called tip, is midway between the ends of the fingers: at (220, 0, 59) with every joint at zero, moving with the carriage. Make it a link called tip in the URDF and a site called tip in the MJCF.

All parts are solid PLA, 1240 kg per cubic metre. Take mass, balance point and inertia from the CAD. Show each part with a mesh made from its STEP file. In the MJCF give each of the five joints one position motor with the joint's own name, strong enough that each joint settles where it is told, with gravity on.
