#!/bin/sh
# The 100 extra layouts. Added after the first scores were known, so not part of the protocol. Usage: sh extra_layouts.sh POLICY OUTDIR
export MUJOCO_GL=osmesa RAH_MUJOCO_PYTHON=/home/you/tools/mj4.1.0/bin/python
exec /home/you/tools/rah/bin/rah run "$1" --rig mujoco-panda-cameras --task "$(dirname "$0")/task-blocks.json" --jobs 2 --out "$2" --seeds $(seq 2001 2100)
