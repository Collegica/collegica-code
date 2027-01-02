set -eu
D=$PWD
: > conversions.txt
cd "$VIRTUAL_ENV"
for src in Duplex_A_20110907 Clinic_Architectural Clinic_Structural Clinic_HVAC 1807_EP_AR_v18; do
  for fmt in glb obj ifc svg; do
    opt=""
    if [ "$fmt" = obj ]; then opt=--use-element-guids; fi
    /usr/bin/time -l ./IfcConvert -y $opt "$src.ifc" "$src.out.$fmt" > "$src.$fmt.log" 2> "$src.$fmt.time" && rc=0 || rc=$?
    echo "$src $fmt $rc $(awk '/ real /{print $1}/maximum resident/{print $1}' "$src.$fmt.time" | xargs)" >> "$D/conversions.txt"
  done
done
