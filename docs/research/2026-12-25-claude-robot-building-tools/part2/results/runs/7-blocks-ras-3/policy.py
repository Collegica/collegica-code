"""Sort three packed blocks onto their targets with a Panda, from the overhead camera.

The tool never turns: the jaws always open along world z. A finger is wider (about 19 mm) than the gaps
between blocks, so a block with a neighbour beside it in z cannot be gripped where it stands. The program
plans on measured geometry: grip any block whose finger spaces are free; if none is, slide one block
straight along x, down its own lane, until fingers fit. It looks again after every move.
"""
import math
from rah import policy as p

PARKS = [[-0.2, 0.45, 0.0], [-0.2, 0.45, 0.25], [-0.2, 0.45, -0.25]]
HALF = 0.020                     # half a block (overwritten from the layout)
FX = 0.0100                      # finger half width along x
FT = 0.0206                      # finger thickness along z, outside the jaw opening
TRAVEL = 0.13                    # tool height for crossing the bench
GRIP_Y = 0.020
PUSH_Y = 0.016
EXTRA = 0.001                    # squeeze past first contact
OPENINGS = [0.060, 0.057, 0.054, 0.051, 0.048]


BASE = (-0.4, 0.0)               # the arm's base, from its descriptor
NEAR = 0.36                      # closer to the base than this, come in low and slanted
LOW = 0.068                      # finger tips still clear the block tops here
REACH_OK, REACH_MIN = 0.285, 0.262   # measured: the tool gets down cleanly from the first, just about from the second
side_route = False               # come in from the +z side, which turns the elbow the other way


# ---------- geometry (x, z) ----------
def radius(x, z):
    return math.hypot(x - BASE[0], z - BASE[1])


def reach_cost(x, z):
    """0 where the tool gets down cleanly, growing towards the base, None out of reach."""
    d = radius(x, z)
    return None if d < REACH_MIN else max(0.0, REACH_OK - d)


def rect(cx, cz, hx, hz, a=0.0):
    c, s = math.cos(a), math.sin(a)
    return [(cx + c * u - s * v, cz + s * u + c * v) for u, v in ((hx, hz), (-hx, hz), (-hx, -hz), (hx, -hz))]


def separation(a, b):
    """Largest gap between two convex outlines over their edge normals; negative means overlap."""
    best = -9.0
    for q in (a, b):
        for i in range(len(q)):
            (x0, z0), (x1, z1) = q[i], q[(i + 1) % len(q)]
            n = math.hypot(x1 - x0, z1 - z0)
            nx, nz = (z1 - z0) / n, -(x1 - x0) / n
            pa = [x * nx + z * nz for x, z in a]
            pb = [x * nx + z * nz for x, z in b]
            best = max(best, min(pb) - max(pa), min(pa) - max(pb))
    return best


def block_rect(b):
    return rect(b["x"], b["z"], HALF, HALF, b["yaw"])


def gap_to(shapes, others):
    return min([separation(s, block_rect(o)) for s in shapes for o in others] or [0.1])


def fingers(x, z, w):
    d = w / 2 + FT / 2
    return [rect(x, z + d, FX, FT / 2), rect(x, z - d, FX, FT / 2)]


def square_pose(points):
    """Centre and yaw of a square top face: the turned box of least area around the points."""
    pts = [(q[0], q[2]) for q in points]
    best = None
    for k in range(-22, 23):
        a = math.radians(2 * k)
        c, s = math.cos(a), math.sin(a)
        u = [c * x + s * z for x, z in pts]
        v = [-s * x + c * z for x, z in pts]
        area = (max(u) - min(u)) * (max(v) - min(v)) * (1 + 0.0005 * abs(k))
        if best is None or area < best[0]:
            mu, mv = (max(u) + min(u)) / 2, (max(v) + min(v)) / 2
            best = (area, c * mu - s * mv, s * mu + c * mv, a, max(u) - min(u), max(v) - min(v))
    return best[1:]


# ---------- perception ----------
def touches_robot(view, seg, m=3):
    u0, v0, u1, v1 = [int(q) for q in seg.bbox()]
    s, w = view.segments, view.width
    return any(s[v * w + u] == 1 for v in range(max(0, v0 - m), min(view.height, v1 + m + 1))
               for u in range(max(0, u0 - m), min(w, u1 + m + 1)))


def locate(ctx, tag):
    """{name: block} for every block seen clear of the arm, plus the names not seen."""
    names = {q["name"]: q["appearance"]["rgb_hex"] for q in ctx.layout["parts"]}
    out = {}
    for spot in PARKS:
        with p.step("look " + tag, at=spot) as s:
            park(spot)
            view = p.look("overhead")
            for n, (seg, hue) in p.assign_by_colour(p.objects(view), names).items():
                if n in out or seg is None or hue > 25 or touches_robot(view, seg):
                    continue
                top = seg.top_points(0.004)
                if len(top) < 60:
                    continue
                x, z, yaw, su, sv = square_pose(top)
                y = p.fit_box(top).upper[1] - HALF
                out[n] = {"name": n, "x": x, "y": y, "z": z, "yaw": yaw}
                s.show_point(n, [x, y, z])
                p.claim("object_position", id=int(n.split("_")[-1]), position=[x, y, z])
                print(p.state()["step"], tag, n, [round(q, 4) for q in (x, y, z)], "yaw", round(math.degrees(yaw)),
                      "size", round(su, 3), round(sv, 3), "px", seg.size)
            s.check("all seen", len(out) == len(names), seen=len(out))
        if len(out) == len(names):
            break
    return out


