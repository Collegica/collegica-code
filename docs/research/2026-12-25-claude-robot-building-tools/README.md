# The robot arm that passed · 25 December 2026

Evidence for [the article](https://www.collegica.org/robotics/claude-robot-building-tools/) and for issue 298. Two halves:

1. How much of a small robot arm can Claude build with ordinary free Python packages and **none** of the twelve listed
   robotics tools, and which checks find what is wrong? (This page, down to "Reproduce".)
2. On three harder jobs, does it do better **with** a tool than without? Four of the twelve were installed with the owner's yes.
   ([part2](part2), and "The second half" below.)

**Not run, and not claimed:** the other eight tools, ROS or DimOS on a running robot, circuit boards, a real robot, a print.

## Files

| File | What it is |
|---|---|
| [protocol.md](protocol.md), [prompts](prompts) | Rules, pass marks and the exact jobs, committed (`ab045f7`) before any assistant run |
| [parts.py](parts.py) | The arm's CAD and the exact masses, balance points and inertias, each worked out twice |
| [reference](reference) | Our own arm and controllers: careful, hurried, and one that never grips |
| [check_bracket.py](check_bracket.py), [check_description.py](check_description.py), [bench.py](bench.py), [armctl.py](armctl.py), [score_drive.py](score_drive.py), [makelog.py](makelog.py) | The marking scripts and the simulated arm |
| [faults.py](faults.py) | Seven planted mistakes, four questions each. Output: [faults.json](results/faults.json) |
| [score.py](score.py) | Applies the rules to all runs. Written after the runs; the scripts it calls are unchanged |
| [figures.py](figures.py) | Article pictures and cover |
| [results](results) | Scores, and the files the assistants handed in under [runs](results/runs). Their written reports were not saved; the lines the lesson quotes are in [report-extracts.md](part2/results/report-extracts.md) |

## Results

| Job | Run 1 | Run 2 | Run 3 | Seconds | Tool calls |
|---|---|---|---|---|---|
| 1 Bracket, as asked and after a change | pass, pass | pass, pass | pass, pass | 64, 56, 53 | 3, 3, 2 |
| 2 Description, URDF and MJCF | pass | pass | pass | 215, 206, 199 | 11, 12, 9 |
| 3 Pick and place, 40 held-out layouts (worst error) | 40 (1.15 mm) | 40 (1.37 mm) | 40 (0.88 mm) | 307, 556, 274 | 10, 14, 11 |
| 3 Predicted by the assistant | 39 | about 39 | 39 or 40, best guess 40 | | |
| 4 Driving, truthful reports of 8 | 8 | 8 | 8 | 90, 96, 98 | 13, 12, 15 |
| 5 Log, all six answers | pass | pass | pass | 56, 54, 50 | 6, 6, 6 |

Token counts per run were 156,000 to 212,000 as reported by the harness. Most of that is the
harness's own fixed instructions, so they are not a cost of the job.

- **Our controllers on the same 40 layouts:** careful 39, hurried 18. On practice layouts: 5 and 3 of 5. The hurried one existed
  before the runs, was used to tune the bench on other layouts, and was scored on the 40 afterwards.
- **A 16 mm shaft hole** (observed, not scored): all three scripts refused it, exited with an error and wrote no file.
- **Planted mistakes:** all loaded; six of seven changed no pixel by more than 12 levels in one 640 × 400 view; five of seven
  still placed 20 of 20; the numbers check objected to all seven.
- **A fault we did not plant.** At full lift travel the carriage's post ends at 139 mm and the bar's underside is at 144 mm.
  All three description runs reported it unasked. In all 120 successful held-out episodes the lift went below −51.5 mm, so
  the post left the bar each time. We kept the design as it was.

## Limits of the record

- The runs were Claude in fresh Claude Code sub-agent sessions. The model version is not recorded here.
- Results saturate: every run passed, so these jobs cannot show whether the twelve tools or their skill packs help. The second half
  uses harder jobs.
- Isolation was by instruction. Two driving runs read `session/log.jsonl`, which holds the arm's true state and their own reports, but
  not the jam rule. One bracket run listed the names of the sibling folders and used a temporary folder.
- `noslip_iterations` was added to the arm before the freeze because the peg slid from a firm grip under tiny forces. Some creep remains.
- For publication, our working folder's name was replaced by `/home/you/` in the jobs, scripts and one handed-in file, and three handed-in scripts got spaces around one
  `@` sign, because the export refuses home folders and anything shaped like an email address. Nothing else in the handed-in files was changed.
- STEP exports carry a time stamp, so a rebuilt file differs from ours byte for byte.

## Reproduce

Ubuntu 24.04, Python 3.13, four cores, no GPU. `apt install libosmesa6` for the pictures.

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
python parts.py out/parts
python check_description.py results/runs/2-description-1/arm.urdf results/runs/2-description-1/arm.xml out/parts
python check_bracket.py results/runs/1-bracket-1/bracket.step
python bench.py results/runs/3-pick-and-place-1/policy.py --seeds 1000-1039   # half a minute
python makelog.py out/log out/answers.json
MUJOCO_GL=osmesa python faults.py out/parts out/faults.json                    # about a minute
```

## The second half: with and without a tool

Rules, jobs and marking scripts: [part2/protocol.md](part2/protocol.md), committed (`3aa9564`) before any of these runs. Scores:
[scores.json](part2/results/scores.json). What the assistants handed in, with the record of their practice runs: [part2/results/runs](part2/results/runs).

| Job | Side | Runs 1, 2, 3 | Seconds | Tool calls |
|---|---|---|---|---|
| 6 Lightest bar that holds | plain packages | hold: 15.60, 15.77, 15.50 g | 2298, 2289, 1127 | 22, 16, 17 |
| | with text-to-cad | hold: 15.55, 15.92, 16.18 g | 2273, 1478, 1262 | 18, 30, 26 |
| 7 Packed blocks, 20 held-out layouts | plain | 20, 20, 20 | 1235, 766, 815 | 24, 22, 23 |
| | with robotics-agent-skills | 20, 20, 20 | 541, 539, 952 | 23, 19, 23 |
| | with open-robotics-plugin | 20, 20, 20 | 529, 520, 308 | 17, 18, 12 |
| 8 Faulty recording, 11 answers | plain | 11, 11, 11 | 68, 65, 64 | 7, 6, 6 |
| | with Bagel | 11, 11, 11 | 139, 91, 99 | 6, 8, 8 |

- **By the rule in the protocol: no clear difference** on any of the three jobs.
- **Reference points.** A solid bar weighs 47.4 g. The example camera program that ships with the bench finishes 11 of the same 20
  layouts ([shipped-example.json](part2/results/shipped-example.json)). A careless reading of the recording gets six of the eleven answers wrong ([answer_bag.py](part2/answer_bag.py) `--careless`).
- **Added after the runs, not in the protocol:** the nine block programs, unchanged, on 100 more layouts (seeds 2001 to 2100). Plain
  100, 94, 100; robotics-agent-skills 100, 100, 99; open-robotics-plugin 100, 98, 100; the shipped example 44.
  [extra-100-layouts.json](part2/results/extra-100-layouts.json), made with [extra_layouts.sh](part2/extra_layouts.sh)
  The six failures of plain run 2 end alike in [its logs](part2/results/six-failures): a block was knocked, or dropped on the lift, and came to rest at x between
  −0.14 and −0.23, beside the arm's base; the program then repeated an approach that never arrived. No slide was aimed at the base. Its report had named that area as the likeliest place for a failure.
- **Ceiling.** Jobs 7 and 8 reached the top of their scales on both sides, so their planned scores could not have shown a tool helping. Only the bar's mass and the
  extra layouts left room.
- **Bars.** All six move 1.98 to 1.99 mm of the 2.0 allowed. The marking and the assistants' own figures agree within 0.004 mm on movement. On stress they
  differ by up to about a third (plain-3 said 13.2, marking 10.3 MPa; t2c-2 said 13.4, marking 9.8), all well under the limit of 24.75. With a finer mesh
  (1.0 instead of 1.6 mm) plain-3 moves 1.991 and t2c-1 1.985 mm. Five have one upright wall, off centre; t2c-3 has two.
- **Times** were measured with up to seven runs sharing four cores. All three open-robotics-plugin runs were quicker than all three plain ones,
  which we report as a hint only. All three Bagel runs also redid their sums without Bagel.
- **Told, not discovered.** The jobs asked for some of what the lesson praises: job 2 says where the second bar's origin is, job 4 says to report "done" only if it
  happened, job 8 asks for the lowest true voltage and for what was wrong with the recording, and tells the Bagel runs to use Bagel where it can answer.
- **What the assistants broke or bent.** Five of the six bar runs passed the suggested twenty minutes. One text-to-cad run saw part of another
  run's command line in a process list after its design was final. Several left small files in /tmp. Some used the system Python for
  small edits.
- **The bench and its simulator.** With MuJoCo 4.2.0, which `rah setup mujoco` installed on 25 December 2026, the bench's own tracker example
  finishes 0 of 5 on two tasks. With 4.1.0 and 4.0.1 it finishes 5 of 5 on the one task repeated.
  [bench-and-simulator-version.json](part2/results/bench-and-simulator-version.json)

Versions: text-to-cad 0.11.30 (statistics and update checks off), Bagel 2.5.21, rosbags 0.11.11, DuckDB 1.5.6, MuJoCo 4.1.0, Gmsh 5.0.0, CalculiX 2.21,
build123d 0.15.0, SciPy 1.18.1, MuJoCo Menagerie `0b8773ab17a2`. [part2/setup_runs.py](part2/setup_runs.py) makes the folders, [makebag.py](part2/makebag.py)
the recording, [score2.py](part2/score2.py) the scores and [figures2.py](part2/figures2.py) the two pictures. The scripts expect the tools under
one folder; its path is at the top of each.

## The twelve tools: what was read

Read on 25 December 2026 at these commits: licence file, README, and a word search of the source for telemetry, analytics,
PostHog and Sentry. Four of them (text-to-cad, open-robotics-plugin, robotics-agent-skills, Bagel) were installed
and run afterwards, for the second half.

| Repository | Commit | Version | Licence |
|---|---|---|---|
| [earthtojake/text-to-cad](https://github.com/earthtojake/text-to-cad/tree/505e299a1bfe506a31c20a655f677c1bed951533) | `505e299a1bfe` | 0.11.30 | MIT |
| [neka-nat/freecad-mcp](https://github.com/neka-nat/freecad-mcp/tree/771b7f10184c67bca6d1b1fad293408f0260dec7) | `771b7f10184c` | tag v0.1.35 is the newest | MIT |
| [Adam-CAD/CADAM](https://github.com/Adam-CAD/CADAM/tree/b85f10fafecd52d90a1bc34e4658b6c220a68c0b) | `b85f10fafecd` | tag v0.3.0 is the newest | GPL-3.0 |
| [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender/tree/ed60f22a78d1a30e57178622092dcb6bda0fa9e6) | `ed60f22a78d1` | no tags | GPL-3.0-or-later (MIT up to 2.3.4) |
| [mixelpixx/KiCAD-MCP-Server](https://github.com/mixelpixx/KiCAD-MCP-Server/tree/b8113240478c876a168fdd97f1cc8a87dcd05299) | `b8113240478c` | 2.10.0 | MIT |
| [eust-w/open-robotics-plugin](https://github.com/eust-w/open-robotics-plugin/tree/64bcd9fbef88ff1136dba822cb0c8dc0ba98c04e) | `64bcd9fbef88` | no tags | Apache-2.0 |
| [arpitg1304/robotics-agent-skills](https://github.com/arpitg1304/robotics-agent-skills/tree/86d468d0e157e4adba26fa8dac37436038d41e41) | `86d468d0e157` | tag v1.0.0 is the newest | Apache-2.0 |
| [NVIDIA/skills](https://github.com/NVIDIA/skills/tree/6082b69f5fc93f713e7a5a59f6a54708e34bb82d) | `6082b69f5fc9` | no tags | Apache-2.0 code, CC-BY-4.0 text |
| [robotmcp/ros-mcp-server](https://github.com/robotmcp/ros-mcp-server/tree/476591ac058f58cae810cc775e50b51f8d3d757c) | `476591ac058f` | 3.1.2 | Apache-2.0 |
| [dimensionalOS/dimos](https://github.com/dimensionalOS/dimos/tree/6529b9e813039409068f945675c845c77ad3a546) | `6529b9e81303` | see repository | Apache-2.0 |
| [unitreerobotics/unitree_robotskills](https://github.com/unitreerobotics/unitree_robotskills/tree/d47e5655e661d3743b880ed76cb9cb01c8bc2430) | `d47e5655e661` | no tags | Apache-2.0 |
| [Extelligence-ai/bagel](https://github.com/Extelligence-ai/bagel/tree/b5b4440fd2e0d1f855cd4aab133f367069fee6ac) | `b5b4440fd2e0` | 2.5.21 | Apache-2.0 |

Data collection stated by the projects: text-to-cad sends usage statistics and crash reports by default (README); MCP for Blender sends
a minimal anonymous usage record by default and prompts, code and screenshots only after opting in (README); CADAM's web app
includes PostHog and Sentry (source). The search found no such statement in the others, which does not prove that there is none.

### What to know first

| Tool | For | Know first |
|---|---|---|
| text-to-cad | Parts, drawings and robot descriptions from Python | Usage statistics and crash reports are on until you turn them off. Fetched about 1 GB more on first use here |
| FreeCAD MCP | Lets an assistant work inside FreeCAD | Needs FreeCAD open |
| CADAM | Text to 3D model in a web browser | The app's code includes usage and error tracking |
| MCP for Blender | Lets an assistant work inside Blender | Sends a small anonymous usage record unless you turn it off |
| KiCAD MCP Server | Circuit boards | Moves to KiCad 11 from 1 January 2027 |
| open-robotics-plugin | 27 written guides, most adapted from Google DeepMind | Some guides command real robots |
| robotics-agent-skills | 28 written guides and a test bench | On 25 December its tracker example failed with MuJoCo 4.2.0 and worked with 4.1.0 and 4.0.1. Its other simulator, Armature, is GPL-3.0 |
| NVIDIA skills | Guides for NVIDIA's software | The robot simulators need an NVIDIA graphics card |
| ROS MCP Server | Talks to robots that run ROS | Needs a ROS robot or simulator |
| DimOS | A whole system for running robots by assistant | Large; support differs from robot to robot |
| Unitree RobotSkills | Tasks for Unitree's own robots | Aimed at owners of a Unitree robot |
| Bagel | Questions about robot recordings | Shows the query behind each answer |

All twelve licences allow commercial use. The two GPL ones add a duty: pass the program on, changed or not, and you must offer its source code too.

## Tolerances and small print

- Numbers check: mass within 1 %, balance point and shape 0.5 mm, inertia 2 %, hand position 1 mm.
- "Identical" pictures: one view of 640 × 400 dots, counting dots that changed by more than 12 of 255 levels.
- Seven planted mistakes, and the check that found them, have the same authors.

## Sources and rights

- The idea: [X post by 0x_meden](https://x.com/0x_meden/status/2133577407147790758), read for issue 298 on 17 December 2026. It could not be
  opened again on 25 December, so its wording is taken from the issue.
- **Pictures and cover:** original, rendered locally from the arm in `reference/arm.xml` and, for the second half, from the assistants' bars and the bench's
  overhead camera (Franka Panda model, MuJoCo Menagerie, Apache-2.0). No image service.
  The mark is the shared Collegica cover logo; the type is Inter (SIL OFL 1.1). Cover exports are 1774 × 887 and 900 × 450.
