#!/bin/bash
# Pause the user-facing apps, replay recordings in CARLA 1.0 to save stills (no model), then always restore.
set -u
D=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1   # this folder, plus the CARLA wheel copied from the image
label=${1-shots}
if [ "$#" -gt 1 ] || ! [[ "$label" =~ ^shots(-[[:alnum:]_][[:alnum:]_.-]*)?$ ]]; then
  echo "provide one unused replay label: shots or shots-<name>" >&2; exit 1
fi
OUT=$D/out/$label
if [ -L "$D/out" ] || [ -e "$OUT" ] || [ -L "$OUT" ]; then
  echo "replay output already exists or is a symlink: $OUT" >&2; exit 1
fi
# containers to stop while the simulator runs, and to start again afterwards
network_id= carla_id= client_id=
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
  cleanup_failed=0
  echo "--- cleanup"
  [ -z "$client_id" ] || cleanup_do "remove $client_id" docker rm -f "$client_id"
  [ -z "$carla_id" ] || cleanup_do "remove $carla_id" docker rm -f "$carla_id"
  [ -z "$network_id" ] || cleanup_do "remove network $network_id" docker network rm "$network_id"
  for c in "${stopped[@]}"; do cleanup_do "restart $c" docker start "$c"; done
  if [ "$status" -eq 0 ] && [ "$cleanup_failed" -ne 0 ]; then status=1; fi
  exit "$status"
}
trap restore EXIT
trap 'exit 143' TERM
mem() { awk '/MemAvailable/{printf "%.1f", $2/1048576}' /proc/meminfo; }
used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits) || { echo "GPU probe failed"; exit 1; }
[[ "$used" =~ ^[0-9]+$ ]] || { echo "invalid GPU probe"; exit 1; }
[ "$used" -gt 1000 ] && { echo "GPU busy: $used MiB"; exit 1; }
mkdir -p -- "$D/out" || exit $?
if ! mkdir -- "$OUT"; then
  echo "replay output already exists or cannot be reserved: $OUT" >&2; exit 1
fi
chmod 777 "$OUT" || exit $?
PAUSE=$(docker ps --no-trunc --format '{{.ID}} {{.Names}}') || exit $?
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
carla_id=$(docker run -d --name col9-carla --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network "$network_id" --network-alias carla \
  --memory 10g --memory-swap 10g --cpus 14 -v "$D"/nvidia_icd.json:/etc/vulkan/icd.d/nvidia_icd.json:ro \
  -v "$D"/out/main/recorder:/replay:ro carlasim/carla:1.0 ./CarlaUnreal.sh -RenderOffScreen -nosound -quality-level=Low) || exit $?
[ -n "$carla_id" ] || exit 1
client_id=$(docker run -d --name col9-client --network "$network_id" -v "$D":/col9:ro -v "$D"/out/main:/run:ro -v "$OUT":/shots python:3.10-slim sleep 1800) || exit $?
[ -n "$client_id" ] || exit 1
docker exec "$client_id" pip install -q --root-user-action=ignore --no-index --no-deps /col9/carla-1.0-cp310-cp310-linux_x86_64.whl || exit $?
docker exec "$client_id" python -u /col9/ready.py || exit $?
timeout 420 docker exec "$client_id" python -u /col9/shots.py
status=$?
echo "shots exit: $status"
exit "$status"
