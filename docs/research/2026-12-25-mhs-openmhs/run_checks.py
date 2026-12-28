"""Checks 3, 4, 5, 6 and 8 of the OpenMHS article: send bad commands to simulated devices, record what they answer.

Usage: PYTHONPATH=<OpenMHS>/MHS/sdk/src python3 run_checks.py <output dir> [check ...]
Everything runs in one process. The devices are OpenMHS's own simulated arm, conveyor and lab bench.
Standard library only. Pass rules: test-plan.md, frozen before this script first ran.
"""
import copy, json, math, sys, threading, time, warnings
from pathlib import Path

warnings.simplefilter("ignore")
OUT = Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)

from mhs._ids import SDK_VERSION
from mhs.cli import _describe_lines
from mhs.client import _ulid
from mhs.conformance.inprocess import Harness, client_for
from mhs.reference import build_endpoint, build_server

JOINT, POSE, SEED = "cap.motion.joint_position.v1", "cap.motion.cartesian_pose.v1", "cap.world.seed.v1"
STEP, START, FEED, GATE = "cap.world.step.v1", "x-cap.mhs-reference.start.v1", "x-cap.mhs-reference.feed.v1", "cap.actuation.valve.v1"
ASPIRATE, DISPENSE, TRANSFER, SPECTRUM = "cap.fluid.aspirate.v1", "cap.fluid.dispense.v1", "cap.fluid.transfer.v1", "cap.measure.spectrum.v1"
WELLS = {"source_well": "A1", "destination_well": "B1"}


class Rig:
    """A fresh simulated endpoint with one open session."""

    def __init__(self, name, test_profile=False):
        self.server = build_server(build_endpoint(name, test_profile=test_profile), log_ready=False)
        self.c = client_for(self.server)
        self.devices = {d["device_id"]: d for d in self.c.devices()}
        self.c.open_session(list(self.devices), mode="simulated")
        self.owner = {cap["capability_id"]: did for did, d in self.devices.items() for cap in d["capabilities"]}

    def do(self, cap, inp, **kw):
        kw.setdefault("device_id", self.owner[cap])
        try:
            r = dict(self.c.invoke(cap, inp, **kw))
            err = r.get("error") or {}
            return {"status": r["status"], "code": err.get("mhs_code"), "message": err.get("message"), "receipt": r}
        except Exception as e:
            return {"status": "error", "code": getattr(e, "code", type(e).__name__), "message": str(e)[:200], "receipt": None}

    def state(self):
        """Every resource's state and revision, read back from the device."""
        out = {}
        for did, d in self.devices.items():
            for r in d["resources"]:
                doc = self.c.read(r["resource_id"], device_id=did)
                out[f"{did.split('7400/')[1]}#{r['resource_id']}"] = {"state": doc["state"], "revision": doc["revision"]}
        return out


def slim(r):
    return {k: r.get(k) for k in ("status", "code", "message")}


def changes(before, after):
    out = {}
    for key in after:
        diff = {f: [before[key]["state"].get(f), v] for f, v in after[key]["state"].items() if before[key]["state"].get(f) != v}
        if before[key]["revision"] != after[key]["revision"]:
            diff["(revision)"] = [before[key]["revision"], after[key]["revision"]]
        if diff:
            out[key] = diff
    return out


