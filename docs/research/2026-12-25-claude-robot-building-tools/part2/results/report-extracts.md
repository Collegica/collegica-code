# Lines quoted from the assistants' reports

Each run ended with a written report. The reports themselves were not saved as files. These are the lines that the lesson quotes or leans on, copied at the time.

| Run | Line |
|---|---|
| 2 Description, one of three | "The carriage's post is too short for the 55 mm of travel you gave." |
| 3 Pick and place, one of three | "My first version also scored 5/5, but partly by luck." |
| 6-bar-plain-2 | "The two loads together act like 30 N pulling down on a line 9.9 mm to the +y side." |
| 6-bar-t2c-2 | "The uneven drag acts like a single 30 N pull about 10 mm to one side, so an off-centre web lets the bar bend with less twist." |
| 6-bar-plain-1 | "I wrote two separate stress calculations." |
| 6-bar-plain-2 | "I wrote two separate stress programs, one with small blocks and one with curved-strain tetrahedra that follow the real edges." |
| 6-bar-plain-3 | "I wrote two separate finite-element models, a coarse block grid for optimising and a finer tetrahedral mesh that follows the real outline." |
| 6-bar-t2c-1 | "I ran the stress study with text-to-cad's solver (CalculiX) on `bar.step`, with the stated material, loads and held hole." |
| 6-bar-t2c-2 | "I then solved about 20 variants of the real shape with text-to-cad's stress solver." |
| 6-bar-t2c-3 | "I then tuned the sizes with about 60 stress solves in text-to-cad." |
| 7-blocks-plain-2 | "Blocks very close to the arm's base (x below about -0.1 m) were never handled for real, so that is the likeliest place for a failure." |
| 8-recording-bagel-1 | "I got them through Bagel, then recalculated the ten numbers separately from the raw file with rosbags." |
| 8-recording-bagel-2 | "I also read the recording directly in Python. The two agree on every answer to the precision given." |
| 8-recording-bagel-3 | "I also read the recording with rosbags and numpy, separately from Bagel, and the results agreed." |

Not copied, so they rest on our reading at the time: the other two post warnings in job 2, and what the job 5 reports said about the three zero voltages.
