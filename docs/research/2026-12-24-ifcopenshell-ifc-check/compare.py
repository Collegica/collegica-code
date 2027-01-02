import json, os, sys
from collections import Counter
from pathlib import Path
import ifcopenshell
from ifcopenshell.util import unit, element

root = Path(os.environ["VIRTUAL_ENV"])


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items() if k != "id"}
    if isinstance(x, (list, tuple)):
        return list(map(clean, x))
    if isinstance(x, ifcopenshell.entity_instance):
        return x.get_info(include_identifier=False, recursive=True)
    return x


def snapshot(file):
    m = ifcopenshell.open(str(file))
    ps = m.by_type("IfcProduct")
    data = {p.GlobalId: [p.is_a(), clean(element.get_psets(p))] for p in ps}
    assert len(data) == len(ps)
    return (m.schema, unit.calculate_unit_scale(m)), data


for line in Path("inputs.sha256").read_text().splitlines():
    src = root / line.split()[1]
    for ext in sys.argv[1:]:
        dest = src.with_suffix("." + ext + ".ifc")
        assert dest.exists(), dest
        units, a = snapshot(src)
        other, b = snapshot(dest)
        diff = {
            k: [a.get(k), b.get(k)] for k in a.keys() | b.keys() if a.get(k) != b.get(k)
        }
        result = dict(
            source=units,
            output=other,
            products=len(a),
            sets=sum(len(v[1]) for v in a.values()),
            identity_changes=sum(
                k not in a or k not in b or a[k][0] != b[k][0]
                for k in a.keys() | b.keys()
            ),
            changed=len(diff),
            differences=diff,
        )
        print(src.name, ext, len(diff), flush=True)
        Path(dest.stem + ".diff.json").write_text(
            json.dumps(result, sort_keys=True, indent=1) + "\n"
        )
