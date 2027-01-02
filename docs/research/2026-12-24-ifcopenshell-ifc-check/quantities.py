import csv, json, os, re
import ifcopenshell
from ifcopenshell.util.element import get_pset
from pathlib import Path
from collections import Counter, defaultdict

root = Path(os.environ["VIRTUAL_ENV"])
report = {}
with open("quantities.csv", "w", newline="") as stream:
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(
        "model guid class measure mesh_SI candidate_SI delta_pct within_1pct".split()
    )
    for path in sorted(Path(".").glob("*.stats.json")):
        name = path.name.split(".")[0]
        stats = json.loads(path.read_text())
        scales = stats["scales"]
        rows = json.loads((root / (name + ".json")).read_text())
        areas = {}
        if name == "1807_EP_AR_v18":
            model = ifcopenshell.open(str(root / (name + ".ifc")))
            areas = {
                space.GlobalId: get_pset(space, "AR_Ruum", "120_Pindala")
                for space in model.by_type("IfcSpace")
            }
            assert set(areas) == {k for k, r in rows.items() if r["kind"] == "IfcSpace"}
        area_rows = []
        stored = Counter()
        results = defaultdict(list)

        def check(label, value, ref):
            if value is None or not ref:
                return
            delta = 100 * (value / ref - 1)
            results[label].append(abs(delta))
            w.writerow(
                [
                    name,
                    k,
                    r["kind"],
                    label,
                    ref,
                    value,
                    round(delta, 7),
                    int(abs(delta) <= 1),
                ]
            )

        for k, r in rows.items():
            q = r.get("stored", {})
            stored.update(q.keys())
            calc = {
                key: v
                for props in r.get("computed", {}).values()
                for key, v in props.items()
            }
            if r["kind"] == "IfcSpace" and r.get("floor"):
                if k in areas:
                    raw = areas[k]
                    value = difference = None
                    if isinstance(raw, str) and re.fullmatch(r"[0-9]+,[0-9]+", raw):
                        value = float(raw.replace(",", ".")) * scales["AREA"]
                        difference = abs(value - r["floor"])
                        check("AR_Ruum/120_Pindala", value, r["floor"])
                    area_rows.append([k, raw, r["floor"], value, difference])
                for label, v in [
                    ("GSA BIM Area", q.get("GSA Space Areas", {}).get("GSA BIM Area")),
                    ("NetFloorArea", calc.get("NetFloorArea")),
                ]:
                    if v is not None:
                        check(label, v * scales["AREA"], r["floor"])
            if r.get("simple"):
                if "NetVolume" in calc:
                    check(
                        "NetVolume", calc["NetVolume"] * scales["VOLUME"], r["volume"]
                    )
                if "NetSurfaceArea" in calc:
                    check(
                        "NetSurfaceArea",
                        calc["NetSurfaceArea"] * scales["AREA"],
                        r["surface"],
                    )
                parts = [
                    x["properties"].get("Skin/Component Volume")
                    for x in q.get("Component Quantities", {}).values()
                    if isinstance(x, dict) and "properties" in x
                ]
                if parts and None not in parts:
                    check(
                        "Sum of component volumes",
                        sum(parts) * scales["VOLUME"],
                        r["volume"],
                    )
        report[name] = dict(
            stored=stored,
            checked={
                label: [len(v), sum(x > 1 for x in v), max(v)]
                for label, v in results.items()
            },
        )
        if areas:
            assert len(area_rows) == len(areas)
            with open("esplanades-areas.csv", "w", newline="") as area_file:
                writer = csv.writer(area_file, lineterminator="\n")
                writer.writerow(["guid", "raw_text", "floor_m2", "candidate_m2", "abs_delta_m2"])
                writer.writerows(area_rows)
            differences = [r[-1] for r in area_rows if r[-1] is not None]
            report[name]["AR_Ruum/120_Pindala"] = {
                "spaces": len(areas),
                "comma_decimal": len(differences),
                "other_text": Counter(r[1] for r in area_rows if r[-1] is None),
                "within_0.05_m2": sum(d <= 0.05 for d in differences),
                "max_abs_delta_m2": max(differences),
            }
Path("quantities.json").write_text(json.dumps(report, indent=1) + "\n")
