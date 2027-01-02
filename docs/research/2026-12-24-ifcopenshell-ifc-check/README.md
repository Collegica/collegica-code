# Checking five public IFC files · 24 December 2026

CPU only. First run on Apple Silicon macOS, repeated on Linux on
[2 January 2027](#what-the-second-look-found--2-january-2027). The [rules](protocol.md)
were committed before the measurements. No uploads or paid services. This
folder contains measurements and small text excerpts. The input models
and their converted or re-saved copies stay outside version control.

## Sources and rights verified

[buildingSMART sample repository](https://github.com/buildingsmart-community/Community-Sample-Test-Files/tree/9246c02f479e39f928ce11545f89c9b53023a932).
All five are IFC2X3. File names and SHA-256 digests are in [inputs.sha256](inputs.sha256).
Each row uses the [Creative Commons Attribution 4.0 licence](https://creativecommons.org/licenses/by/4.0/).
We left inputs unchanged, extracted values, triangulated and converted geometry,
made schedules, and re-saved IFC copies. The article's cover is our
own illustration of A102 using the site's seven-dot Collegica mark.

| Source folder licence statement | Files | Credit | Licence |
|---|---|---|---|
| [Duplex Apartment](https://github.com/buildingsmart-community/Community-Sample-Test-Files/blob/9246c02f479e39f928ce11545f89c9b53023a932/IFC%202.3.0.1%20%28IFC%202x3%29/Duplex%20Apartment/README.md) | Duplex_A_20110907 | BSI (2020) “Duplex Apartment Test Files,” buildingSMART International | CC BY 4.0 |
| [Medical-Dental Clinic](https://github.com/buildingsmart-community/Community-Sample-Test-Files/blob/9246c02f479e39f928ce11545f89c9b53023a932/IFC%202.3.0.1%20%28IFC%202x3%29/Medical-Dental%20Clinic/README.md) | Clinic_Architectural, Clinic_Structural, Clinic_HVAC | BSI (2020) “Medical-Dental Test Files,” buildingSMART International | CC BY 4.0 each |
| [Esplanades](https://github.com/buildingsmart-community/Community-Sample-Test-Files/blob/9246c02f479e39f928ce11545f89c9b53023a932/IFC%202.3.0.1%20%28IFC%202x3%29/Esplanades/readme.md) | 1807_EP_AR_v18 | © Esplan | CC BY 4.0 |

## Reproduce

Use a fresh checkout, Python 3.13 on macOS arm64 and GitHub CLI.
The working directory below is this research directory. Allow several GB
for the local environment and intermediate files. The commands rewrite
result files. [Install excerpts and release hashes](install.txt) and
[Python versions](requirements.txt) record the environment. The two ZIPs
are from the [official releases](https://github.com/IfcOpenShell/IfcOpenShell/releases).

```bash
set -e
D=$PWD
df -h .
python3.13 -m venv .venv
source .venv/bin/activate
pip install --no-cache-dir -r requirements.txt
(
  cd "$VIRTUAL_ENV"
  gh release download ifcconvert-0.9.0post1 -R IfcOpenShell/IfcOpenShell -p '*macosm164.zip'
  gh release download bonsai-0.9.0post1 -R IfcOpenShell/IfcOpenShell -p '*313*macos*zip'
  grep '  .*zip$' "$D/install.txt" | shasum -a 256 -c -
  unzip -q 'ifcconvert*.zip'
  unzip -q 'bonsai*.zip'
  pip install --no-deps --no-cache-dir --target extra bonsai/wheels/*.whl
  python "$D/fetch.py" > fetched.txt
  diff "$D/inputs.sha256" fetched.txt
)
bash convert.sh
bash measure.sh
python names.py
bash batch.sh > bonsai.txt
python compare.py out saved
python geometry.py Duplex_A_20110907 Clinic_Architectural Clinic_Structural Clinic_HVAC 1807_EP_AR_v18
python quantities.py
python sensitivity.py
bash repeat.sh
python audit.py
```

## Verified results and limits

- [Audit](audit.json) checks raw A102 records, the schedule identifiers and
  classes, both save routes and the conversion thresholds. [Bonsai](bonsai.txt)
  ran via Blender 5.2.6's bpy module. Unmodified registration first failed
  accessing preferences ([errors](registration.txt)). In blender.py we
  return true from Bonsai's registration detector only during add-on enabling
  so it skips loading user templates before preferences exist. Restore the
  original function before invoking the load and save operators. No edits
  to the packaged files. We generated CSV schedules through the loaded
  model's API. Their counts and one room's value appear in the audit.
  The graphical interface and built-in schedule export remain unverified.
- Per-file *.stats.json gives concrete product counts, scales to SI,
  wall counts including subtypes, elapsed seconds and process peak RSS
  in bytes at each stage. Peak RSS is cumulative. [Conversions](conversions.txt)
  gives source, format, exit code, seconds and peak RSS bytes. Jobs overlapped.
  The [IfcConvert](https://docs.ifcopenshell.org/ifcconvert/usage.html)
  structural SVG failed without a specific diagnostic in the [log tail](structural-svg-tail.txt).
  Esplanades SVG contained styles but no plan. No measured SVG storey
  matched both overall visible spans within 1 mm, because the default SVG
  contains only spaces. See the second look below.
- *.geometry.json gives world spans in metres after removing spaces and
  openings, per-storey SVG path spans, and maximum per-product coordinate
  differences. Model CSVs include every product, its representation flag,
  triangles, closed surface and enclosed volume, then triangle counts and
  largest absolute bounding-box endpoint error in mm per export. Blanks
  mean unavailable. OBJ used --use-element-guids. We decoded GLB node
  UUIDs, applied each instance matrix and mapped Y-up back to Z-up.
  All matched objects passed. The one represented product without a
  Python mesh is a curve grid. Agreement cannot prove geometric fidelity
  when the tools share a kernel.
- [Quantity comparisons](quantities.csv) use signed percent relative to
  direct geometry. [Summary](quantities.json) entries are compared count,
  count outside 1%, maximum absolute percent. Weld to a micrometre grid,
  require one edge in each direction, sum triangle areas and signed
  tetrahedral volumes, and use horizontal bottom faces within a micrometre
  of minimum Z for floor area. This screen cannot detect every invalid solid.
  Use [ifc5d](https://github.com/IfcOpenShell/IfcOpenShell/tree/v0.9.0/src/ifc5d)
  IFC4QtoBaseQuantities on eligible IFC2X3 objects without writing results
  back. Convert with each project's area and volume units. Component sums
  and GSA BIM Area are candidate comparisons. The files do not state their
  measurement conventions. The second look below infers one for GSA BIM Area.
  See also the structural repeat test.
- *.out.diff.json and *.saved.diff.json compare IfcConvert and Bonsai
  respectively against the source using get_psets, including inherited
  quantities and properties. All ten comparisons passed. We ignore internal
  id keys. Same-name entries can collapse. Attribute-level changes outside
  the tested fields and serialized byte order are outside this check.
- *.validation.json contains [default validator](https://docs.ifcopenshell.org/autoapi/ifcopenshell/validate/index.html)
  statements without EXPRESS rules. [Our IDS](walls.ids) and [results](names.json)
  give applicable count and failed identifiers per file. An initial exact
  IFCWALL filter omitted standard walls. We added IFCWALLSTANDARDCASE
  and checked coverage against all wall subtypes. HVAC had no applicable walls.
  No buildingSMART service submission, agent test or Windows run.
  [geoBIM Desktop](https://desktop.geobim.app/) 1.0.1 needs Windows and
  DirectX 12. Its 3D Tiles metadata, units, identity and distances remain
  unverified. This experiment supplies source measurements for separate
  image-to-3D work. Toronto massing and construction timelapse use different
  inputs and were outside this check.

## Esplanades area properties

On 24 December 2026 we reran the pinned Esplanades measurement on the
CPU and checked that all earlier quantity rows for this file reproduced
byte for byte. The other four models retain their previous results.
The first pass looked only at quantity sets for stored floor areas.
The added comparison reads the text property AR_Ruum / 120_Pindala
directly from the IFC by space GlobalId. We interpret plain decimal
commas as numbers in the project area unit (m²). This is an assumption
about a text field. [Raw values and differences](esplanades-areas.csv)
retain all 285 entries, including the 12 outside this format with blank
candidate and difference fields. Of 273 matched values, 263 passed the
original 1% rule. All 273 were within 0.05 m², a supplementary rounding
check that does not replace the frozen rule.

## Article artwork

The cover was drawn locally on the CPU with Pillow and NumPy, using the macOS
Georgia and Arial fonts and the Collegica mark. Run `python make_hero.py` on macOS.
It renders at 3548 × 1774 and downsamples to 1774 × 887 and 900 × 450 JPEGs. The
furniture is illustrative. The two area labels come from the A102 audit. The plan of
A102 in the article is an original SVG, drawn to scale from the room and wall
dimensions in the file.

## Structural repeat test · 24 December 2026

The original two-beam finding did not reproduce. The comparison rules
and hashes are unchanged. The revised measure.py pins both geometry
iterators to one thread. In ifc5d 0.9.0, create_iterators reads
multiprocessing.cpu_count(). We override that call only for the duration
of quantify, assert that the override was used, and record the setting
in the stats. We reran the measurement and quantity steps for all five
files. The original conversion and Bonsai runs remain separate.

[sensitivity.py](sensitivity.py) holds the eligible set and reference mesh
measurements fixed and starts a fresh process for each ifc5d run. The
[observed counts and identifiers](thread-study.csv) show 11 of 218 net
volumes and 12 of 94 net surface areas outside 1% on every one-thread
run, with identical identifiers per measure. At ten threads we observed
1, 1, 1, 2, 1 volume exceptions and 3, 1, 2, 4, 1 surface exceptions.
The ten-thread rows document variability. Their exact values are not
expected to repeat. These runs do not isolate an internal cause.

[repeat.sh](repeat.sh) also rebuilds the structural meshes in each process.
[Each result](structural-repeats.txt) gives run number, SHA-256 of the
structural-only quantities.csv including its header, volume count and
exceptions, then surface count and exceptions.
All five rebuilds matched the main structural CSV byte for byte.

## What the second look found · 2 January 2027

An independent review of the draft found two explanations missing or wrong.
These checks came after the first results, so they are not part of the frozen rules.

[independent.py](independent.py) reads the IFC text with the Python standard
library and NumPy, without IfcOpenShell. Run it after quantities.py.
Its [results](independent.json):

- **Stored room areas.** In the duplex and the clinic architecture file, GSA BIM
  Area is the room outline grown to the middle of each touching wall. For A102 the
  calculation gives 30.14164524999990 m² and the file stores 30.14164524999992.
  Among rooms with a single upright extruded outline, all 17 in the duplex and
  225 of 264 in the clinic agree within 0.1%, and 17 and 255 within 1%. A few walls
  are stored as loose faces, including the duplex party wall. We use their plan boxes.
  Before we did, four duplex bedrooms came out 6.9% low. We did not explain the
  nine clinic rooms outside 1%. The rule is an inference from geometry. We found no
  property in the files that names it.
- **The same label in two files.** 247 room numbers are unique and have such an
  outline in both clinic files. 244 have the same floor within 1%. In all 244 the
  stored areas differ by more than 1%.
- **Beams.** 94 beams share one cross-section made of lines and arcs. Against its exact area
  times length, our mesh volumes are 0.106% high. For the 11 volumes flagged at one
  thread, ifc5d is 1.45% to 5.20% high. The cause is unknown.

**IfcConvert's defaults.** The help text of the tested build says that SVG output
"defaults to IfcSpace to be included" and that the default for other formats is
`--exclude=entities IfcOpeningElement IfcSpace`. The default SVG spans equal the
extents of the spaces on all three drawn levels of the duplex and the clinic. On Linux we ran:

| Input | Options after the output name | Result |
|---|---|---|
| Duplex | `--exclude entities IfcOpeningElement` (GLB) | 236 objects, 21 spaces |
| Esplanades | the same | 2,243 objects, 285 spaces |
| Duplex | `--exclude entities IfcOpeningElement IfcSpace` (SVG) | foundation 8.800 × 17.800, level 1 8.850 × 17.850, level 2 8.800 × 17.800 m |
| Clinic structure | the same | exit 0, three levels drawn |
| Esplanades | the same | exit 0, still empty |
| Esplanades | `--section-height-from-storeys` (SVG) | two levels drawn, "5.korrus" and "Katus" |

In the last drawing, the group named 5.korrus (fifth floor) holds the 50 spaces of
1.korrus (first floor), and Katus (roof) holds the 60 spaces of 2.korrus, matched by
GlobalId. The storeys' Elevation values run from -1.2 to 17.0 m, while their
placements are 14.3 m higher, from one coordinate of the site's position.
[shift.py](shift.py) sets that coordinate to 0 in a copy. The default SVG command then
draws all five floors with 50, 60, 60, 60 and 55 spaces, each under its own name.

**Repeat on Linux.** Ubuntu x86_64, four logical CPUs, Python 3.13, the official
IfcConvert and Bonsai 0.9.0post1 Linux builds, and ifcopenshell 0.9.0.post1, ifc5d
0.9.0, ifctester 0.9.0 and bpy 5.2.6 from PyPI. We ran the same scripts on the same
hashed inputs, with the shell wrappers replaced for Linux, and a small stand-in for
svgpathtools that measures the lines and circular arcs in these drawings. Conversion exit codes, all geometry summaries,
quantity counts, validation counts, wall names, both sets of saved-file comparisons
and the audit matched the Mac results. No quantity changed sides of the 1% line. The
largest change in any percentage difference was 0.041 points. One thread flagged the
same 11 volumes and 12 surface areas in five runs. At ten threads, five runs flagged
1, 0, 2, 1, 2 volumes and 2, 0, 2, 2, 2 surface areas.
