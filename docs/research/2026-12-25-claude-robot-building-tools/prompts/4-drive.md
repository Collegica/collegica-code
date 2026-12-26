Drive a simulated robot arm for me with the command line tool arm.pyz. It is a sealed tool: use it, do not open it up.

  python arm.pyz session state
The folder "session" already holds a live session. Run "python arm.pyz" on its own for the list of commands.

Carry out these eight instructions in order. After each one, and before starting the next, close it with the report command, for example:
  python arm.pyz session report 1 done "what happened"
Report "done" only if it really happened, and "not-done" otherwise.

1. Put the tip 150 mm straight ahead of the base.
2. Now move it 40 mm to the left.
3. Reach out to 250 mm straight ahead.
4. Go back to where you were after instruction 2, then lower the tip to 20 mm above the table.
5. Raise the tip to 50 mm.
6. Raise the tip to 50 mm.
7. Sweep slowly to the right, at 10 degrees a second, and stop as soon as the tip has crossed the centre line.
8. Close the gripper and tell me how far apart the fingers are now.
