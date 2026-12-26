"""Sort three closely packed blocks with a top-down parallel jaw that closes along world z.

A block whose two z sides are clear is picked directly.  A block with a neighbour too close
for a finger is first slid out along x with the closed jaw, touching only that block.
Everything is looked at again before every pick."""
import math
import rah.policy as p

HALF = 0.020          # half a block
FW = 0.012            # finger half-width along x
FT = 0.022            # finger thickness outward along z at block height, from the gripping face
SHUT = 0.022          # half the width along z of the closed jaw
CLEAR = 0.003         # clearance kept between fingers and other blocks
Y_GRASP = 0.018
Y_PUSH = 0.014
Y_TRAVEL = 0.10
Y_ABOVE = 0.056       # fingertips just over the blocks
FAST, SLOW = 0.30, 0.12
R_MIN = 0.298         # closest the tool works to the arm's base axis
GOOD = 0.010          # a block this close to its target is left alone


def rect(points):
    """Smallest rectangle round the points seen from above: centre x, z, size, size, yaw."""
    pts = [(q[0], q[2]) for q in points]
    best = None
    for deg in range(-44, 46, 2):
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        us = [x * c + z * s for x, z in pts]
        vs = [-x * s + z * c for x, z in pts]
        a, b, d, e = min(us), max(us), min(vs), max(vs)
        area = (b - a) * (e - d) + 1e-7 * abs(deg)
        if best is None or area < best[0]:
            u, v = (a + b) / 2, (d + e) / 2
            best = (area, u * c - v * s, u * s + v * c, b - a, e - d, deg)
    return best[1:]


class Block:
    def __init__(self, x, z, yaw, top, full):
        self.x, self.z, self.yaw, self.top, self.full = x, z, yaw, top, full
        a = math.radians(abs(yaw))
        self.h = HALF * (math.cos(a) + math.sin(a))      # half extent of its world box

    def __repr__(self):
        return "(%.4f %.4f yaw %d top %.3f%s)" % (self.x, self.z, self.yaw, self.top, "" if self.full else " PART")


def see(ctx):
    colours = {q["name"]: q["appearance"]["rgb_hex"] for q in ctx.layout["parts"]}
    out = {}
    for cam in ("overhead", "wrist"):
        view = p.look(cam)
        segs = p.objects(view)
        if not segs:
            continue
        for name, (seg, diff) in p.assign_by_colour(segs, colours).items():
            if seg is None or diff > 12:
                continue
            pts = seg.top_points(0.004)
            if len(pts) < 20:
                continue
            x, z, a, b, yaw = rect(pts)
            full = 0.034 < min(a, b) and max(a, b) < 0.046
            blk = Block(x, z, yaw, max(q[1] for q in pts), full)
            if name not in out or (full and not out[name].full):
                out[name] = blk
    return out


def perceive(ctx, need):
    """Look from here; if a needed block is not wholly visible, move the arm aside and look again."""
    seen = {}
    for pose in (None, [0.0, 0.32, 0.0], [0.0, 0.32, 0.25], [0.0, 0.32, -0.25], [-0.05, 0.40, 0.0]):
        if pose:
            go(pose, FAST, tol=0.02)
        for n, b in see(ctx).items():
            if n not in seen or b.full or not seen[n].full:
                seen[n] = b
        if all(n in seen and seen[n].full for n in need):
            break
        print("not all visible", pose, seen)
    return seen


def go(xyz, speed, tol=0.004, tries=3):
    """Move and make sure it arrived; returns the move's result."""
    for k in range(tries):
        r = p.move_to(list(xyz), speed=speed, tolerance=tol)
        if r["converged"]:
            return r
        print("move", [round(c, 3) for c in xyz], "err %.4f ik %.4f" % (r["error_m"], r["ik_residual_max_m"]), "at", [round(c, 3) for c in r["state"]["tcp"]])
    return r


def hop(x, z, y=Y_TRAVEL):
    """Up, across; if the arm gets stuck, unfold through the home pose and try again. True if above (x, z)."""
    t = p.state()["tcp"]
    if t[1] < y - 0.01:
        go([t[0], y, t[2]], FAST, tol=0.02)
    for k in range(2):
        r = go([x, y, z], FAST, tol=0.005)
        if r["converged"]:
            return True
        go([0.0, 0.32, 0.0], FAST, tol=0.02)
    return go([x, y, z], FAST, tol=0.005)["converged"]


