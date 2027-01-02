import os, json, re, struct, csv, sys
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from ifcopenshell.guid import compress

root = Path(os.environ["VIRTUAL_ENV"])


def box(v):
    return np.r_[np.min(v, 0), np.max(v, 0)]


def glb(path):
    with path.open("rb") as f:
        f.seek(12)
        n, kind = struct.unpack("<II", f.read(8))
        j = json.loads(f.read(n))
        f.read(8)
        data = f.read()

    def read(idx):
        a = j["accessors"][idx]
        b = j["bufferViews"][a["bufferView"]]
        size = 3 if a["type"] == "VEC3" else 1
        dtype = {5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}[a["componentType"]]
        assert (
            b.get("byteStride", size * np.dtype(dtype).itemsize)
            == size * np.dtype(dtype).itemsize
        ), b
        return np.frombuffer(
            data,
            dtype,
            a["count"] * size,
            b.get("byteOffset", 0) + a.get("byteOffset", 0),
        ).reshape(-1, size)

    out = {}
    for node in j["nodes"]:
        assert "children" not in node
        guid = compress(node["name"][8:44].replace("-", ""))
        assert guid not in out
        mat = np.array(node["matrix"]).reshape(4, 4)
        parts = []
        for p in j["meshes"][node["mesh"]]["primitives"]:
            assert p.get("mode", 4) == 4
            parts.append(read(p["attributes"]["POSITION"])[read(p["indices"]).ravel()])
        v = np.vstack(parts) @ mat[:3, :3] + mat[3, :3]
        out[guid] = (box(v[:, [0, 2, 1]] * [1, -1, 1]), len(v) // 3)
    return out


def obj(path):
    out = {}
    with path.open() as f:
        for line in f:
            if line.startswith("g "):
                key = line.split()[1]
                if key in out:
                    raise ValueError(key)
                out[key] = [[], 0]
            elif line.startswith("v "):
                out[key][0].append(list(map(float, line.split()[1:])))
            elif line.startswith("f "):
                out[key][1] += len(line.split()) - 3
    return {k: (box(v), n) for k, (v, n) in out.items() if v}


def svg(path):
    if not path.exists() or not path.stat().st_size:
        return {}
    plans = {}
    for g in ET.parse(path).getroot().findall("{*}g"):
        coords = []
        for p in g.iter("{http://www.w3.org/2000/svg}path"):
            d = p.attrib["d"]
            from svgpathtools import parse_path

            if d.strip():
                x, X, y, Y = parse_path(d).bbox()
                coords.extend([(x, y), (X, Y)])
        if coords:
            plans[g.get("id")] = np.ptp(np.array(coords, float), 0).round(6).tolist()
    return plans


def run(name):
    rows = json.loads((root / (name + ".json")).read_text())
    src = {k: r for k, r in rows.items() if "box" in r}
    visible = {
        k: r
        for k, r in src.items()
        if r["kind"] not in ("IfcOpeningElement", "IfcSpace")
    }
    bs = np.array([r["box"] for r in visible.values()])
    stats = dict(
        shapes=len(src),
        visible=len(visible),
        closed=sum("volume" in r for r in src.values()),
        represented_missing=Counter(
            r["kind"] for r in rows.values() if r["represented"] and "box" not in r
        ),
        visible_span=(bs[:, 3:].max(0) - bs[:, :3].min(0)).round(6).tolist(),
        svg=svg(root / (name + ".out.svg")),
    )
    with open(name + ".csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "guid class represented triangles surface_m2 volume_m3 glb_tri glb_max_mm obj_tri obj_max_mm".split()
        )
        tables = []
        for reader in (glb, obj):
            out = reader(root / (name + ".out." + reader.__name__))
            errors = {
                k: float(np.abs(src[k]["box"] - out[k][0]).max() * 1000)
                for k in src.keys() & out.keys()
            }
            stats[reader.__name__] = dict(
                products=len(out),
                missing=Counter(src[k]["kind"] for k in src.keys() - out.keys()),
                extra=sorted(out.keys() - src.keys()),
                max_mm=max(errors.values(), default=None),
                over_mm=sum(x > 1 for x in errors.values()),
                tri_diff=sum(src[k]["tri"] != out[k][1] for k in errors),
            )
            tables.append((out, errors))
        for k, r in rows.items():
            vals = [
                k,
                r["kind"],
                int(r["represented"]),
                r.get("tri"),
                r.get("surface"),
                r.get("volume"),
            ]
            for out, errors in tables:
                vals.extend(
                    [out[k][1], round(errors[k], 7)] if k in errors else [None, None]
                )
            w.writerow(vals)
    Path(name + ".geometry.json").write_text(json.dumps(stats, indent=1) + "\n")


for name in sys.argv[1:]:
    run(name)
