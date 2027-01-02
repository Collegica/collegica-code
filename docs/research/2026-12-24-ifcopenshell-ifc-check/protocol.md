# Frozen before measurement · 24 December 2026

All five pinned files. Compare IFC product (GlobalId, concrete class) multisets,
schema, length scale and effective property/quantity values (ignore STEP ids)
on IFC saves. Require equality. Compare converter meshes by product identity
to world-space Python meshes, allowing only spaces and openings to disappear.
List represented products without meshes. Require each min/max coordinate
within 0.001 m after axis and unit normalization. Count triangles per instance.
Compare SVG plan spans to XY extents with the same tolerance, flag different
selection. Report time and peak resident memory, no performance cutoff.

For closed meshes (each welded edge twice in opposite directions), compute
area and volume. Compare flat-bottom space floor areas and single extrusion
volumes without openings to corresponding stored values and ifc5d net
quantities where available. Require relative error <=1% of direct measure.
Do not equate skin with whole wall or total surface with floor area.
Validation passes separately at zero default validation errors and every
wall having a Name in our own IDS. Missing evidence is unverified.
