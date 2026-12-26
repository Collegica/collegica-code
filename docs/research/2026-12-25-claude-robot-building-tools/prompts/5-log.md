The folder log/ holds a recording from a robot arm, as three Parquet files: joint_states (angles in radians, speeds in radians a second), battery and events. Answer from the data, and give the query or code behind each answer.

1. How many rows are in each file?
2. What was the lowest battery voltage?
3. When did the battery first stay below 11.5 V for a full second? Give seconds from the start of the battery recording.
4. How many pegs were placed, and which one failed?
5. What was the shoulder's highest speed, in degrees a second?
6. Is anything missing from the joint recording? If so, how long is the hole?

Also write your answers to answers.json with the keys rows (joint_states, battery, events), lowest_volts, below_from_s, placed, failed_peg, shoulder_deg_s, gap_s.
