"""Set-up B: the maker's own robot program (robotd) driving the maker's simulated body.

Run inside a network namespace with only loopback, so nothing can leave the machine.
Usage: program.py RUN OUTDIR   (set PLAN for other walks, e.g. "a:0.3,~b:0.15"; ~ means no pause before it.
MICRODUCK, MICRODUCK_RL, BRAINS, ORT_DYLIB_PATH in the environment)
"""
import json, math, os, socket, subprocess, sys, threading, time
from pathlib import Path
run, out = int(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
servo_walk = os.environ.get("WALK", "alpha_walking"); servo_stand = os.environ.get("STAND", "alpha_stand")
duck, rl, brains = (Path(os.environ[k]) for k in ("MICRODUCK", "MICRODUCK_RL", "BRAINS"))
st = Path(f"/tmp/duck{run}"); st.mkdir(exist_ok=True); port = 7801 + run
PLAN = [(n.lstrip("~"), float(v), n[0] == "~") for n, v in (p.split(":") for p in os.environ.get("PLAN", "walk:0.15,walk-fast:0.30").split(","))]
def pth(n): return "none" if n == "none" else str(brains / f"{n}.onnx")
(st / "robotd.toml").write_text(f'''[policy]
enabled = true
walk = "{pth(servo_walk)}"
stand = "{pth(servo_stand)}"
sitstand = "{pth('alpha_sitstand')}"
ground_pick = "none"
kick_left = "none"
kick_right = "none"
roulade = "none"
''')
env = dict(os.environ, DUCK_RUNTIME_DIR=str(st), DUCK_IDENTITY=f"duck-{run}", RUST_LOG="info",
           MICRODUCK_TELEMETRY="0", DO_NOT_TRACK="1", PYTHONPATH=str(rl / "src"))
sock = st / "duck.sock"; sock.unlink(missing_ok=True)
scene = rl / "src/mjlab_microduck/robot/microduck/scene_backlash.xml"
body = subprocess.Popen([sys.executable, "-m", "mjlab_microduck.sim.body_server", "--port", str(port), "--headless",
                         "--keyframe", "SIT", "--scene", str(scene)], env=env, stdout=open(out / f"body-{run}.log", "w"), stderr=subprocess.STDOUT)
for _ in range(100):
    try: c = socket.create_connection(("127.0.0.1", port)); break
    except OSError: time.sleep(0.1)
prog = subprocess.Popen([str(duck / "target/debug/robotd"), "--sim", f"127.0.0.1:{port}", "--params", str(st / "robotd.toml"),
                         "--socket", str(sock)], env=env, stdout=open(out / f"robotd-{run}.log", "w"), stderr=subprocess.STDOUT)
f = c.makefile("rw"); f.write(json.dumps({"op": "hello", "protocol": 1, "joints": 15}) + "\n"); f.flush(); f.readline()
rows, stop, phase, poses = [], False, ["wait"], []
def watch():
    while not stop:
        f.write('{"op":"read"}\n'); f.flush(); r = json.loads(f.readline()); w, x, y, z = r["imu"]["quat"]
        tilt = math.degrees(math.acos(max(-1, min(1, -r["imu"]["gravity"][2]))))
        rows.append((time.perf_counter(), r["sim_time"], *r["trunk"], tilt, math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)), phase[0]))
        if os.environ.get("POSES") and phase[0] == "rise": poses.append((r["sim_time"], r["trunk"], r["imu"]["quat"], r["positions"]))
        time.sleep(0.02)
threading.Thread(target=watch, daemon=True).start()
def ask(method, params):
    s = socket.socket(socket.AF_UNIX); s.settimeout(5); s.connect(str(sock)); g = s.makefile("rw")
    g.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}) + "\n"); g.flush(); a = json.loads(g.readline()); s.close(); return a
def ctl(*a):
    return subprocess.run([str(duck / "target/debug/robotctl"), "--robot-socket", str(sock), *a], capture_output=True, text=True, env=env).stdout
def drive(name, vx, go_on=False, secs=8):
    if not go_on: phase[0] = "before-" + name; time.sleep(2)
    phase[0] = name
    s = socket.socket(socket.AF_UNIX); s.connect(str(sock)); g = s.makefile("w")
    for _ in range(secs * 10):
        g.write(json.dumps({"jsonrpc": "2.0", "method": "robot.move", "params": {"vx": vx, "vy": 0.0, "vyaw": 0.0}}) + "\n"); g.flush(); time.sleep(0.1)
    s.close()
try:
    for _ in range(100):
        if sock.exists(): break
        time.sleep(0.1)
    time.sleep(2)
    phase[0] = "rise"; enabled = ask("robot.enable", {"on": True}); time.sleep(10)
    phase[0] = "stand"; time.sleep(30)
    for n, v, go_on in PLAN: drive(n, v, go_on)
    phase[0] = "after"; time.sleep(2)
    health = ctl("health"); status = ctl("health", "--json")
finally:
    stop = True; time.sleep(0.1)
    for p in (prog, body):
        p.terminate()
        try: p.wait(5)
        except subprocess.TimeoutExpired: p.kill()
res = dict(run=run, walk=servo_walk, stand=servo_stand, enabled=enabled.get("result"))
wall = rows[-1][0] - rows[0][0]; res["sim_seconds_per_real_second"] = (rows[-1][1] - rows[0][1]) / wall
def part(n): return [r for r in rows if r[7] == n]
up = lambda r: r[4] > 0.095 and r[5] < 30
r = part("rise"); t0 = r[0][1]; res["rise"] = dict(passed=all(up(x) for x in r if x[1] - t0 >= 6), up_at=max([x[1] - t0 for x in r if not up(x)], default=0), max_tilt=max(x[5] for x in r))
r = part("stand"); res["stand"] = dict(passed=all(up(x) for x in r), seconds=r[-1][1] - r[0][1], max_tilt=max(x[5] for x in r), moved=math.dist(r[0][2:4], r[-1][2:4]))
for n, v, _ in PLAN:
    r = part(n); a, b = r[0], r[-1]; dx, dy = b[2] - a[2], b[3] - a[3]; co, si = math.cos(a[6]), math.sin(a[6]); fwd = co * dx + si * dy
    fell = max(x[5] for x in rows if x[7] in (n, "before-" + n, "after")) > 60
    res[n] = dict(passed=not fell and v * 4 <= fwd <= v * 12, fell=fell, forward=fwd, sideways=-si * dx + co * dy, seconds=b[1] - a[1])
(out / f"health-{run}.txt").write_text(health); (out / f"health-{run}.json").write_text(status)
json.dump(res, open(out / f"run-{run}.json", "w"), indent=1); json.dump([r[1:] for r in rows], open(out / f"path-{run}.json", "w"))
if poses: json.dump(poses, open(out / f"poses-{run}.json", "w"))
print(json.dumps(res))
