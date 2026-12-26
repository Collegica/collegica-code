# Will this wing hold? · 25 December 2026

Evidence for [the article](https://www.collegica.org/robotics/solver-checked-cad/).
A parametric wing in build123d, one frozen CalculiX check, and three runs in which
a language model had to turn a failing 620 mm wing into a passing 1,420 mm one.

Not reproduced, and not claimed: Erwan Pesle's prototype, his eight solvers, his
21-part assembly, or any airworthy or printable design.

## Files

| File | What it is |
|---|---|
| [protocol.md](protocol.md) | Rules and pass criteria, committed before any model run |
| [case.json](case.json) | The frozen load case, material, mesh policy and limits |
| [wingcheck.py](wingcheck.py) | The check: STEP in, verdict out |
| [fixture.py](fixture.py) | Three wings written by hand, with no model involved |
| [control.md](control.md), [brief.md](brief.md) | Exactly what the model was asked |
| [submit.py](submit.py) | The only tool the model had for a result. It counts turns |
| [beam.py](beam.py) | Second opinion by beam theory, in a separate environment |
| [walls.py](walls.py) | Wall thickness of the redesigns, measured after the loop. Output: [walls.jsonl](results/walls.jsonl) |
| [model-remarks.md](results/model-remarks.md) | What the model wrote that the logs do not hold, quoted |
| [summary.py](summary.py) | Applies the rules to the results. Output: [summary.txt](results/summary.txt) |
| [figures.py](figures.py), [cover.py](cover.py) | Article figures and hero |
| [results/runs](results/runs) | Submitted scripts, STEP files, solver logs, predictions, checksums |

## Results

All four rules were met in all three runs. See [summary.txt](results/summary.txt).

- **Fixture:** short FAIL, stretched FAIL, long PASS. Beam theory was within 3% of CalculiX.
- **Control:** FAIL and FAIL, correct, three times out of three, with no tool calls.
- **Loop:** each run failed on turn 1 and passed on turn 2.
- **Reruns:** the same checker on the exported STEP gave identical figures. A finer
  mesh raised peak stress by 5.8% to 9.5% and moved the tip by 0.1% or less. That is a
  mesh-sensitivity result, outside the 5% rule, which applies to the frozen mesh.
- **Checksums:** all 18 files verified. STL files (up to 10 MB) are not in the repository,
  so `sha256sum -c --ignore-missing manifest.sha256` checks the 12 that are.

## Faults found in our own tools

1. **Kernel volume.** Default volume integration in OpenCASCADE 8.0.2 (through
   nanocct and Gmsh) gave 389,460 mm³ for the short fixture. The outline gives 449,242 mm³ and the mesh
   448,100 mm³. Asking for tolerances of 1e-3, 1e-6 and 1e-9 through cadquery-ocp gave three
   more answers, all wrong. The shape passes the validity check. The outer skin is a single long
   spline, which may be why; we did not confirm the cause. Found before the freeze, so mass comes from the mesh.
2. **Span.** The checker uses Gmsh's bounding box, which read 1,430 mm for run A's
   second wing. OpenCASCADE's exact box reads 1,420.000 mm. Found after the freeze by the model and by our
   independent read, so the checker is unchanged. The tip limit was 71.5 mm where it should have been 71.0. The tip moved 49.3 mm.

## Limits of the record

- The model was Claude in fresh Claude Code sub-agent sessions. The version is not recorded here.
- "Do not run a solver yourself" was an instruction and not a sandbox. The scripts left in the run
  folders contain no CalculiX, Gmsh or wingcheck calls.
- The no-tools question asked for one sentence on method. We first saved only the numbers, which fell short of
  the protocol's "record every answer". The sentences are now in [control.jsonl](results/control.jsonl).
- The 2 mm wall limit was asked for and not measured by the frozen tool. See [walls.jsonl](results/walls.jsonl).
- Three runs, one provider, one easy shape. Buckling, print layers, joints, fatigue and aerodynamics were not checked.

## Reproduce

Ubuntu 24.04 x86-64 with four cores and 16 GB of memory (Intel Xeon at 2.1 GHz, no GPU), Python 3.13,
`apt install calculix-ccx libglu1-mesa` (CalculiX 2.21-1).
CalculiX is GPL software. We call the system copy and include none of it.

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
python fixture.py out
python wingcheck.py out/short.step --out out/short --keep
python wingcheck.py results/runs/C/turn2.step --out out/C2 --keep
python figures.py out/short out/C2 out/figures
sh sensitivity.sh out                       # about three minutes
python3 -m venv .venv-check && .venv-check/bin/pip install -r requirements-check.txt
.venv-check/bin/python beam.py results/runs/*/turn2.step
# step-check.jsonl: the checker published with the cable-clip article
.venv-check/bin/python ../../../website/robotics/parametric-cad-ai/check_step.py results/runs/*/turn*.step
# sensitivity/run-*2-fine.json: about two minutes each, outside the 60,000 element cap
for r in A B C; do python wingcheck.py results/runs/$r/turn2.step --out out/$r-fine --size 5; done
python walls.py
python summary.py
```

STEP exports carry a timestamp, so a rebuilt file has a different checksum from ours.

## Sources and rights

- E, yield and density: [Ultimaker PLA technical data sheet 3.006](https://www.utwente.nl/en/rpl/Data%20sheets/Ultimaker%203/PLA.pdf)
  (specimens at 90% infill). Poisson's ratio: [Gaweł et al. 2023](https://doi.org/10.3390/polym15071651), CC BY 4.0.
- The idea: [Erwan Pesle's post](https://www.linkedin.com/posts/erwan-pesle-32085463_physicalai-engineeringai-cad-activity-7533787068586463233-ulH3), read on 5 December 2026.
- **Hero and figures:** original, drawn locally from our solver results with no image service and no
  third-party asset. Hero colours are decorative. The mark is the shared Collegica cover logo; the type is Inter (SIL OFL 1.1).
  Exports are 1774 × 887 and 900 × 450.
