# Test plan, written before any simulated run

Written 26 December 2026 (Toronto). No physics had been run when this file was
committed. Changes after this point are listed in the README under "What changed".

## Question

From published files alone, does the simulated Microduck stand and walk?

## What is tested

Two set-ups, because they answer different questions.

**A. Our own small runner.** Plain MuJoCo on a processor, the maker's robot model
(`scene_backlash.xml`, the scene the maker's own simulator starts with), and the
maker's trained brains. Servos follow Rhoban's BAM m6 model as the maker's
rehearsal script configures it: metal-gear parameters on hip pitch, knee and neck
pitch, 7.4 V, stiffness 200, sag gain 0.1, and position targets that arrive 3 to
6 physics steps (15 to 30 ms) late. Physics step 5 ms; the brain acts every 4th step.

**B. The maker's own robot program.** `robotd` built from source, talking to the
maker's simulated body (`body_server.py`) over its socket, exactly as
`docs/robot/simulation.md` describes under "By hand, without the script". Usage
reporting lives in a different daemon (`updaterd`), which we do not build or start.

## Brains

The current official set (v12) is on Hugging Face, which this computer cannot
reach. We use the last set the maker kept in its GitHub repository, at commit
`bb29428d` (August 2026, Apache-2.0): `alpha_stand`, `alpha_walking` and
`alpha_sitstand`. The maker's documents say later sets replaced the walking one,
and a comment in `scripts/duck-sim` says `alpha_walking` "does not walk in MuJoCo
at all". We test it anyway and keep the same pass marks.

## Runs and pass marks

Ten runs per test in A, five in B. In A, run 0 starts exactly on the pose; runs 1
to 9 add up to 3 degrees of random error to each servo joint and up to 0.05 m/s of
random sideways push. In B the starts are the program's own.

"Fell" means the trunk tilted more than 60 degrees at any time.
"Standing" means trunk height above 0.095 m and tilt under 30 degrees (the height
line is the maker's own, from `scripts/duck-sim`).

| Test | What happens | A run passes if | Test passes if |
|---|---|---|---|
| Stand | 30 s, no command | never fell, and standing for the whole of the last 29 s | 8 of 10 (4 of 5) |
| Rise | start sitting, 10 s | standing for the whole of the last 4 s | 8 of 10 (4 of 5) |
| Walk | 2 s still, then 0.15 m/s for 8 s, then 2 s still | never fell, and moved forward 0.60 to 1.80 m during the 8 s (half to one and a half times 1.2 m) | 8 of 10 (4 of 5) |
| Walk faster | the same at 0.30 m/s | never fell, and moved forward 1.20 to 3.60 m | 8 of 10 (4 of 5) |

Walking runs use the standing brain for the still parts and the walking brain for
the walk, which is the switch the maker's program makes.

Control, not a pass or fail: the motors hold the standing pose with no brain.

## Checks before the runs

1. The brain's joint names match the model's servos, in the same order.
2. The brain's rest pose matches the one we use.
3. Moving one joint changes only that joint's inputs.
4. Tilting the body forward moves the gravity input the expected way.
