# Repeat the test

Needs Python 3.13, git and about 1 GB of disk. No graphics card and no account.

```sh
sh fetch.sh                                   # the four pinned upstream folders, into ./up
python3 -m venv venv && venv/bin/pip install -r requirements.txt
venv/bin/python checks.py                     # is the runner wired up right?
venv/bin/python run.py results                # stand, walk, turn: 60 runs, about 15 s on 4 cores
venv/bin/python extras.py results             # stepping, wrong wiring, steering, finer physics
venv/bin/python getup.py results              # lying down to walking
venv/bin/python one_moment.py                 # the knee example in the article
venv/bin/python plots.py results figures      # figures and summary.txt
MUJOCO_GL=egl venv/bin/python render.py walk videos   # needs ffmpeg; also: getup, wrong
```

Run them from this folder. The simulation is deterministic: a second `run.py` on the same
machine gave byte-identical CSV files. Another processor may differ in the last decimals.

`results/csv` keeps the ten main walks and run 0 of the stand and turn tests, one row per
policy step (50 a second). `run.py` writes the other 48 again. The scripts are Collegica's
own (MIT, with the rest of this repository) and copy no upstream code. The model, policies
and motion file are RoboParty's and are fetched, not included.
