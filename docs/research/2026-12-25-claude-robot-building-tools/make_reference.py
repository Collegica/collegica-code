"""Fill the reference arm's inertials from truth.json. Usage: python make_reference.py PARTS_DIR"""
import json, re, sys
from pathlib import Path
import numpy as np
here = Path(__file__).parent
t = json.loads((Path(sys.argv[1]) / "truth.json").read_text())["links"]
origin = {"link1": (0, 0, .136), "link2": (.12, 0, .15), "carriage": (.22, 0, .112),
          "finger_left": (.22, .023, .105), "finger_right": (.22, -.023, .105)}
src = (here / "reference/arm.xml").read_text()
def fill(m):
    l = t[m[1]]; I = np.array(l["inertia_kg_m2"]); p = np.array(l["com_m"]) - origin[m[1]]
    f = " ".join(f"{x:.9g}" for x in (I[0,0], I[1,1], I[2,2], I[0,1], I[0,2], I[1,2]))
    return f'<inertial mass="{l["mass_kg"]:.9g}" pos="{" ".join(f"{x:.9g}" for x in p)}" fullinertia="{f}"/>'
(here / "reference/arm.xml").write_text(re.sub(r"@(\w+)@", fill, src))