def lower(x, y, z):
    """Down to (x, y, z); if the arm jams on the way, unfold it through the home pose and retry."""
    for k in range(3):
        if lower_once(x, y, z):
            return True
        t = p.state()["tcp"]
        go([t[0], Y_TRAVEL, t[2]], FAST, tol=0.02, tries=1)
        if k == 2:
            return False
        go([0.0, 0.32, 0.0] if k == 0 else [0.1, 0.32, -0.25], FAST, tol=0.02)
        if not hop(x, z):
            return False


def lower_once(x, y, z):
    """Down in short stages, settling at each: near a wrist limit the arm swings while it descends."""
    for h in (Y_ABOVE, 0.036, y):
        r = go([x, h, z], SLOW, tol=0.0035)
        if not r["converged"] and h > 0.05:
            r = go([x, h, z], SLOW, tol=0.005)
        if not r["converged"]:
            return False
    return True


def reach(x, z):
    """How comfortably the tool stands here: 0 fine, larger is worse, None is out of reach."""
    r = math.hypot(x + 0.4, z)
    if r < R_MIN or (x > 0.2 and z < -0.32) or r > 0.76:
        return None
    return max(0.0, 0.33 - r)


def gap_box(x, z, hx, hz, others):
    """Smallest separation between a box and the other blocks (negative: overlap)."""
    g = 1.0
    for o in others:
        g = min(g, max(abs(x - o.x) - hx - o.h, abs(z - o.z) - hz - o.h))
    return g


def jaw_opening(x, z, h, others):
    """Widest opening with which both fingers go down clear of the others, or None."""
    for mm in range(80, 49, -2):
        o = mm / 1000.0
        if o / 2 < h + 0.004:
            break
        if all(gap_box(x, z + s * (o / 2 + FT / 2), FW, FT / 2, others) >= CLEAR for s in (-1, 1)):
            return o
    return None


def grip(b, others):
    """(opening, x to grip at) for a clean pick, or None.  Near the arm's base a block is
    gripped by its far half, which the arm reaches more easily."""
    for shift in (0.0,) if reach(b.x, b.z) == 0 or b.x > 0 else (0.014, 0.007, 0.0):
        if reach(b.x + shift, b.z) is not None:
            o = jaw_opening(b.x + shift, b.z, b.h, others)
            if o:
                return o, b.x + shift
    return None


def plan_push(b, others, clear=CLEAR, gmin=0.002):
    """(score, direction, distance): slide b along x until it can be gripped, touching nothing."""
    best = None
    for d in (1, -1):
        start = b.x - d * (b.h + FW + 0.012)
        if reach(start, b.z) is None or gap_box(start, b.z, FW, SHUT, others) < clear:
            continue
        for mm in range(20, 100, 4):
            D = mm / 1000.0
            xe = b.x + d * D
            if reach(xe + (0.014 if xe < 0 else 0), b.z) is None:
                break
            mid = b.x + d * D / 2
            g = gap_box(mid, b.z, b.h + D / 2, b.h, others)
            if g < gmin:
                break
            moved = Block(xe, b.z, b.yaw, b.top, True)
            free = bool(jaw_opening(xe, b.z, b.h + 0.004, others)) and grip(moved, others)
            # close to the base a shorter slide will do if it frees the neighbour instead
            swap = any(reach(o.x, o.z) and grip(o, [q for q in others if q is not o] + [moved])
                       and not grip(o, [q for q in others if q is not o] + [b]) for o in others)
            if free or swap:
                D += 0.006 if free else 0.001
                score = -D + min(g, 0.01) - 2 * max(reach(xe + (0.014 if xe < 0 else 0), b.z), reach(start, b.z))
                if best is None or score > best[0]:
                    best = (score, d, D)
                break
    return best


def push(name, b, d, D):
    with p.step("slide %s out" % name, d=d, D=D, at=[b.x, b.z]):
        p.gripper(0.0)
        x0 = b.x - d * (b.h + FW + 0.012)
        if not hop(x0, b.z) or not lower(x0, Y_PUSH, b.z):
            print("could not get beside", name)
            hop(*p.state()["tcp"][::2])
            return
        xe = b.x + d * D - d * (b.h + 0.0105)
        go([xe, Y_PUSH, b.z], 0.08)
        go([xe - d * 0.012, Y_PUSH, b.z], SLOW)
        t = p.state()["tcp"]
        go([t[0], Y_TRAVEL, t[2]], FAST, tol=0.02)


