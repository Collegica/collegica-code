# How open is this duck? · 26 December 2026

Evidence for [the article](https://www.collegica.org/robotics/microduck/): which parts of
Pollen Robotics' Microduck are published, by whom and under what licence, and whether its
simulated version stands, gets up and walks.

Not done, and not claimed: buying, building or touching a robot, printing parts, training a
brain, signing in anywhere, or contacting the makers.

## Result in one paragraph

The software, the body description and the trained brains are open (Apache 2.0). The maker
says the mechanical and electronic design files are not published. Body shapes exist as
simplified meshes under CC BY-NC-SA 4.0. In simulation, with the August brains: stand 10/10
and 5/5, get up 10/10 and 5/5, walk at 0.15 m/s 2/10 and 0/5, walk at 0.30 m/s 7/10 and 0/5.
Both walking tests fail the marks frozen beforehand.

## Files

| File | What it is |
|---|---|
| [evidence/protocol.md](evidence/protocol.md) | Test plan and pass marks, committed before any simulated run |
| [evidence/README.md](evidence/README.md) | How to repeat everything, step by step |
| [traceability.md](traceability.md) | Each part of the robot, where it is published, the licence, and the exact page |
| [evidence/results](evidence/results) | Raw results, paths of every main run, logs of the maker's program |
| hero.md, hero_scene.py, hero_layout.py | How the cover was made |

## Order of work

1. Read the public pages and repositories. No simulation.
2. Wrote and committed the test plan.
3. Ran five checks of our own wiring (`checks.txt`), then the main tests (`main.*`).
4. Compared motor models and delays (`variants.*`), ran the maker's program (`program/`).
5. Asked new questions: eight speeds, a head start (`extras.*`, `program-extra/`).
6. Reran the main tests: `main.json` and `main-paths.json` came out byte for byte the same.
7. Repeated the tests with the body as it was on 25 August (`august-body*`).
8. After an independent review, repeated the get-up test in the maker's order (`getup.*`).

## What changed after the plan was frozen

- **Nothing in the pass marks.** All later runs are labelled as later in the article.
- **`program.py`** gained settings for other walks (`PLAN`), other brains and recorded poses after the
  five main runs. Its defaults are the tests that were run.
- **`duck.py`** can now load another revision of the body (`BODY`), and copes with the August
  body, which has no motor in its beak. The rerun in step 6 was made after this change.
- **A weakness in the plan.** "Rise" only looks at the last four seconds. All five runs with
  the maker's program toppled past 100 degrees first, and passed. We kept the mark, reported
  the pass and reported the topple.

## What the independent review changed

A reviewer who had not written or tested anything recomputed the numbers from the raw files and
found six errors, all corrected in the article. The largest: we had said "the same brain" got the
duck up in both programs, and that removing the delay pointed at timing. It was a different brain,
and with simpler motors removing the delay did not matter. The numbers in the tables were right.

## Limits

- **Old brains.** The maker's current set is on Hugging Face, which this computer could not
  reach. We used the last set stored in its GitHub repository, `alpha_stand`,
  `alpha_walking` and `alpha_sitstand` (August 2026). SHA-256 values are in
  [evidence/README.md](evidence/README.md).
- **Web pages** were read on 24 to 26 December 2026, some from copies up to two days old.
- **The body changed after the brains were trained.** The model was rebuilt in December. See
  step 7: with the August body the verdicts are the same.
- **The topple is unexplained.** The maker's log records it ("the fall verdict changed
  fallen=true"). The frozen "rise" test in our runner used `alpha_stand` throughout, while the
  maker's program rises with `alpha_sitstand`, so the two were not like for like. In the maker's
  order (`results/getup.txt`) our runner toppled 0 of 10 with the delay, for both motor models, and
  without it 9 of 10 with the detailed motors and 1 of 10 with the simple ones. The maker's
  simulated body is closest to the last of these.
- **Costs** are the volunteers' figures. We did not check shop prices.

## Licences

Our scripts follow this repository's licence. Nothing from the maker or the volunteers is
copied here: no meshes, models or brains. The films show plain blocks sized from the
Apache-licensed body description.
