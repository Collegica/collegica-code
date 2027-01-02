from pathlib import Path
import json, os, csv, re
from collections import Counter
import ifcopenshell as ifc
from ifcopenshell.util import element

root = Path(os.environ["VIRTUAL_ENV"])
out = {}
for line in Path("inputs.sha256").read_text().splitlines():
    src = root / line.split()[1]
    m = ifc.open(str(src))
    model = src.stem
    records = list(csv.reader((root / (model + ".schedule.csv")).open()))
    assert Counter((p.GlobalId, p.is_a()) for p in m.by_type("IfcProduct")) == Counter(
        (r[0], r[1]) for r in records
    )
    stats = json.loads(Path(model + ".stats.json").read_text())
    geom = json.loads(Path(model + ".geometry.json").read_text())
    assert stats["products"] == len(records)
    for ext in ["out", "saved"]:
        d = json.loads(Path(model + "." + ext + ".diff.json").read_text())
        assert d["source"] == d["output"] and d["changed"] == 0
    for fmt in ["glb", "obj"]:
        t = geom[fmt]
        assert not (t["over_mm"] or t["extra"] or t["tri_diff"])
        assert set(t["missing"]) <= {"IfcOpeningElement", "IfcSpace"}
    out[model] = dict(
        schedule=len(records),
        psets=sum(int(r[3]) for r in records),
        quantities=sum(int(r[4]) for r in records),
        validation=Counter(
            v.get("attribute")
            for v in json.loads(Path(model + ".validation.json").read_text())
        ),
    )
    if model.startswith("Duplex"):
        raw = src.read_text(errors="replace").splitlines()
        lines = [s for s in raw if re.match(r"^#(56|59|65|66|67|68|69|70)=", s)]
        a, b = map(
            float,
            next(s for s in lines if s.startswith("#56=")).rstrip(");").split(",")[-2:],
        )
        item = m.by_id(67)
        q = element.get_psets(item, qtos_only=True)["GSA Space Areas"]["GSA BIM Area"]
        assert float(next(r for r in records if r[0] == item.GlobalId)[5]) == q
        out[model]["A102"] = dict(
            source=lines, profile=a * b, stored=q, delta_pct=100 * (q / (a * b) - 1)
        )
    if m.by_type("IfcGrid"):
        out[model]["grids"] = [
            (
                g.GlobalId,
                [r.RepresentationType for r in g.Representation.Representations],
            )
            for g in m.by_type("IfcGrid")
        ]
Path("audit.json").write_text(json.dumps(out, indent=1) + "\n")