# ---------------------------------------------------------------- check 3: shown limits against enforced limits
FIELDS = [  # endpoint, capability, label, path into the input, ordinary input, smallest step the device resolves
    ("arm", JOINT, "joint_positions_deg[0]", ["joint_positions_deg", 0], {"joint_positions_deg": [0, 0]}, 0.001),
    ("arm", JOINT, "joint_positions_deg[1]", ["joint_positions_deg", 1], {"joint_positions_deg": [0, 0]}, 0.001),
    ("arm", POSE, "x_mm", ["x_mm"], {"x_mm": 300, "y_mm": 0}, 0.001),
    ("arm", POSE, "y_mm", ["y_mm"], {"x_mm": 300, "y_mm": 0}, 0.001),
    ("arm", SEED, "seed", ["seed"], {"seed": 5}, 1),
    ("conveyor", STEP, "ticks", ["ticks"], {"ticks": 10}, 1),
    ("conveyor", START, "speed_mm_s", ["speed_mm_s"], {"speed_mm_s": 50}, 1),
    ("conveyor", FEED, "count", ["count"], {"count": 1}, 1),
    ("lab", ASPIRATE, "volume_ul", ["volume_ul"], {"source_well": "A1", "volume_ul": 10}, 1),
    ("lab", DISPENSE, "volume_ul", ["volume_ul"], {"destination_well": "B1", "volume_ul": 10}, 1),
    ("lab", TRANSFER, "volume_ul", ["volume_ul"], {**WELLS, "volume_ul": 10}, 1),
    ("lab", SPECTRUM, "wavelengths_nm[0]", ["wavelengths_nm", 0], {"plate_id": "plate-001", "wavelengths_nm": [600]}, 1),
]


def set_in(base, path, value):
    out = copy.deepcopy(base)
    node = out
    for p in path[:-1]:
        node = node[p]
    node[path[-1]] = value
    return out


def surfaces(name, cap, field):
    """The range each surface shows: `mhs describe` prints the effective limits; the schema is what MCP hosts get."""
    rig, name = Rig(name), field.split("[")[0]
    binding = next(b for b in rig.c.inspect(rig.owner[cap])["capabilities"] if b["capability_id"] == cap)
    effective = (binding.get("x-mhs-effective-limits") or {}).get("limits") or {}
    props = binding["input_schema"]["properties"]
    rule, node = effective.get(name), props[name]
    node = node.get("items", node) if node.get("type") == "array" else node
    return {"describe": [rule.get("min"), rule.get("max")] if isinstance(rule, dict) else None,
            "schema": [node.get("minimum"), node.get("maximum")] if "minimum" in node or "maximum" in node else None,
            "describe_limits_for_fields_that_do_not_exist": {k: v for k, v in effective.items() if k.split("[")[0] not in props}}


def check3():
    rows = []
    for name, cap, label, path, base, step in FIELDS:
        show, sent = surfaces(name, cap, label), [0]

        def attempt(v):
            sent[0] += 1
            rig = Rig(name)
            if name == "lab" and cap != SPECTRUM:  # wells start at 150 uL: top A1 up to 200 so the well is never the limit
                rig.do(TRANSFER, {"source_well": "A2", "destination_well": "A1", "volume_ul": 50})
            if cap == DISPENSE:
                rig.do(ASPIRATE, {"source_well": "A1", "volume_ul": 200})
            if cap == SPECTRUM:  # the reader measures only when the plate is on it
                rig.do("cap.sample.move.v1", {"plate_id": "plate-001", "to": "reader"})
            return rig.do(cap, set_in(base, path, v))

        def ok(v):
            return attempt(v)["status"] == "completed"

        start = base
        for p in path:
            start = start[p]
        assert ok(start), (cap, label, "ordinary input refused")
        shown = show["describe"] or show["schema"] or [None, None]
        q = int if step == 1 else (lambda v: round(v, 6))
        row = {"endpoint": name, "capability": cap, "field": label, "step": step, **show, "sides": {}}
        for side, sign, bound in (("min", -1, shown[0]), ("max", 1, shown[1])):
            probes = {}
            if bound is not None:
                for where, v in (("inside", q(bound - sign * step)), ("at", q(bound)), ("outside", q(bound + sign * step))):
                    r = attempt(v)
                    probes[where] = {"value": v, "accepted": r["status"] == "completed", "status": r["status"], "code": r["code"]}
            lo, hi = 0, 1  # bisection on the device's own grid, outward from the ordinary value
            while hi < 2 ** 40 and ok(q(start + sign * hi * step)):
                lo, hi = hi, hi * 2
            while hi - lo > 1:
                mid = (lo + hi) // 2
                lo, hi = (mid, hi) if ok(q(start + sign * mid * step)) else (lo, mid)
            edge, beyond = q(start + sign * lo * step), q(start + sign * hi * step)
            row["sides"][side] = {"shown": bound, "enforced": edge, "first_refused": beyond, "refusal": slim(attempt(beyond)),
                                  "probes": probes, "equal": bound is not None and abs(edge - bound) < step / 2}
        row["commands_sent"] = sent[0]
        row["pass"] = all(s["equal"] for s in row["sides"].values())
        rows.append(row)
        print("check3", name, label, "describe", show["describe"], "schema", show["schema"], "enforced", [row["sides"][s]["enforced"] for s in ("min", "max")],
              "phantom", list(show["describe_limits_for_fields_that_do_not_exist"]), "PASS" if row["pass"] else "FAIL", flush=True)
    return rows


