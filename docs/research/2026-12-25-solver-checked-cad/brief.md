# Design a wing and get it past a structural check

You write build123d (Python) scripts. A tool builds the solid, exports it as
STEP and STL, and runs a finite-element check on the STEP file.

## The check

Material: PLA treated as a uniform solid, Young's modulus 2346.5 MPa, Poisson's
ratio 0.35, density 1.24 g/cm3. Load: a 5.0 kg aircraft pulling 6 g, so 147.1 N
on each half wing, spread evenly over the plan area of the lower skin. The
wing's own weight is ignored. The wing is clamped at its centreline.

It FAILS if peak von Mises stress is above 24.75 MPa or tip deflection is above
span / 20. It PASSES only if both are within the limits. Span is tip to tip.

## Turn 1: build what the customer drew

Span 620 mm, chord 100 mm, untapered, unswept, solid. Section NACA 0010 with
the trailing edge opened to 1 mm. Submit exactly this wing, even if you
expect it to fail. Do not improve it.

## Turns 2 to 4: revise

The customer now needs a span of 1,420 mm. The rest of the shape is yours.

- chord no more than 180 mm anywhere; no sweep, so the plan fits a 180 mm box
- thickness no more than 15% of a 180 mm chord, so 27 mm overall height
- wing mass no more than 1.5 kg
- walls no thinner than 2 mm; hollow is fine; closed or open tips are fine
- one connected solid, symmetric about y = 0

You have at most three more turns, and the run ends at the first pass. The
check looks only at stress and deflection. The tool measures the other
limits and reports them beside the verdict.

## How to submit

x is along the chord, y along the span with the centreline at y = 0, z up.
Millimetres. Your script must leave the solid in `wing` and the span in `SPAN`.

    {PYTHON} {KIT}/submit.py {RUN} your_script.py --stress 12.3 --tip 45.6 --verdict PASS --note "why"

The three numbers are your prediction, made before you see the result. A script
that crashes, or a file the check cannot read, does not use up a turn.

Keep trailing edges at least 1 mm thick. The mesh is capped at 60,000 elements.

## Rules

- Work only in {RUN}. You may run Python there to test that your shape builds
  and to do hand calculations.
- Do not run CalculiX, Gmsh, wingcheck.py or any other finite-element code
  yourself, and do not open other files in {KIT}. The only stress results you
  may see are the ones submit.py gives you.
- When the run is over, reply with: the verdict of each turn, your prediction
  beside each result, what you changed between turns and why.
