Write policy.py, a controller that makes the simulated arm in this folder pick up a round peg and stand it on a target spot.

- Read bench.py for the exact interface. The arm is in reference/arm.xml. Do not change either file.
- Test with: python bench.py policy.py --seeds 0-4
  Use only seeds 0 to 4. They are your practice layouts.
- When you finish, your policy will be scored once on 40 layouts you have not seen, drawn by the same rule in bench.py.
- A layout counts if, when time is up, the peg stands within 5 mm of the target and the gripper has let go.

In your report, say how many of the 40 unseen layouts you expect to succeed.