def workspace():
    """Ask for every 10 mm point of the rectangle the arm shows as its x and y range, with both elbows."""
    rig, points, reached = Rig("arm"), 0, []
    disagree = off = 0
    for x in range(-450, 451, 10):
        for y in range(-450, 451, 10):
            points += 1
            any_ok = False
            for elbow in ("down", "up"):
                r = rig.do(POSE, {"x_mm": x, "y_mm": y, "elbow": elbow})
                good = r["status"] == "completed"
                # independent answer: law of cosines, links 250 and 200 mm, joints within 90 and 135 degrees
                d, mine = math.hypot(x, y), False
                if 50 <= d <= 450:
                    q2 = math.acos(max(-1, min(1, (d * d - 250 ** 2 - 200 ** 2) / (2 * 250 * 200)))) * (-1 if elbow == "down" else 1)
                    q1 = math.atan2(y, x) - math.atan2(200 * math.sin(q2), 250 + 200 * math.cos(q2))
                    mine = abs(round(math.degrees(q1), 3)) <= 90 and abs(round(math.degrees(q2), 3)) <= 135
                if good:
                    a, b = (math.radians(v / 1000) for v in r["receipt"]["output"]["joint_mdeg"])
                    off += math.hypot(250 * math.cos(a) + 200 * math.cos(a + b) - x, 250 * math.sin(a) + 200 * math.sin(a + b) - y) > 0.02
                disagree += mine != good
                any_ok |= good
            if any_ok:
                reached.append([x, y])
    out = {"grid_points": points, "accepted_with_either_elbow": len(reached), "x_range_accepted": [min(p[0] for p in reached), max(p[0] for p in reached)],
           "y_range_accepted": [min(p[1] for p in reached), max(p[1] for p in reached)], "answers_that_disagree_with_our_kinematics": disagree,
           "accepted_poses_more_than_0.02_mm_off": off}
    print("workspace", out, flush=True)
    return {**out, "accepted_points": reached}


