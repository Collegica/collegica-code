while read -r hash file; do
  /usr/bin/time -l bash blender.sh "$file" > "$VIRTUAL_ENV/$file.bonsai" 2>&1
  echo "$file exit $?"
  grep -E 'finished in|Scheduled|maximum resident| real |Error:' "$VIRTUAL_ENV/$file.bonsai" | tail -10
done < inputs.sha256
