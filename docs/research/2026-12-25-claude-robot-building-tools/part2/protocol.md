# Second half: the rules, written before any run · 25 December 2026

**Question.** Four of the twelve listed tools were installed with the owner's yes: text-to-cad, Robotics Agent Skills,
Open Robotics Plugin and Bagel. The first half's jobs were all done without any tool, so they cannot show whether a tool
helps. On three harder jobs, does the same assistant do better with the tool than without it?

**Runs.** Seven groups of three, twenty-one runs. Each is a new Claude Code sub-agent that gets a fresh folder and reads
one JOB.md, made by setup_runs.py from the prompts here. The with and without prompts differ only in the "What you have"
lines. No retries and no feedback from us. A run stopped by a service error is repeated and noted. Every finished run counts.

| Job | Without | With | Score |
|---|---|---|---|
| 6 The lightest bar that holds | numpy, scipy, build123d, trimesh | the same, plus text-to-cad 0.11.30 and its skills (505e299), which include a stress solver | check_bar.py: fits and holds, yes or no. Then the mass |
| 7 Sorting packed blocks by camera | the program interface, ten practice runs | the same, plus the 28 skills of Robotics Agent Skills (86d468d), or the 27 of Open Robotics Plugin (64bcd9f) | layouts finished out of 20, seeds 1001 to 1020, never shown |
| 8 A ten-minute robot recording with faults in it | rosbags, duckdb, numpy, pandas | the same, plus Bagel 2.5.21 | answers right out of 11 |

Also recorded for every run: the time and the number of tool calls, and what the run predicted for itself.

**How a difference is read.** Three runs a side are few. We call a difference clear only when every run on one side beats
every run on the other. Otherwise we report "no clear difference" and show the numbers.

**Checks on the checks, done first.**
- Bar: a solid bar passes at 47.4 g. A plain hollow one of 17.6 g moves 2.48 mm and fails, and a thin one fails on stress.
  Our marker uses Gmsh and CalculiX. text-to-cad's solver, also built on CalculiX, gives 2.46 mm for the hollow bar.
- Blocks: the example program that ships with the skills' own test bench finishes 11 of the 20 layouts and 2 of the 5
  practice ones. So the job is neither trivial nor hopeless. The simulator is pinned at MuJoCo 4.1.0. With 4.2.0, which
  the bench installs today, its own examples finish 0 of 5.
- Recording: the answers were worked out twice, from the arrays that made the messages and from the recording alone. A
  careless reading of the same recording (--careless) gets six of the eleven wrong.

**Known limits.**
- The tools' skills are given as files with an index of names and descriptions, not as installed plugins. Bagel is
  reached by a small command instead of a direct connection. An installed plugin may be used more, or less.
- The block job runs on the test bench that belongs to Robotics Agent Skills, which may favour that kit. The interface
  notes leave out its section of advice about the simulated robots, because that advice is part of the kit. Its example
  programs were moved out of reach.
- "Do not look" is an instruction, not a lock. The jobs, the checks and the runs come from the same model family.
- No real robot, print or camera. One solver family (CalculiX) judges the bar and is also inside one of the tools.