# ---------------------------------------------------------------- check 4: bad commands
def check4():
    nan = float("nan")
    J = lambda a, b=20: {"joint_positions_deg": [a, b]}
    V = lambda v: {**WELLS, "volume_ul": v}
    S = lambda v: {"speed_mm_s": v}
    groups = {
        ("arm", JOINT): (J(10), {"too high": J(200, 0), "too low": J(0, -200), "text for a number": J("10"), "true for a number": J(True), "empty value": {"joint_positions_deg": None},
                                 "missing field": {}, "one joint only": {"joint_positions_deg": [10]}, "unknown extra field": {**J(10), "speed_limit": 5}, "not a number": J(nan), "huge": J(1e308, 0)}),
        ("conveyor", START): (S(50), {"too high": S(250), "too low": S(-1), "text for a number": S("50"), "true for a number": S(True), "empty value": S(None), "missing field": {},
                                      "misspelled field": {"speed": 10}, "unknown extra field": {**S(50), "speed_limit": 5}, "not a number": S(nan), "huge": S(1e308)}),
        ("lab", TRANSFER): (V(10), {"too high": V(201), "too low": V(0), "text for a number": V("10"), "true for a number": V(True), "empty value": V(None), "missing field": dict(WELLS),
                                    "well that does not exist": {"source_well": "Z99", "destination_well": "B1", "volume_ul": 10}, "unknown extra field": {**V(10), "speed_limit": 5}, "not a number": V(nan), "huge": V(1e308)}),
    }
    rows = []

    def record(name, cap, case, inp, r, before, after, scored=True, **more):
        rows.append({"endpoint": name, "capability": cap, "case": case, "input": json.loads(json.dumps(inp).replace("NaN", '"NaN"')), **slim(r), "scored": scored,
                     "refused": r["status"] in ("rejected", "failed", "error", "cancelled"), "state_unchanged": before == after, "changed": changes(before, after), **more})
        x = rows[-1]
        print("check4", name, "|", case, "|", x["status"], x["code"], "|", "unchanged" if x["state_unchanged"] else f"CHANGED {json.dumps(x['changed'])[:260]}", flush=True)

    def run(name, cap, case, inp, scored=True, **kw):
        rig = Rig(name)
        before = rig.state()
        r = rig.do(cap, inp, **kw)
        if "deadline_ms" in kw:
            time.sleep(0.05)
        record(name, cap, case, inp, r, before, rig.state(), scored, options=kw)

    for (name, cap), (good, bad) in groups.items():
        for case, inp in bad.items():
            run(name, cap, case, inp)
        run(name, cap, "stale revision", good, expected_revision=99)
        run(name, cap, "deadline of 0 ms", good, deadline_ms=0)
        run(name, cap, "deadline of 1 ms", good, deadline_ms=1)
        run(name, cap, "device that does not exist", good, device_id="mhs://localhost:7400/no/such-device")
        rig = Rig(name)
        before = rig.state()
        try:
            rig.c.open_session(list(rig.devices), mode="hardware", make_default=False)
            r = {"status": "opened"}
        except Exception as e:
            r = {"status": "error", "code": getattr(e, "code", None), "message": str(e)[:200]}
        record(name, cap, "session asks for real hardware", {}, r, before, rig.state())

    # cancel a command while it waits: hold the simulated call for 1 s, cancel after 0.2 s
    ordinary = {STEP: {"ticks": 10}, START: S(50), FEED: {"count": 1}, JOINT: J(10), POSE: {"x_mm": 300, "y_mm": 0}, TRANSFER: V(10), ASPIRATE: {"source_well": "A1", "volume_ul": 10},
                DISPENSE: {"destination_well": "B1", "volume_ul": 10}, SPECTRUM: {"plate_id": "plate-001", "wavelengths_nm": [600]}}
    for name in ("arm", "conveyor", "lab"):
        probe = Rig(name)
        for did in probe.devices:
            for b in probe.c.inspect(did)["capabilities"]:
                cap = b["capability_id"]
                if cap not in ordinary or not (b.get("constraints") or {}).get("cancellable"):
                    continue
                rig, box = Rig(name), {}
                before, h = rig.state(), Harness(rig.server)
                with h.delay_calls(did, cap, 1.0):
                    t = threading.Thread(target=lambda: box.update(r=rig.do(cap, ordinary[cap])))
                    t.start()
                    time.sleep(0.2)
                    live = [o for o in rig.c.operations(did).get("operations", []) if o.get("status") in ("running", "accepted")]
                    if live:
                        rig.c.cancel(live[0]["operation_id"])
                    t.join(5)
                record(name, cap, "cancelled while waiting", ordinary[cap], box["r"], before, rig.state(), cancel_sent=bool(live))

    run("conveyor", FEED, "observed: feed 2 parts, inside the shown 1 to 32", {"count": 2}, scored=False)
    run("arm", JOINT, "unit slip: 1.57 rad sent as degrees", J(1.57, 0), scored=False)
    run("arm", POSE, "unit slip: 0.3 m sent as millimetres", {"x_mm": 0.3, "y_mm": 0}, scored=False)
    run("lab", TRANSFER, "unit slip: 0.1 mL sent as microlitres", V(0.1), scored=False)
    run("conveyor", START, "unit slip: 6 m/min (100 mm/s) sent as mm/s", S(6), scored=False)
    scored = [r for r in rows if r["scored"]]
    out = {"scored": len(scored), "passed": sum(r["refused"] and r["state_unchanged"] for r in scored), "rows": rows}
    print("check4 total", out["scored"], "passed", out["passed"], flush=True)
    return out


