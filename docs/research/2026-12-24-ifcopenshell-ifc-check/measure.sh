while read -r hash file; do
  python measure.py "${file%.ifc}" || exit 1
done < inputs.sha256
