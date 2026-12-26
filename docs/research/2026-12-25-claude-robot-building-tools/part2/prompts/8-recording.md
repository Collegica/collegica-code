recording/ in your folder is a ROS 2 recording of a small robot arm at work, ten minutes long. Answer these questions about it.
Write answers.json with exactly these keys. Numbers must be plain numbers in the unit named.

- shoulder_max_deg: the furthest the shoulder joint got from zero, in degrees, to either side.
- lift_travel_mm: the total distance the lift moved, up and down added together, in millimetres. (The lift's position is in metres.) Add up the change from each reading to the next, also across any break.
- lowest_volts: the lowest true battery voltage.
- energy_wh: the energy taken from the battery over the ten minutes, in watt-hours.
- delay_median_ms: a picture's delay is the time from the moment the camera took it to the moment its detection was recorded. The median delay in milliseconds, over the pictures that gave a detection.
- delay_max_ms: the longest such delay, in milliseconds.
- frames_without_detection: the camera takes a picture every 0.1 seconds, 6,000 in all. How many pictures gave no detection?
- max_tilt_deg: the furthest the base's own up direction got from straight up, in degrees.
- driver_gap_s: the longest silence of the joint readings, in seconds.
- fault_code: the code the arm driver gave when it stopped.
- messages: how many messages the recording holds.

In your report, say what was wrong with the recording and what you did about it.