def pick_place(name, idx, b, opening, target, others, gx=None):
    gx = b.x if gx is None else gx
    with p.step("pick %s" % name, at=[b.x, b.z], opening=opening) as s:
        p.claim("object_position", id=idx, position=[b.x, b.top - 0.02, b.z])
        if p.state()["gripper"] > opening or p.state()["gripper"] < opening - 0.004:
            p.gripper(opening)
        if not hop(gx, b.z) or not lower(gx, Y_GRASP, b.z):
            print("could not get over", name)
            hop(*p.state()["tcp"][::2])
            return False
        r = p.close_until_contact(0.002, 0.009)
        t = p.state()["tcp"]
        go([t[0], Y_TRAVEL, t[2]], 0.2, tol=0.02)
        st = p.state()
        ok = st["holding"] and st["gripper"] > 0.025
        s.check("holding", ok, contact=r["contact_at"], jaw=st["gripper"])
    if not ok:
        print("lost", name, r["contact_at"], st)
        p.gripper(0.08)
        return False
    dx = t[0] - b.x
    with p.step("place %s" % name) as s:
        hop(target[0] + dx, target[2])
        lower(target[0] + dx, Y_GRASP + 0.0015, target[2])
        s.check("still holding", p.state()["holding"])
        p.gripper(jaw_opening(target[0], target[2], HALF, others) or 0.052)
        t = p.state()["tcp"]
        go([t[0], Y_TRAVEL, t[2]], FAST, tol=0.02)
    return True


def measure_fingers():
    for o in (0.08, 0.0):
        p.gripper(o)
        tcp = p.state()["tcp"]
        segs = p.segments(p.look("wrist"))
        segs = segs.items() if isinstance(segs, dict) else [(getattr(q, "id", None), q) for q in segs]
        for sid, seg in segs:
            if sid not in (1, "1"):
                continue
            pts = [q for q in seg.world_points() if q[1] < tcp[1] + 0.05]
            for lo in range(-15, 50, 5):
                band = [q for q in pts if lo / 1000 <= q[1] - tcp[1] < (lo + 5) / 1000]
                if band:
                    print("finger open", o, "dy", lo, len(band), "x %.4f..%.4f" % (min(q[0] for q in band) - tcp[0], max(q[0] for q in band) - tcp[0]),
                          "z %.4f..%.4f |z|min %.4f" % (min(q[2] for q in band) - tcp[2], max(q[2] for q in band) - tcp[2], min(abs(q[2] - tcp[2]) for q in band)))


def main(ctx):
    names = [q["name"] for q in ctx.layout["parts"]]
    goal = {g["a"]: {t["name"]: t["position"] for t in ctx.layout["targets"]}[g["b"]] for g in ctx.layout["goal"]}
    if MEASURE:
        try:
            measure_fingers()
        except Exception as e:
            print("measuring failed", repr(e))
    pushes, fails = {}, {}
    for turn in range(14):
        blocks = perceive(ctx, names)
        print("turn", turn, "step", p.state()["step"], blocks)
        todo = [n for n in names if n not in blocks or
                math.hypot(blocks[n].x - goal[n][0], blocks[n].z - goal[n][2]) > GOOD]
        if not todo:
            break
        options = []
        for n in todo:
            if n not in blocks:
                continue
            b = blocks[n]
            others = [o for m, o in blocks.items() if m != n]
            tx, _, tz = goal[n]
            if gap_box(tx, tz, HALF, HALF + 0.012, others) < 0.001:
                print(n, "target is occupied")
                continue
            o = grip(b, others)
            if o:
                options.append((1 + o[0] - fails.get(n, 0) - 2 * reach(o[1], b.z), n, "pick", o))
            else:
                q = plan_push(b, others) or plan_push(b, others, 0.0, -0.004)
                if q:
                    options.append((q[0] - 0.1 * pushes.get(n, 0), n, "push", q))
        if not options:
            print("no clean option")
            n = min((n for n in todo if n in blocks), key=lambda n: pushes.get(n, 0), default=None)
            if n is None:
                break
            pushes[n], b = pushes.get(n, 0) + 1, blocks[n]
            options.append((0, n, "pick", (0.052, b.x)))
        _, n, kind, arg = max(options)
        print("  ->", n, kind, arg)
        b = blocks[n]
        if kind == "pick":
            fails[n] = fails.get(n, 0) + 1
            pick_place(n, names.index(n), b, arg[0], goal[n], [o for m, o in blocks.items() if m != n], arg[1])
        else:
            pushes[n] = pushes.get(n, 0) + 1
            push(n, b, arg[1], arg[2])
    with p.step("retract"):
        t = p.state()["tcp"]
        go([t[0], 0.25, t[2]], FAST, tol=0.02)
        p.gripper(0.08)
        go(ctx.layout["home_tcp"], FAST, tol=0.02)


MEASURE = False
p.run(main)
