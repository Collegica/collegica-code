#!/bin/sh
# Mesh size and large-displacement study on the fixture wings. OUT holds the STEP files.
# Two jobs at a time, two threads each. Not part of the pass or fail rule.
OUT=$1; export OMP_NUM_THREADS=2
run() { python wingcheck.py "$OUT/$1.step" --out "$OUT/sens/$1-$2$3" --size "$2" $3 > /dev/null; }
run short 8 & run short 6 & wait
run short 5 & run short 4 & wait
run long 13 & run long 11 & wait
run long 8 & run short 6 --nlgeom & wait
run long 11 --nlgeom
