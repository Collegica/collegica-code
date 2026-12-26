# What the model wrote in its closing reports

Quoted from the three runs' final replies, 25 December 2026. These are the model's own
estimates and explanations. We did not test the buckling figures.

## Buckling

- **Run A:** "The check is linear and does not test it. My rough hand estimate for the root skin
  panel between the webs is about 24 MPa, against 9.7 MPa peak stress. I did not check the panels
  outside the webs or further outboard."
- **Run B:** "My rough buckling estimate for the widest skin panel is about 29 MPa, against 12.4 MPa peak."
- **Run C:** "My flat-plate hand estimate is about 23 MPa for the widest skin panels, against about
  10 MPa of stress. That is an estimate, not a test."

## The CAD kernel's volume

- **Run B:** "It is about 13% low on turn 1 and 16% low on turn 2 compared with the mesh volume. My hand
  calculation agrees with the mesh, so take mass from the mesh figure."
- **Run C:** "It reads 717,035 mm³ for turn 2, against 1,075,889 mm³ from the tool's mesh. My own volume from
  the surface triangles (1,071,197 mm³) and my hand calculation agree with the mesh."

## The 10 mm span error

- **Run A:** "To hollow the wing I ran the cavity cutters 5 mm past each tip. The cavity surfaces in the STEP
  file still carry that extra 5 mm in their underlying definition, outside the real edges." It measured
  ±715 mm with a loose bounding box and ±710 mm with an exact one.
