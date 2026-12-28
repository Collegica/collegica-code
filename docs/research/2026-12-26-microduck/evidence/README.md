# Repeat the test

Linux, four processor cores, no graphics card, about five minutes of computer time after
the downloads. We have not tried a Mac or Windows computer.

## 1. Fetch the pinned files

```sh
git clone https://github.com/pollen-robotics/microduck && git -C microduck checkout 40f02ee9a4d21d5dd97a4194ff83a688341cf137
git clone https://github.com/pollen-robotics/microduck_rl && git -C microduck_rl checkout 5cb94acc14fdaeca0e0e2b20e076b18761db0aaf
git clone https://github.com/Rhoban/bam && git -C bam checkout 7aa9bb8c2d6d926fb60972e3de121893a3d7d6ec
mkdir brains
for b in alpha_stand alpha_walking alpha_sitstand; do
  git -C microduck show bb29428d40ba492ce5241ec7e9e2fc980f2a039c:policies/$b.onnx > brains/$b.onnx
done
sha256sum brains/*.onnx
```

The three sums should be:

```text
c6c40e35e726eabd803d633e090d112994f469921152448367953fbaf9799bc8  alpha_sitstand.onnx
1569268713e40deea795dd2922dba50d3621e15a872855408b6b1b125b1c094b  alpha_stand.onnx
e36332d383997d51401897734cd3e79cf5038406feddb18b4d57ecfb141daa6c  alpha_walking.onnx
```

## 2. Install

Python 3.12 with [requirements.txt](requirements.txt), and the `bam` folder on the Python path.

```sh
python3 -m venv venv && . venv/bin/activate && pip install -r requirements.txt
export PYTHONPATH=$PWD/bam MICRODUCK=$PWD/microduck MICRODUCK_RL=$PWD/microduck_rl BRAINS=$PWD/brains
export OMP_NUM_THREADS=1
```

## 3. Check, then run

From this folder. Stop if any check fails.

```sh
python checks.py                       # compare with results/checks.txt
python run.py main.json                # results/main.txt, under a minute
python run.py variants.json no-delay simple-servos simple-servos-no-delay no-backlash
python extras.py extras.json           # speeds and head start
python getup.py getup.json             # getting up in the maker's order
```

On the same machine `main.json` repeats byte for byte. On another processor the last digits
may differ, and a run that sits on the 1.20 m mark may change sides.

For the August body, check out `1e79c29c97d8b38aee9eefde77a545860ba7658e` of `microduck_rl` in a second folder and set
`BODY` to its `src/mjlab_microduck/robot/microduck`. Keep `MICRODUCK_RL` as it was.

## 4. The maker's own program

This builds and runs Pollen's software. `offline.py` runs a command with no network except
the computer's own loopback, so nothing can be reported or downloaded. It needs to run as
root or in a user namespace. We build only `robotd` and `robotctl`. Usage reporting is in a third
program, `updaterd`, which we never build.

```sh
(cd $MICRODUCK && cargo build --locked -p robotd -p robotctl)
export ORT_DYLIB_PATH=$(python -c "import onnxruntime,glob;print(glob.glob(onnxruntime.__path__[0]+'/capi/libonnxruntime.so*')[0])")
for i in 0 1 2 3 4; do python offline.py python program.py $i program; done
PLAN="ask-0.20:0.20,ask-0.40:0.40,push-off:0.30,~then-0.15:0.15" python offline.py python program.py 0 program-extra
```

## 5. Figures and films

`plots.py`, `mesh_figure.py` and `render.py` make the chart, the bracket drawing and the
films. `compare_meshes.py` compares the volunteer's September copies with the current
meshes; its output is `results/meshes.txt`.

## Reading the results

| File | Holds |
|---|---|
| `main.json`, `main-paths.json` | 50 main runs, and where the body was 50 times a second |
| `variants.json`, `extras.json` | Comparisons and speeds, 10 runs each |
| `august-body.json`, `august-body-extras.json` | The same with the August body. `main` in this file means the main set-up on that body |
| `program/run-N.json` | One session with the maker's program: get up, stand, two walks |
| `program/health-N.txt` | What the maker's own health check said at the end |
| `program/path-N.json` | Time, position, lean, heading and test phase |
| `program-extra/` | Three later sessions with other speeds. The push-off there lasts 8 seconds |
| `getup.json` | Getting up with the standing brain only, and in the maker's order |
| `film/` | The sixth session with the maker's program, and the poses that the get-up film draws |

`forward` is metres along the direction the duck faced when the walk began. `max_tilt` is the
largest lean in degrees. "Fell" means more than 60 degrees at any time.
