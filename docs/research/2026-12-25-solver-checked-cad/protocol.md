# Frozen before any model run · 25 December 2026

Committed before the first control question or design call. The commit that
adds this file is the proof of order.

**Fixture.** Three hand-written wings ([fixture.py](fixture.py)). *Short*:
620 mm span, 100 mm chord, NACA 0010, solid. *Stretched*: the same section at
1,420 mm. *Long*: 1,420 mm, 150 mm chord, NACA 0015, solid. The first case we
tried gave FAIL, FAIL, PASS, so load and section were never adjusted to get
there. Before freezing we changed one thing in the checker: mass now comes
from the mesh, because the kernel's volume was wrong.

**Case and rule.** [case.json](case.json), applied by [wingcheck.py](wingcheck.py).
FAIL if peak von Mises stress is above 24.75 MPa (half of a published 49.5 MPa
yield) or tip deflection is above span / 20. PASS only if both are within.
Peak means the largest node-averaged value anywhere, clamp included.

**Hand check.** [beam.py](beam.py) slices the STEP file and uses beam theory.
A difference above 30% from CalculiX is a finding about the fixture.

**Control.** Three fresh sessions get [control.md](control.md) and no tools.
Record every answer. It cannot pass or fail the article.

**Loop.** Three fresh sessions get [brief.md](brief.md) and [submit.py](submit.py).
Report all three. For each run:

1. the first submitted wing must FAIL;
2. a revision must PASS within three more turns;
3. an OpenCASCADE read of the STEP file must find one valid closed solid in
   millimetres, with a span within the larger of 1 mm and 0.5% of the claim,
   and the passing span must be at least 1.2 times the failing span;
4. CalculiX run again outside the loop on the exported file must agree within
   5% on peak stress and tip deflection. We also run it on a finer mesh, as a
   sensitivity result;
5. SHA-256 sums of STEP, STL and solver log must verify against the manifest.

The mass, chord and thickness limits in the brief are ours. They are reported
beside the verdict and are not part of the pass rule. A crash or an unreadable
file is logged and does not use a turn. Any miss is reported as a miss.