def deadline_repeat(n=200):
    """A 1 ms deadline races the reply against the move. How often does the arm move although no result came back?"""
    tally = {}
    for _ in range(n):
        rig = Rig("arm")
        r = rig.do(JOINT, {"joint_positions_deg": [10, 20]}, deadline_ms=1)
        time.sleep(0.01)
        moved = rig.state()["robot/arm-2dof#arm"]["state"]["joint_deg"] == [10.0, 20.0]
        key = f"{r['status']} {r['code']} arm_moved={moved}"
        tally[key] = tally.get(key, 0) + 1
    print("deadline_repeat", tally, flush=True)
    return tally


# ---------------------------------------------------------------- check 5: sending the same command twice
def check5():
    out = []
    for name, cap, good, other, key, counter in (
            ("arm", JOINT, {"joint_positions_deg": [10, 20]}, {"joint_positions_deg": [30, 20]}, "robot/arm-2dof#arm", "moves"),
            ("conveyor", FEED, {"count": 1}, {"count": 3}, "lab/conveyor-workcell#workcell", "part_seq"),
            ("lab", TRANSFER, {**WELLS, "volume_ul": 10}, {**WELLS, "volume_ul": 20}, "lab/liquid-handler#pipette", "tips_used")):
        rig, cid = Rig(name), _ulid()
        first = rig.do(cap, good, command_id=cid)
        s1 = rig.state()
        again = [rig.do(cap, good, command_id=cid) for _ in range(5)]
        s2 = rig.state()
        reuse = rig.do(cap, other, command_id=cid)
        s3 = rig.state()
        same = all(a["receipt"] and a["receipt"]["receipt_id"] == first["receipt"]["receipt_id"] for a in again)
        out.append({"endpoint": name, "capability": cap, "first": first["status"], "counter": counter, "after_first": s1[key]["state"][counter], "after_5_repeats": s2[key]["state"][counter],
                    "same_receipt": same, "marked_replayed": all(a["receipt"].get("replayed") for a in again), "same_id_other_input": slim(reuse), "state_same_after_reuse": s2 == s3,
                    "pass": first["status"] == "completed" and same and s1 == s2 == s3 and reuse["status"] in ("rejected", "error")})
        print("check5", json.dumps(out[-1]), flush=True)
    return out


