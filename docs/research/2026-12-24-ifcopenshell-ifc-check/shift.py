"""Write a copy of the Esplanades model with its 14.3 m height offset removed, for the SVG test."""
import os
from pathlib import Path
import ifcopenshell
from ifcopenshell.util.placement import get_local_placement

root = Path(os.environ["VIRTUAL_ENV"])
m = ifcopenshell.open(str(root / "1807_EP_AR_v18.ifc"))
for e in m.by_type("IfcSite") + m.by_type("IfcBuilding"):
    point = e.ObjectPlacement.RelativePlacement.Location
    x, y, z = point.Coordinates
    if abs(z) > 1:
        print(e.is_a(), "height", z, "-> 0 (mm)")
        point.Coordinates = (x, y, 0.0)
for s in m.by_type("IfcBuildingStorey"):
    print(s.Name, "listed", s.Elevation, "placed", get_local_placement(s.ObjectPlacement)[2, 3])
m.write(str(root / "1807_lowered.ifc"))
