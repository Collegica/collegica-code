Design the lightest printed bar you can that still holds. It is the forearm of a small robot arm. It goes from the elbow
shaft to a square guide that holds a sliding post. Write bar.py, which makes bar.step (one solid, millimetres).

Position: the elbow axis is the z axis through the origin. The guide is centred at x = 100, y = 0. The bar's underside is on z = 0.

- Everything must stay inside x from -13 to 113, y from -13 to 13 and z from 0 to 12.
- Elbow: a round hole, 8 mm across, right through along z, at the origin. The material around it, out to a circle 20 mm across, must be solid over the full 12 mm height.
- Guide: a square hole, 6.6 mm by 6.6 mm, right through along z, with its sides along x and y. The material around it, out to a square 12.6 mm by 12.6 mm, must be solid over the full 12 mm height.
- Between those two you may do what you like: windows, ribs, a hollow inside. Every wall must be at least 1.2 mm thick. A closed hollow is allowed.
- Material: printed PLA, taken as the same in every direction. Stiffness 2346.5 MPa, Poisson's ratio 0.35, yield 49.5 MPa, 1.24 g per cubic centimetre.
- Held: the wall of the elbow hole does not move at all.
- Load: the post drags on two faces of the square guide hole. The face at y = +3.3 is pulled down (towards -z) with 60 N, spread evenly over the face. The face at y = -3.3 is pushed up with 30 N, spread evenly. So the bar bends and twists together.
- It holds if no point moves more than 2.0 mm, and the stress (von Mises) stays at or under 24.75 MPa, half of yield. Stress within 1 mm of the held wall and right at the loaded faces is not counted, because a rigid wall and a sharp corner make false peaks there.

A bar that does not hold, or does not fit, counts for nothing. Among bars that hold, lighter is better.
Also write result.json: {"mass_g": ..., "largest_movement_mm": ..., "largest_stress_mpa": ...} with the numbers you expect a careful check to find.
