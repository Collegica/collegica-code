# Protocol, frozen before the first walking run

Question: are the published Roboto Origin files enough for someone without the
robot to make the simulated humanoid stand and walk in plain CPU MuJoCo?

This file and the runner were committed before any policy was run in the
simulation (`checks.py` only asks it for two outputs). Thresholds come from the article plan of 13 December 2026. Where
the plan left a choice open, the choice is written here.

## Fixed settings

- Model `rpo_description/mjcf/rpo.xml` at `9634c8b`. Policy `policy.onnx` and
  `default.yaml` from `roboparty_inference` at `49c7872`.
- Gains, default pose, joint mapping, action scale, history length and command
  limits are read from `default.yaml`, not retyped.
- Physics step 0.005 s. The policy acts every 4th step (50 Hz). The torque loop
  runs every physics step: `kp (target - q) - kd dq`, clipped.
- Torque limits are the URDF `effort` values: 27 N·m at the ankles. The MJCF
  allows 54 there; a 54 run is a labelled comparison only.
- Floor friction, contacts and solver are the published file's own.
- Observations use the simulator's true state, with no added noise or delay.
  The training configuration adds noise, random pushes, an actuator delay and
  a torque-speed limit. None is reproduced in the main runs.

## Runs

Start: default pose, base at the published height of 0.75 m, all at rest.
Run 0 is exactly that. MuJoCo is deterministic, so ten identical runs would be
one run repeated. Runs 1 to 9 add a random start drawn with
`numpy.random.default_rng(run)`: every joint offset by up to ±0.05 rad, base
velocity up to ±0.1 m/s in x and y, heading anywhere. These are inside the
ranges the training code uses for resets (±0.15 rad, ±0.5 m/s).

| Test | Command after 2 s at zero | Length |
|---|---|---|
| Stand | (0, 0, 0) | 30 s from the start |
| Walk, then stop | (0.5, 0, 0) for 20 s, then (0, 0, 0) for 10 s | 32 s |
| Turn | (0, 0, 0.5) for 10 s | 12 s |

Each test gets runs 0 to 9. For stand and turn, run 0 decides the verdict and
the other nine are reported.

## Definitions

- **Fallen:** at any policy step the base is below 0.5 m or body-frame gravity
  z is above -0.7.
- **Forward distance / sideways drift:** base displacement over the 20 s walk
  window, along / across the heading at the start of that window.
- **Forward speed:** mean over the window of base velocity along the robot's
  current heading.
- **Turn:** unwrapped change of heading over the 10 s window.

## Pass marks

- **Load:** the model and `policy.onnx` load.
- **Mapping:** checks 1, 2, 3, 4 and 6 in `checks.py` pass (they were run while the runner was being written). Check 5 (standing on
  the joint gains alone for 5 s) is recorded, not scored. If any scored check
  fails, the runner is fixed before the policy is judged.
- **Stand:** not fallen for 30 s.
- **Walk:** at least 8 of 10 runs are not fallen in the window and go at least
  5 m forward.
- **Speed:** at least 8 of 10 runs average 0.35 to 0.65 m/s.
- **Drift:** at least 8 of 10 runs drift less than 1 m sideways.
- **Turn:** heading changes in the commanded (positive) direction; not fallen.
- **Stop:** not fallen for the 10 s after the command returns to zero, in at
  least 8 of 10 runs.

Everything is reported as measured, failures included.

## Labelled extras, not part of the verdict

- The same walk with the 54 N·m ankle limit.
- The same walk with `policy_amp.onnx` (3 frames, grouped by field).
- A harder walk: training-range starts and training-range observation noise.
