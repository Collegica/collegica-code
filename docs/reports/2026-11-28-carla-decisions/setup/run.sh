#!/bin/bash
# Usage: run.sh <out-name> [drive.py arguments, repeated per "--" separated batch]
# Pauses the user-facing apps, runs CARLA 1.0 and the client on a private network, then always restores.
set -u
D=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1   # this folder, plus the CARLA wheel copied from the image
if [ "$#" -eq 0 ] || ! [[ "$1" =~ ^[[:alnum:]_][[:alnum:]_.-]*$ ]]; then
  echo "provide a single unused output label" >&2; exit 1
fi
OUT=$D/out/$1; shift
mkdir -p "$D/out" || exit $?
if ! mkdir "$OUT"; then
  echo "output label already exists or cannot be created: $OUT" >&2; exit 1
fi
# containers to stop while the simulator runs, and to start again afterwards
OLLAMA=${OLLAMA:-ollama}   # name of a running Ollama container (here it listens on port 18000)
network_id= carla_id= client_id= ollama_id= child= connected=0
stopped=()
cleanup_do() {
  label=$1; shift
  if ! "$@" >/dev/null; then
    echo "cleanup failed: $label" >&2
    cleanup_failed=1
  fi
}
restore() {
  status=$?
  trap - EXIT
  trap '' TERM
  if [ -n "$child" ]; then
    # The batch is the only background job owned by this shell.
    if [ "$(jobs -pr)" = "$child" ]; then kill -KILL %+ 2>/dev/null || :; fi
    wait "$child" 2>/dev/null || :
  fi
  cleanup_failed=0
  echo "--- cleanup"
  if [ -n "$carla_id" ]; then
    cleanup_do "create recorder directory" mkdir -p "$OUT/recorder"
    if recorder_tmp=$(mktemp -d "$OUT/.recorder-tmp.XXXXXXXX"); then
      if docker cp "$carla_id:/tmp/." "$recorder_tmp" >/dev/null; then
        files=("$recorder_tmp"/*.log)
        if [ -e "${files[0]}" ]; then
          for file in "${files[@]}"; do
            cleanup_do "save recorder log ${file##*/} (destination must not exist)" ln "$file" "$OUT/recorder/"
          done
        fi
      else
        echo "cleanup failed: copy recorder logs from $carla_id" >&2
        cleanup_failed=1
      fi
      cleanup_do "remove recorder temporary directory" rm -rf "$recorder_tmp"
    else
      echo "cleanup failed: create recorder temporary directory" >&2
      cleanup_failed=1
    fi
  fi
  [ "$connected" = 0 ] || cleanup_do "disconnect $ollama_id from $network_id" docker network disconnect "$network_id" "$ollama_id"
  [ -z "$client_id" ] || cleanup_do "remove $client_id" docker rm -f "$client_id"
  [ -z "$carla_id" ] || cleanup_do "remove $carla_id" docker rm -f "$carla_id"
  [ -z "$network_id" ] || cleanup_do "remove network $network_id" docker network rm "$network_id"
  for c in "${stopped[@]}"; do cleanup_do "restart $c" docker start "$c"; done
  if [ "$status" -eq 0 ] && [ "$cleanup_failed" -ne 0 ]; then status=1; fi
  exit "$status"
}
trap restore EXIT
trap 'echo "interrupted or memory guard triggered" >&2; exit 143' TERM
mem() { awk '/MemAvailable/{printf "%.1f", $2/1048576}' /proc/meminfo; }
used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits) || { echo "GPU probe failed"; exit 1; }
[[ "$used" =~ ^[0-9]+$ ]] || { echo "invalid GPU probe"; exit 1; }
[ "$used" -gt 1000 ] && { echo "GPU busy: $used MiB"; exit 1; }
PAUSE=$(docker ps --no-trunc --format '{{.ID}} {{.Names}}') || exit $?
chmod 777 "$OUT"
echo "before: $(mem) GiB available"
while read -r id name; do
  [ -n "$id" ] || continue
  if [[ "$name" =~ ${PAUSE_REGEX:-^$} ]]; then
    docker stop "$id" >/dev/null || exit $?
    stopped+=("$id")
  fi
done <<< "$PAUSE"
sleep 10; echo "after pause: $(mem) GiB available"
awk -v m="$(mem)" 'BEGIN{exit !(m>=8.5)}' || { echo "below 8.5 GiB guard; not launching"; exit 1; }
network_id=$(docker network create --internal col9net) || exit $?
[ -n "$network_id" ] || exit 1
ollama_id=$(docker inspect --format '{{.Id}}' "$OLLAMA") || exit $?
[ -n "$ollama_id" ] || exit 1
docker network connect --alias ollama "$network_id" "$ollama_id" || exit $?
connected=1
carla_id=$(docker run -d --name col9-carla --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network "$network_id" --network-alias carla \
  --memory 10g --memory-swap 10g --cpus 14 -v "$D"/nvidia_icd.json:/etc/vulkan/icd.d/nvidia_icd.json:ro \
  carlasim/carla:1.0 ./CarlaUnreal.sh -RenderOffScreen -nosound -quality-level=Low) || exit $?
[ -n "$carla_id" ] || exit 1
client_id=$(docker run -d --name col9-client --network "$network_id" -v "$D":/col9:ro -v "$OUT":/out python:3.10-slim sleep 14400) || exit $?
[ -n "$client_id" ] || exit 1
docker exec "$client_id" pip install -q --root-user-action=ignore --no-index --no-deps /col9/carla-1.0-cp310-cp310-linux_x86_64.whl || exit $?
docker exec "$client_id" python -u /col9/ready.py || exit $?
low=0
batch=()
run_batch() {
  [ ${#batch[@]} -gt 0 ] || return 0
  echo "=== ${batch[*]}"
  docker exec -w /col9 "$client_id" python -u drive.py "${batch[@]}" &
  child=$!
  # Monitor from the owning shell. Cancellation must not depend on a
  # watchdog signal interrupting a Bash wait for a hung Docker client.
  while [ "$(jobs -pr)" = "$child" ]; do
    sleep 5 || return $?
    [ "$(jobs -pr)" = "$child" ] || break
    if awk -v m="$(mem)" 'BEGIN{exit !(m<1.2)}'; then
      low=$((low + 1))
      if [ "$low" -ge 3 ]; then
        echo "host memory below 1.2 GiB; stopping" >&2
        return 143
      fi
    else
      low=0
    fi
  done
  wait "$child"; result=$?
  child=
  return "$result"
}
for a in "$@"; do if [ "$a" = "--" ]; then run_batch || exit $?; batch=(); else batch+=("$a"); fi; done
run_batch || exit $?
echo "memory: $(mem) GiB available; $(nvidia-smi --query-gpu=memory.used --format=csv,noheader)"
docker exec "$ollama_id" ollama ps; docker exec "$ollama_id" ollama --version
exit 0
