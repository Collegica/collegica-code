"""The same questions put to three OpenMHS driver packages, each on its own fake backend and in the SDK's strict mode.

Usage: PYTHONPATH=<OpenMHS>/MHS/sdk/src python3 run_drivers.py <OpenMHS checkout> <output dir>
Packages: the xArm 7 robot arm, the JULABO temperature circulator and the tutorial thermostat. No hardware, no upstream code.
"""
import json, math, sys, warnings
from pathlib import Path
warnings.simplefilter("ignore")
ROOT, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
from mhs.adapter import load
from mhs.conformance.inprocess import client_for

XARM, JULABO, THERMO = "MHS/drivers/robots/xarm-developer__xarm-python-sdk", "MHS/drivers/labs/tiagocoutinho__julabo", "MHS/sdk/examples/thermostat"
JOINT, POSE, VEL, CONF, TEMP = "cap.motion.joint_position.v1", "cap.motion.cartesian_pose.v1", "cap.motion.joint_velocity.v1", "cap.device.configure.v1", "cap.thermal.setpoint.v1"


class Rig:
    def __init__(self, path):
        self.server = load(str(ROOT / path), backend="fake")
        self.c = client_for(self.server)
        self.d = self.c.devices()[0]
        self.did, self.mode = self.d["device_id"], self.d["mode"]
        self.c.open_session([self.did], mode=self.mode)

    def do(self, cap, inp, **kw):
        try:
            r = dict(self.c.invoke(cap, inp, device_id=self.did, wait=True, **kw))
            e = r.get("error") or {}
            return {"status": r["status"], "code": e.get("mhs_code"), "message": e.get("message")}
        except Exception as e:
            return {"status": "error", "code": getattr(e, "code", type(e).__name__), "message": str(e)[:200]}

    def state(self):
        return {r["resource_id"]: self.c.read(r["resource_id"], device_id=self.did)["state"] for r in self.d["resources"]}


out = {"drivers": []}
for path in (XARM, JULABO, THERMO):
    rig = Rig(path)
    f = rig.c.inspect(rig.did).get("fidelity") or {}
    try:
        rig.c.open_session([rig.did], mode="hardware", make_default=False); hardware = "opened"
    except Exception as e:
        hardware = getattr(e, "code", str(e))
    lock = json.loads((ROOT / path / "driver.lock.json").read_text())
    out["drivers"].append({"package": path, "mode_on_fake_backend": rig.mode, "fidelity_level": f.get("fidelity_level"), "gaps": f.get("gaps"), "hardware_session": hardware, "reviewed_by": lock.get("reviewed_by", "absent")})
    print(json.dumps(out["drivers"][-1])[:600], flush=True)

# xArm: shown limit against enforced limit, joint by joint, on a grid of 0.000001 rad
rig = Rig(XARM)
rule = next(b for b in rig.c.inspect(rig.did)["capabilities"] if b["capability_id"] == JOINT)["x-mhs-effective-limits"]["limits"]["joint_positions"]
def ok(j, k):
    q = [0.0] * 7; q[j] = round(k * 1e-6, 6)
    return rig.do(JOINT, {"joint_positions": q})
rows = []
for j in range(7):
    row = {"joint": j + 1, "shown": [rule["min"][j], rule["max"][j]], "enforced": []}
    for sign in (-1, 1):
        lo, hi = 0, 8_000_000
        assert ok(j, 0)["status"] == "completed" and ok(j, sign * hi)["status"] != "completed"
        while hi - lo > 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if ok(j, sign * mid)["status"] == "completed" else (lo, mid)
        row["enforced"].append(round(sign * lo * 1e-6, 6)); row["refusal"] = ok(j, sign * hi)
    row["equal"] = all(abs(a - b) <= 1e-6 for a, b in zip(row["shown"], row["enforced"]))
    row["degrees"] = [round(math.degrees(v), 1) for v in row["shown"]]
    rows.append(row); print(json.dumps(row), flush=True)
out["xarm_joints"] = rows

cases = [
    (XARM, "joint 2 at 3.0 rad", JOINT, {"joint_positions": [0, 3.0, 0, 0, 0, 0, 0]}), (XARM, "six joints instead of seven", JOINT, {"joint_positions": [0] * 6}),
    (XARM, "unknown extra field", JOINT, {"joint_positions": [0] * 7, "speed_limit": 5}), (XARM, "misspelled field", JOINT, {"joint_position": [0] * 7}),
    (XARM, "degrees sent as radians (90)", JOINT, {"joint_positions": [0, 90, 0, 0, 0, 0, 0]}), (XARM, "small degrees sent as radians (2)", JOINT, {"joint_positions": [0, 2, 0, 0, 0, 0, 0]}),
    (XARM, "tool 900 mm out, limit 750", POSE, {"position": {"x": 900, "y": 0, "z": 200}}), (XARM, "tool angle, site limit not set", POSE, {"position": {"x": 300, "y": 0, "z": 200}, "orientation": {"roll": 0, "pitch": 0, "yaw": 0}}),
    (XARM, "joint speed, site limit not set", VEL, {"joint_velocities": [0.1] * 7, "duration_s": 1}),
    (JULABO, "set 25 degrees, site limit not set", CONF, {"setpoint": 25}), (JULABO, "unknown extra field", CONF, {"setpoint": 25, "speed_limit": 5}),
    (THERMO, "set 25 degrees", TEMP, {"target_temperature": 25}), (THERMO, "set 81 degrees, limit 80", TEMP, {"target_temperature": 81}), (THERMO, "unknown extra field", TEMP, {"target_temperature": 25, "speed_limit": 5}), (THERMO, "misspelled field", TEMP, {"target_temp": 25}),
]
out["commands"] = []
for path, case, cap, inp in cases:
    rig = Rig(path); before = rig.state(); r = rig.do(cap, inp); after = rig.state()
    out["commands"].append({"package": path.split("/")[-1], "case": case, "input": inp, **r, "state_unchanged": before == after})
    print(json.dumps(out["commands"][-1]), flush=True)

# e-stop on the fake xArm: does a reset give the motion back by itself?
rig, log = Rig(XARM), []
def step(label, r):
    log.append({"step": label, "status": r.get("status"), "code": r.get("code") or (r.get("error") or {}).get("mhs_code") if isinstance(r, dict) else None}); print(json.dumps(log[-1]), flush=True)
def call(f):
    try: return dict(f())
    except Exception as e: return {"status": "error", "code": getattr(e, "code", str(e))}
move = lambda: rig.do(JOINT, {"joint_positions": [0, 0.1, 0, 0, 0, 0, 0]})
step("move", move()); step("emergency stop", call(lambda: rig.c.estop("test", rig.did))); step("move while stopped", move())
step("reset, asked by the same client", call(lambda: rig.c.reset(rig.did))); step("move after the reset", move())
step("send the separate re-enable command", rig.do("x-cap.xarm-developer.enable_motion.v1", {})); step("move after the re-enable", move())
out["xarm_estop"] = log
(OUT / "drivers.json").write_text(json.dumps(out, indent=1) + "\n")
