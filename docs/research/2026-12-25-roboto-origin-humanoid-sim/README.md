# Does the Open Humanoid Walk? Research notes

Article: [Does the Open Humanoid Walk?](https://www.collegica.org/robotics/roboto-origin-humanoid-sim/)

Run late on 24 December 2026 (America/Toronto; 25 December UTC) on a Linux cloud
computer with four Intel Xeon cores at 2.1 GHz and no graphics card. Nothing was bought, no robot was used, and RoboParty was not contacted.

- [Protocol and pass marks](evidence/protocol.md), committed before the walking runs
- [How to repeat it](evidence/README.md)
- [Summary](evidence/results/summary.txt), [mapping checks](evidence/results/checks.txt),
  every run in `evidence/results/runs.json`, `extras.json` and `getup.json`

## Files, revisions and licences

| Repository | Revision tested | What we used | Licence |
|---|---|---|---|
| [rpo_description](https://github.com/Roboparty/rpo_description) | `9634c8b357255fac0e9f9ba5f0486ccb04cc7019` | `mjcf/rpo.xml`, 24 meshes, `urdf/rpo.urdf`, `scripts/check_limits.py` | CERN-OHL-W-2.0 |
| [roboparty_inference](https://github.com/Roboparty/roboparty_inference) | `49c7872c9dbb61de4b54799569d3e91d5022f4a4` | `policy.onnx`, `policy_amp.onnx`, `policy_getup.onnx`, `getup.npz`, configs | GPL-3.0 |
| [roboparty_train](https://github.com/Roboparty/roboparty_train) | `6ae2b90c78aa2b30f4c99f2322a2f38f2a656612` | Read only | No licence file at the root; README badge says BSD-3-Clause |
| [robolab](https://github.com/Roboparty/robolab) | `594049c69eba77c4193a4d8984285ec89460ba8a` | Read only; its joint order is compared in check 2 | BSD-3-Clause licence file; see the exceptions below |
| [roboto_origin](https://github.com/Roboparty/roboto_origin) (snapshot) | `d94afba45ef029c5f77a268751ee638cc64c84d0` | Read only | GPL-3.0-only for root material; modules keep their own |

**Exceptions.** `THIRD_PARTY_NOTICES.md` in the `roboto_origin` snapshot says the
"Parkour-related files" under `robolab` are CC-BY-NC-4.0, "non-commercial and cannot be
relicensed under BSD or GPL", and lists the training motion data as missing its source and
licence. The pinned `robolab` still has both folders. Some of its parkour files
are labelled BSD-3-Clause, so the two do not agree. Neither is used in this test.

On 25 December the three software repositories had newer commits
(`roboparty_inference` `c7f2ed0`, `roboparty_train` `8db5215`, `robolab` `c8ad743`).
The policy files and `getup.npz` are byte-identical there, and every number in
`default.yaml` is unchanged; only the file's layout differs, so `load_config` would
need its key names updated to read it.

## Corrections to the article plan

The plan of 13 December was checked against the pinned files before anything
was written.

1. **The training README.** The plan says the current `roboparty_train` README
   still advertises MuJoCo scripts. At the pinned revision it does not mention
   MuJoCo at all. The older copy inside the `roboto_origin` snapshot does, and
   the snapshot also still carries the scripts. The gap that remains is on the
   project's front page: `roboto_origin` says `roboparty_train` "supports
   Sim2Sim transfer to MuJoCo", and the current training code has no such
   script. `robolab` commit `5c7999f` removed the folder of seven
   MuJoCo scripts on 23 October 2026 (Toronto).
2. **The old walking script would not run on the published policy anyway.** It loads a
   TorchScript `policy.pt`; no `.pt` file is in any of the five repositories. Of the other
   six, four also load TorchScript, one loads two ONNX files that are not published
   (parkour), and one only plays back recordings.
3. **Ankle torque.** The plan notes 54 N·m in the MuJoCo file and 27 in the URDF.
   The current training configuration also uses 54. The main runs keep 27, the
   stricter figure, as decided on 14 December.
4. **Parts list.** Its header says 49,713 yuan; the row at the foot adds to
   49,743.53. The article says about 49,700.

## What the runs do not show

- Nothing about the real robot. The simulator knows its own state exactly; the
  main runs have no sensor noise, delay or motor speed limit.
- Nothing about running, jumping, stairs, rough ground, pushes or parkour.
- Nothing about a Mac or Windows computer. The plan named a Mac; this ran on Linux.
- `policy.onnx` comes with no record of the training run that produced it.
  RoboParty's own third-party notices say a release record should give one.
- The X post that prompted the plan could not be opened, so the article does not
  quote it.

## Review, 28 December 2026 (UTC)

An independent AI reviewer that had not written the lesson or run the tests checked the
text, data, scripts, licences and sources. It ran all the tests again and got identical
results. It found nine errors of wording or disclosure, all corrected here: the
non-commercial exception, the evidence for stepping and not sliding, one sentence of the
knee example, the list of what the policy receives, the description of the removed
scripts, what was added after the main results, where the limits come from, the third
deliberate mistake, and the run date above. No measured result changed.

`extras.py` now also records how fast a loaded sole moves. The earlier file recorded only
the speed of the ankle.