# ---------- planning ----------
def goal_error(b, targets):
    t = targets[b["name"]]
    return math.dist((b["x"], b["y"], b["z"]), t)


def grip_plan(b, others):
    """Best way to grip b where it stands: (score, dx, opening, clearance), or None."""
    reach = HALF * (abs(math.cos(b["yaw"])) + abs(math.sin(b["yaw"])))
    best = None
    for w in OPENINGS + [0.066, 0.072]:
        inner = w / 2 - reach
        if inner < 0.0035:
            continue
        for dx in (0.0, 0.003, -0.003, 0.006, -0.006, 0.010):
            far = reach_cost(b["x"] + dx, b["z"])
            if far is None:
                continue
            c = gap_to(fingers(b["x"] + dx, b["z"], w), others)
            if c < 0.003:
                continue
            score = min(c, 0.012) + 0.8 * min(inner, 0.009) - 0.4 * abs(dx) - 0.5 * far
            if best is None or score > best[0]:
                best = (score, dx, w, c)
    return best


def place_clear(name, others, targets):
    """Room at the target for the block and the opening fingers."""
    t = targets[name]
    shapes = fingers(t[0], t[2], 0.056) + [rect(t[0], t[2], HALF, HALF)]
    return gap_to(shapes, others)


def push_plan(todo, blocks, targets):
    """Slide one block along x, down its own lane, so that fingers fit somewhere afterwards."""
    best = None
    for b in todo:
        others = [o for o in blocks.values() if o is not b]
        reach = HALF * (abs(math.cos(b["yaw"])) + abs(math.sin(b["yaw"])))
        for sign in (1, -1):
            start = b["x"] - sign * (reach + FX + 0.007)
            for d in [0.020 + 0.004 * i for i in range(12)]:
                stop = b["x"] + sign * (d - HALF - FX)
                lo, hi = min(start, stop), max(start, stop)
                lane = [rect((lo + hi) / 2, b["z"], (hi - lo) / 2 + FX, FT + 0.001)]
                path = [rect(b["x"] + sign * d / 2, b["z"], reach + d / 2, reach)]
                c = min(gap_to(lane, others), gap_to(path, others))
                far = reach_cost(start, b["z"])
                if c < 0.0025 or far is None:
                    continue
                moved = dict(b, x=b["x"] + sign * d)
                after = [moved if o is b else o for o in blocks.values()]
                free = 0
                for q in after:
                    if any(q["name"] == t["name"] for t in todo):
                        rest = [o for o in after if o is not q]
                        g = grip_plan(q, rest)
                        if g and g[3] > 0.007 and place_clear(q["name"], rest, targets) > 0.004:
                            free += 1
                if not free:
                    continue
                score = free + 20 * min(c, 0.006) - 6 * d - (0.05 if sign < 0 else 0) - 40 * far
                if best is None or score > best[0]:
                    best = (score, b, sign, start, stop, d, c, free)
    return best


# ---------- actions ----------
def out_point(x, z):
    k = max(1.0, NEAR / radius(x, z))
    return BASE[0] + (x - BASE[0]) * k, BASE[1] + (z - BASE[1]) * k


def approach(x, z):
    """To just above (x, z). The way round by the front keeps the elbow from flipping near the base."""
    here = p.state()["tcp"]
    if here[1] > 0.25:
        p.move_to([0.05, 0.32, 0.6 * z], speed=0.6, tolerance=0.03)
        if side_route:
            p.move_to([-0.06, 0.20, 0.30], speed=0.6, tolerance=0.01)
    qx, qz = out_point(x, z)
    p.move_to([qx, TRAVEL, qz], speed=0.5, tolerance=0.004)
    return p.move_to([x, LOW, z], speed=0.3, tolerance=0.002)


def descend(s, x, z, y):
    """Down onto (x, z). Near the base the elbow can swing as the tool sinks, so let it do that
    in small steps while the finger tips are still above the blocks, and go on only if on the spot."""
    if radius(x, z) < 0.35:
        for h in (0.062, 0.056, 0.052):
            r = p.move_to([x, h, z], speed=0.06, tolerance=0.0025)
        on_spot(s, r, x, z, 0.060)
    r = p.move_to([x, y, z], speed=0.12, tolerance=0.002)
    on_spot(s, r, x, z, 0.032)


def retreat(x, z, speed=0.3):
    """Straight up to the low height, then outward and up."""
    p.move_to([x, LOW, z], speed=speed, tolerance=0.004)
    qx, qz = out_point(x, z)
    return p.move_to([qx, TRAVEL, qz], speed=speed, tolerance=0.01)


