"""Replay the same eligible products against fixed world-space mesh references."""
import csv
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

root = Path(os.environ["VIRTUAL_ENV"])
if len(sys.argv) == 1:
    with open("thread-study.csv", "w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["threads", "run", "measure", "tested", "over_1pct", "failed_guids"])
        for n in [1, os.cpu_count()]:
            for run in range(1, 6):
                data = subprocess.check_output([sys.executable, __file__, str(n)])
                for label, (count, failed) in json.loads(data).items():
                    writer.writerow([n, run, label, count, len(failed), " ".join(failed)])
                stream.flush()
    sys.exit()

import ifcopenshell
from ifc5d import qto

model = ifcopenshell.open(str(root / "Clinic_Structural.ifc"))
rows = json.loads((root / "Clinic_Structural.json").read_text())
targets = {model.by_guid(k) for k, r in rows.items() if r.get("simple")}
with patch.object(qto.multiprocessing, "cpu_count", return_value=int(sys.argv[1])):
    quantities = qto.quantify(model, targets, qto.rules["IFC4QtoBaseQuantities"])
report = {}
for label, ref in [("NetVolume", "volume"), ("NetSurfaceArea", "surface")]:
    values = {p.GlobalId: props[label] for p, sets in quantities.items()
              for props in sets.values() if label in props}
    failures = sorted(k for k, v in values.items() if abs(v / rows[k][ref] - 1) > 0.01)
    report[label] = [len(values), failures]
print(json.dumps(report))
