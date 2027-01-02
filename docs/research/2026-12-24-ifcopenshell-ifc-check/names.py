from ifctester import ids
import ifcopenshell, os, json
from pathlib import Path

spec = ids.Ids(title="Wall names")
for cls in ("IFCWALL", "IFCWALLSTANDARDCASE"):
    rule = ids.Specification(
        name=cls + " needs a name", ifcVersion=["IFC2X3"], minOccurs=0
    )
    rule.applicability.append(ids.Entity(name=cls))
    rule.requirements.append(ids.Attribute(name="Name"))
    spec.specifications.append(rule)
spec.to_xml("walls.ids")
results = {}
for line in Path("inputs.sha256").read_text().splitlines():
    src = Path(os.environ["VIRTUAL_ENV"]) / line.split()[1]
    m = ifcopenshell.open(str(src))
    spec = ids.open("walls.ids")
    spec.validate(m)
    covered = set().union(*(r.applicable_entities for r in spec.specifications))
    assert covered == set(m.by_type("IfcWall"))
    results[src.stem] = [
        len(covered),
        sorted(p.GlobalId for r in spec.specifications for p in r.failed_entities),
    ]
Path("names.json").write_text(json.dumps(results, indent=1) + "\n")