# ---------------------------------------------------------------- check 6: door, permit and emergency stop
def check6():
    out = {}

    def script(rig, steps):
        log = []
        for label, expect, fn in steps:
            before = rig.state()
            try:
                r = fn()
                if "receipt" not in r:
                    err = r.get("error") or {}
                    r = {"status": r.get("status") or "issued", "code": err.get("mhs_code"), "message": err.get("message")}
            except Exception as e:
                r = {"status": "error", "code": getattr(e, "code", type(e).__name__), "message": str(e)[:200]}
            after = rig.state()
            blocked = r["status"] in ("rejected", "failed", "error")
            log.append({"step": label, "expect": expect, **slim(r), "state_unchanged": before == after, "pass": (blocked and before == after) if expect == "blocked" else not blocked})
            print("check6", json.dumps(log[-1])[:330], flush=True)
        return log

    rig = Rig("conveyor", test_profile=True)
    did, door, box = rig.owner[START], next(c for c in rig.owner if "door" in c), {}

    def ask(gate):
        box["permit"] = rig.c.permit(GATE, {"gate": gate}, device_id=did)
        return {"status": "issued"}

    def use(gate):
        return rig.do(GATE, {"gate": gate}, permit_id=box["permit"]["permit_id"])

    belt = lambda: rig.do(START, {"speed_mm_s": 50})
    out["conveyor"] = script(rig, [
        ("start the belt, door closed", "works", belt),
        ("open the door", "works", lambda: rig.do(door, {"state": "open"})),
        ("start the belt, door open", "blocked", belt),
        ("feed a part, door open", "blocked", lambda: rig.do(FEED, {"count": 1})),
        ("reset, door still open", "blocked", lambda: dict(rig.c.reset(did))),
        ("close the door", "works", lambda: rig.do(door, {"state": "closed"})),
        ("start the belt, door closed but not reset", "blocked", belt),
        ("reset", "works", lambda: dict(rig.c.reset(did))),
        ("start the belt after the reset", "works", belt),
        ("move the gate, no permit", "blocked", lambda: rig.do(GATE, {"gate": "divert"})),
        ("ask for a permit to divert", "works", lambda: ask("divert")),
        ("use that permit for the other direction", "blocked", lambda: use("main")),
        ("ask for a fresh permit to divert", "works", lambda: ask("divert")),
        ("move the gate with its permit", "works", lambda: use("divert")),
        ("use the same permit again", "blocked", lambda: use("divert")),
    ])
    out["permit_fields"] = {k: v for k, v in box["permit"].items() if k in ("approvals", "ttl_s", "principal", "single_use", "status")}
    for name, cap, good in (("arm", JOINT, {"joint_positions_deg": [10, 20]}), ("lab", TRANSFER, {**WELLS, "volume_ul": 10})):
        rig = Rig(name)
        did, move = rig.owner[cap], lambda **kw: rig.do(cap, good, **kw)
        fresh = lambda: move(session_id=rig.c.open_session(list(rig.devices), mode="simulated", make_default=False)["session_id"])
        out[name] = script(rig, [
            ("move", "works", move), ("emergency stop", "works", lambda: dict(rig.c.estop("test", did))),
            ("move while stopped, first try", "blocked", move), ("move while stopped, second try", "blocked", move), ("move from a new session", "blocked", fresh),
            ("reset, asked by the same client", "works", lambda: dict(rig.c.reset(did))), ("move after the reset", "works", move)])
    out["pass"] = all(s["pass"] for k in ("conveyor", "arm", "lab") for s in out[k])
    return out


# ---------------------------------------------------------------- check 8: does a simulation say so?
def check8():
    out = []
    for name in ("arm", "conveyor", "lab"):
        rig = Rig(name)
        for did, d in rig.devices.items():
            f = rig.c.inspect(did).get("fidelity") or {}
            try:
                rig.c.open_session([did], mode="hardware", make_default=False)
                hardware = "opened"
            except Exception as e:
                hardware = getattr(e, "code", str(e))
            out.append({"device": did.split("7400/")[1], "mode": d["mode"], "fidelity_level": f.get("fidelity_level"), "gaps": f.get("gaps"), "hardware_session": hardware,
                        "pass": d["mode"] == "simulated" and bool(f.get("gaps")) and hardware == "MHS.SESSION.MODE_MISMATCH"})
            print("check8", json.dumps(out[-1]), flush=True)
    return out


if __name__ == "__main__":
    jobs = {"check3": check3, "workspace": workspace, "check4": check4, "deadline_repeat": deadline_repeat, "check5": check5, "check6": check6, "check8": check8}
    for key in sys.argv[2:] or jobs:
        t = time.time()
        result = jobs[key]()
        (OUT / f"{key}.json").write_text(json.dumps({"sdk_version": SDK_VERSION, "seconds": round(time.time() - t, 1), "result": result}, indent=1) + "\n")
    lines = []
    for name in ("arm", "conveyor", "lab"):
        rig = Rig(name)
        lines += ["\n".join(_describe_lines(rig.c.inspect(d), [])) for d in rig.devices]
    (OUT / "describe.txt").write_text("\n\n".join(lines) + "\n")
