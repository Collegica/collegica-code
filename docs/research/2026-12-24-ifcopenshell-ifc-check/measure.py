import sys, time, resource, json, os, pathlib
from collections import Counter
import numpy as np
import ifcopenshell as ifc, ifcopenshell.geom as geom, ifcopenshell.validate as validate
from ifcopenshell.util import unit, element
from ifc5d import qto
from unittest.mock import patch

root = pathlib.Path(os.environ["VIRTUAL_ENV"])
name = sys.argv[1]
stats = {}


def start():
    global t
    t = time.monotonic()


def finish(key):
    stats[key] = [
        round(time.monotonic() - t, 3),
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    ]
    print(name, key, stats[key], flush=True)


def dump(file, obj):
    file.write_text(json.dumps(obj, indent=1, default=str, sort_keys=True) + "\n")


def mesh(v, f):
    # Weld coincident vertices at 1 micrometre resolution.
    idx = {}
    ids_ = [idx.setdefault(tuple(p), len(idx)) for p in np.rint(v * 1e6).astype(int)]
    edges = Counter(
        (ids_[a], ids_[b]) for tri in f for a, b in zip(tri, tri[[1, 2, 0]])
    )
    if not edges or any(
        a == b or n != 1 or edges[b, a] != 1 for (a, b), n in edges.items()
    ):
        return {}
    a, b, c = (v - v.min(0))[f].transpose(1, 0, 2)
    cross = np.cross(b - a, c - a)
    bottom = np.maximum.reduce([a[:, 2], b[:, 2], c[:, 2]]) < 1e-6
    return dict(
        surface=float(np.linalg.norm(cross, axis=1).sum() / 2),
        volume=float(abs((a * cross).sum()) / 6),
        floor=float(abs(cross[bottom, 2]).sum() / 2),
    )


start()
model = ifc.open(str(root / (name + ".ifc")))
finish("open")
products = model.by_type("IfcProduct")
stats["schema"] = model.schema
stats["classes"] = Counter(p.is_a() for p in products)
stats["products"] = len(products)
stats["elements"] = len(model.by_type("IfcElement"))
stats["walls"] = len(model.by_type("IfcWall"))
stats["scales"] = scales = {
    u: unit.calculate_unit_scale(model, u + "UNIT")
    for u in ["LENGTH", "AREA", "VOLUME"]
}
assert len(set(p.GlobalId for p in products)) == len(products)
rows = {
    p.GlobalId: dict(kind=p.is_a(), represented=bool(p.Representation))
    for p in products
}
start()
settings = geom.settings()
settings.set("use-world-coords", True)
for s in geom.iterator(settings, model, 1):
    v = np.asarray(s.geometry.verts).reshape(-1, 3)
    f = np.asarray(s.geometry.faces, dtype=int).reshape(-1, 3)
    if len(v):
        rows[s.guid].update(
            box=np.r_[v.min(0), v.max(0)].tolist(), tri=len(f), **mesh(v, f)
        )
finish("geometry_with_mesh_checks")
dump(root / (name + ".json"), rows)
logger = validate.json_logger()
validate.validate(model, logger)
stats["validation"] = len(logger.statements)
dump(pathlib.Path(name + ".validation.json"), logger.statements)
targets = set()
for p in products:
    r = rows[p.GlobalId]
    q = element.get_psets(p, qtos_only=True)
    if q:
        r["stored"] = q
    if "volume" not in r:
        continue
    bodies = [
        i
        for rep in p.Representation.Representations
        if rep.RepresentationIdentifier == "Body"
        for i in rep.Items
    ]
    simple = (
        len(bodies) == 1
        and bodies[0].is_a("IfcExtrudedAreaSolid")
        and not getattr(p, "HasOpenings", [])
    )
    if simple or (p.is_a("IfcSpace") and r["floor"]):
        r["simple"] = simple
        targets.add(p)
dump(root / (name + ".json"), rows)
dump(pathlib.Path(name + ".stats.json"), stats)
start()
# ifc5d 0.9.0 otherwise starts one iterator thread per logical CPU.
with patch.object(qto.multiprocessing, "cpu_count", return_value=1) as workers:
    computed = qto.quantify(model, targets, qto.rules["IFC4QtoBaseQuantities"])
    assert workers.called
stats["ifc5d_threads"] = 1
for p, q in computed.items():
    rows[p.GlobalId]["computed"] = q
finish("ifc5d")
dump(root / (name + ".json"), rows)
dump(pathlib.Path(name + ".stats.json"), stats)
