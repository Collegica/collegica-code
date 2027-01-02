import bpy, addon_utils, sys, pathlib, os

root = pathlib.Path(os.environ["VIRTUAL_ENV"])
sys.path.insert(0, str(root / "extra"))
repo = bpy.context.preferences.extensions.repos["User Default"]
print(repo.module, repo.directory)
assert pathlib.Path(repo.directory).is_relative_to(root)
folder = pathlib.Path(repo.directory)
folder.mkdir(parents=True, exist_ok=True)
if not (folder / "bonsai").exists():
    (folder / "bonsai").symlink_to(root / "bonsai")
import bonsai

detect = bonsai.is_registering
bonsai.is_registering = lambda: True
addon_utils.enable("bl_ext.user_default.bonsai", default_set=True)
bonsai.is_registering = detect
src = root / sys.argv[1]
print(bpy.ops.bim.load_project(filepath=str(src), should_start_fresh_session=False))
print(len(bpy.data.objects))
import bonsai.tool as tool, ifcopenshell.util.element as element, csv

with open(root / (src.stem + ".schedule.csv"), "w") as stream:
    writer = csv.writer(stream)
    for p in tool.Ifc.get().by_type("IfcProduct"):
        q = element.get_psets(p, qtos_only=True)
        writer.writerow(
            [
                p.GlobalId,
                p.is_a(),
                p.Name,
                len(element.get_psets(p, psets_only=True)),
                len(q),
                q.get("GSA Space Areas", {}).get("GSA BIM Area"),
            ]
        )
print("Scheduled", len(tool.Ifc.get().by_type("IfcProduct")))
print(bpy.ops.bim.save_project(filepath=str(src.with_suffix(".saved.ifc"))))
