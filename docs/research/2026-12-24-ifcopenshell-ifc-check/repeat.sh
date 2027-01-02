set -eu
D=$PWD
log="$D/structural-repeats.txt"
: > "$log"
work=$(mktemp -d "$VIRTUAL_ENV/repeat.XXXXXX")
cd "$work"
for run in 1 2 3 4 5; do
  python "$D/measure.py" Clinic_Structural
  python "$D/quantities.py"
  echo "$run $(shasum -a 256 quantities.csv | cut -d' ' -f1) $(awk -F, 'NR>1 {n[$4]++; bad[$4]+=1-$8} END {print n["NetVolume"], bad["NetVolume"]+0, n["NetSurfaceArea"], bad["NetSurfaceArea"]+0}' quantities.csv)" >> "$log"
done
# Require byte-for-byte agreement with the structural rows in the main run.
expected=$(awk -F, 'NR==1 || $1=="Clinic_Structural"' "$D/quantities.csv" | shasum -a 256 | cut -d' ' -f1)
awk -v digest="$expected" '$2 != digest {bad=1} END {exit (bad || NR != 5)}' "$log"
