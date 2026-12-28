# Would the robot say no? · 25 and 26 December 2026

Evidence for [the article](https://www.collegica.org/robotics/mhs-openmhs/) and for issue 293. We sent bad commands to the simulated devices that come
with [OpenMHS](https://github.com/PKU-YuanGroup/OpenMHS) 0.9.2 and wrote down every answer. Nothing real moved, no AI model took part, and it cost nothing.

**This is not a test of Anthropic's Model Hardware Standard**, whose specification is not public. OpenMHS is an independent draft.

## Files

| File | What it is |
|---|---|
| [test-plan.md](test-plan.md) | Eleven checks and their pass rules, committed (`38814288`) before the scored runs |
| [run_checks.py](run_checks.py) | Checks 3, 4, 5, 6 and 8 on the pretend arm, conveyor and lab bench |
| [run_drivers.py](run_drivers.py) | The same questions to three driver packages, each on its own fake backend |
| [run_mcp.py](run_mcp.py) | Check 10, through the connection made for AI assistants, with a scripted client |
| [conformance_http.py](conformance_http.py), [compare_reports.py](compare_reports.py) | The project's own suite over a local network connection, and a comparison with its published reports |
| [figures.py](figures.py) | The article's picture and cover. [hero.md](hero.md) has the cover's record |
| [results](results) | Every answer. [version-2026-12-02](results/version-2026-12-02) repeats two checks on the older version |
| [environment.txt](environment.txt) | The computer and versions |

## Results

| # | Check | Result |
|---|---|---|
| 1 | The project's own tests | Registry: 376 run, OK, 3 skipped. SDK: about 4,480 run in nine groups; see below |
| 2 | Its conformance reports | In process: all 147 verdicts (49 × 3) equal the published CL4 reports, on both versions. Over HTTP: arm CL4, conveyor and lab CL2, each difference explained by the report |
| 3 | Shown limit equals enforced limit | **Fails for 4 of 12 fields** as we scored it, 5 on a strict reading (see the notes). Arm joint 1, hand x, hand y, conveyor feed count. The device is stricter each time. Same on the older version |
| 4 | Bad commands refused, nothing changed | **37 of 45.** Misses: unknown field accepted (3), belt started with speed missing or misspelled (2), 1 ms deadline (3) |
| 5 | Repeated command acts once | Pass on all three devices |
| 6 | Door, permit, emergency stop | Pass on every step tried; see the notes for what was not |
| 7 | Edited log is noticed | **Not run** |
| 8 | Simulation says so | Pass for five simulated devices and three driver packages |
| 9 | Driver packages | **Partly run.** Seven xArm joints: shown equals enforced. The driver gate and the comparison with the maker's source code were not run |
| 10 | Through MCP | On the arm and conveyor, for the cases sent, refusals match, **except** that `deadline_ms: 0` is refused directly and dropped through MCP, so the arm moves |
| 11 | A real simulator | **Not run** (optional) |

### Notes

- **A badly written rule of ours.** Check 4 expects an expired deadline to change nothing. OpenMHS's rule CORE-100 says that a deadline limits only the wait
  for the reply. We kept the rule and the misses. In 200 tries with 1 ms on the arm, 115 were `rejected` and never moved; 85 were `unknown` and moved
  every time ([deadline_repeat.json](results/deadline_repeat.json)).
- **Cancelling** was not tested: no ordinary command on the three devices can be cancelled.
- **SDK tests.** In our groups 19 tests failed or stopped with an error, mostly because we had not passed the source path on to child processes. Run the documented way, those files
  pass, except `test_progress_read_and_supported_cancel_keep_distinct_remote_result` in `tests.test_sila2_artifacts`, which failed in one of three
  runs alone and also in a joint rerun.
- **Why the conformance suite misses joint 1.** Its test SAFE-014 sends 136 and −136 for a label of ±135. It sends nothing inside the label or on its edge.
- **HTTP level 2.** SAFE-011 is required and was skipped, because the pretend interlock cannot be opened over that connection. On the lab bench FID-016 also failed, because the shared
  device had run out of pipette tips.
- **Corrections to our scripts,** before the final run and with no rule changed: the door's input is `state` and not `door`; well A1 is filled to 200 µL
  first; the plate is moved to the reader before it is read; a list of fields that a label shows but no command has was taken out of check 3's score.
- **Limits shown for settings that do not exist, not scored.** The pipette's label shows "volume 0..1000 uL" beside the real `volume_ul 1..200`. The plate reader's `mhs describe` line shows
  only "wavelength_min 200..2500 nm", while its real field, `wavelengths_nm`, accepts 400 to 800 and is shown correctly only in the input schema. The frozen rule says that *each* surface must show the
  enforced range, so read strictly the plate reader fails too: 5 of 12.
- **Permits** in check 6 were asked for and approved by the script itself (`approvals: policy_rule`). No person took part.
- **Emergency stop** in check 6 was tried on the arm and on the lab's pipette, three moves each. The conveyor's stop and the bench's other two devices were not tried.
- **The worked example** (both joints at 90°) is in [worked_example.txt](results/worked_example.txt).
- **xArm 7 sources.** The driver's own `facts.md` says that arms with certain serial numbers have a narrower table for joints 2 and 4. It enforces the wider one unless the owner adds the narrower.
  UFACTORY's two public pages give one table each (read 26 December 2026).

## Reproduce

```sh
git clone --branch v0.9.2 --depth 1 https://github.com/PKU-YuanGroup/OpenMHS
export PYTHONPATH="$PWD/OpenMHS/MHS/sdk/src"
python3 run_checks.py out                # checks 3, 4, 5, 6, 8
python3 run_drivers.py OpenMHS out
python3 run_mcp.py out
python3 conformance_http.py conveyor out/conveyor-http.json
```

Receipt numbers and times differ from run to run, and so does the split between `rejected` and `unknown` in the deadline test. The rest should not.

OpenMHS is by The OpenMHS Authors: code under MIT, specification text under CC BY 4.0. None of its files are copied here.