def on_spot(s, r, x, z, top):
    """The tool must be where the plan put it before it closes or pushes; if not, go up and start over."""
    global side_route
    off = math.hypot(r["reached"][0] - x, r["reached"][2] - z)
    if off > 0.006 or r["reached"][1] > top:
        print("off the spot", [round(q, 4) for q in r["reached"]], "wanted", round(x, 4), round(z, 4))
        side_route = not side_route
        retreat(x, z)
    s.require("tool on the spot", off <= 0.006 and r["reached"][1] <= top, off_m=round(off, 4))


def park(at):
    here = p.state()["tcp"]
    if here[1] < TRAVEL - 0.02:
        p.move_to([here[0], TRAVEL, here[2]], speed=0.3, tolerance=0.01)
    if here[1] < 0.25:
        p.move_to([0.05, 0.32, 0.6 * here[2]], speed=0.6, tolerance=0.03)
    p.move_to(at, speed=0.6, tolerance=0.02)


def push(plan):
    _, b, sign, start, stop, d, c, free = plan
    with p.step("slide " + b["name"], distance=sign * d, clearance=c, frees=free) as s:
        p.gripper(0.0)
        z = b["z"]
        approach(start, z)
        descend(s, start, z, PUSH_Y)
        # measured: the tool settles 2-3 mm short and the finger is 1 mm thinner than planned
        r = p.move_to([stop + sign * 0.004, PUSH_Y, z], speed=0.08, tolerance=0.002)
        s.check("slid", r["converged"], error_m=r["error_m"])
        p.move_to([stop - sign * 0.008, PUSH_Y, z], speed=0.1, tolerance=0.003)
        retreat(stop - sign * 0.008, z)


def transfer(b, plan, target):
    _, dx, w, c = plan
    x, z = b["x"] + dx, b["z"]
    name = b["name"]
    with p.step("grasp " + name, at=[x, GRIP_Y, z], opening=w, clearance=c) as s:
        p.gripper(w)
        approach(x, z)
        descend(s, x, z, GRIP_Y)
        g = p.close_until_contact(increment=0.0015, extra=EXTRA)
        s.result["contact_at"] = g["contact_at"]
        p.wait(0.1)
        r = p.move_to([x, 0.05, z], speed=0.1, tolerance=0.004)
        s.require("holding", r["state"]["holding"])
        p.claim("holding", id=int(name.split("_")[-1]))
    with p.step("carry " + name, to=target) as s:
        tx, tz = target[0] + dx, target[2]
        retreat(x, z)
        r = p.move_to([tx, TRAVEL, tz], speed=0.35, tolerance=0.003)
        s.require("still holding", r["state"]["holding"])
        p.move_to([tx, 0.05, tz], speed=0.25, tolerance=0.003)
        r = p.move_to([tx, GRIP_Y + 0.0015, tz], speed=0.08, tolerance=0.002)
        s.check("down", r["converged"], error_m=r["error_m"])
    with p.step("release " + name) as s:
        p.wait(0.1)
        p.gripper(0.056)
        p.wait(0.1)
        r = p.move_to([tx, TRAVEL, tz], speed=0.25, tolerance=0.01)
        s.check("released", not r["state"]["holding"])


def main(ctx):
    global HALF, BASE
    HALF = ctx.layout["parts"][0]["height_m"] / 2
    base = ctx.devices["arm"]["frames"]["base"]["xyz"]
    BASE = (base[0], base[2])
    targets = {g["a"]: ctx.target(g["b"]) for g in ctx.layout["goal"]}
    targets = {n: (t["position"] if isinstance(t, dict) else t) for n, t in targets.items()}
    for turn in range(14):
        blocks = locate(ctx, "turn %d" % turn)
        todo = [b for b in blocks.values() if goal_error(b, targets) > 0.012]
        print("todo", [(b["name"], round(goal_error(b, targets), 4)) for b in todo])
        if not todo:
            if len(blocks) == len(targets):
                p.gripper(ctx.devices["gripper"]["open"])
                park(PARKS[0])
                p.wait(1.0)
            continue
        options = []
        for b in todo:
            others = [o for o in blocks.values() if o is not b]
            g = grip_plan(b, others)
            room = place_clear(b["name"], others, targets)
            print("  grip", b["name"], g, "room at target", round(room, 4))
            if g and room > 0.003:
                options.append((g[0] + 0.3 * min(room, 0.02), b, g))
        try:
            if options:
                _, b, g = max(options, key=lambda o: o[0])
                transfer(b, g, targets[b["name"]])
            else:
                plan = push_plan(todo, blocks, targets)
                print("  push", plan and (plan[1]["name"], plan[2:]))
                if plan:
                    push(plan)
                else:
                    with p.step("no plan") as s:
                        s.check("plan found", False)
                    # last resort: take the block with the most room, jaws narrow
                    b = max(todo, key=lambda q: gap_to(fingers(q["x"], q["z"], 0.048),
                                                       [o for o in blocks.values() if o is not q]))
                    transfer(b, (0, 0.0, 0.048, 0.0), targets[b["name"]])
        except p.StepFailed as e:
            print("FAILED", e)
            p.gripper(0.06)
        print("step", p.state()["step"])


p.run(main)
