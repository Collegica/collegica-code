"""Sort three clustered blocks with a top-down Panda gripper.

The jaw closes along world z, so a block can be gripped only if both its z sides have room
for a finger. When a neighbour is too close, the block is first slid along x, clear of the
neighbour, with the closed fingertips. The scene is looked at again before every decision.
"""
from rah import policy as p

HALF = 0.02            # half a block
FX = 0.0115            # finger half width along x
FT = 0.0165            # finger thickness along z at block height (pad to outer face)
PUSH_HZ = 0.021        # half width along z of the closed fingers
MARGIN = 0.003
TRAVEL_Y = 0.14
GRASP_Y = 0.029        # high on the block: the finger bulge stays above the neighbours
PUSH_Y = 0.016         # low, so that the block slides and does not tip
FAST, SLOW = 0.40, 0.15
DONE_M = 0.011
WRIST_LOW = -2.68       # joint 7 above a spot; the limit is -2.90 and a descent can use 0.15


def log(*a):
    print(*[([round(c, 4) for c in x] if isinstance(x, (list, tuple)) and x and isinstance(x[0], float) else x)
            for x in a], flush=True)


# ---------- seeing ----------
def see(hexes):
    """{name: [x, z]} for blocks whose whole top face shows in the overhead view."""
    v = p.look("overhead")
    found = {}
    for name, (seg, dh) in p.assign_by_colour(p.objects(v), hexes).items():
        if seg is None or dh > 25:
            continue
        pts = [q for q in seg.top_points(0.006) if q[1] < 0.06]
        if len(pts) < 100:
            continue
        b = p.fit_box(pts)
        if min(b.size[0], b.size[2]) < 0.030 or len(pts) < 330:      # partly hidden by the arm
            log("  hidden", name, len(pts), b.size)
            continue
        found[name] = [b.centre[0], b.centre[2]]
    return found


def locate(hexes, known, trust):
    """Look; with trust, a block the arm hides is taken to be where it was last known to be."""
    found = see(hexes)
    if trust:
        found = {**known, **found}
    if len(found) == len(hexes):
        return found
    zs = [c[1] for n, c in {**known, **found}.items() if n not in found] or [0.0]
    side = 0.28 if sum(zs) / len(zs) < 0 else -0.28
    for pose in ([-0.10, 0.32, side], [-0.10, 0.32, -side], [0.0, 0.32, 0.0]):
        go(pose, FAST, 0.02)
        for n, c in see(hexes).items():
            found[n] = c
        if len(found) == len(hexes):
            break
    return found


# ---------- moving ----------
def go(q, speed=SLOW, tol=0.004):
    r = p.move_to(q, speed=speed, tolerance=tol)
    if not r["converged"]:
        log("  not converged", q, r["error_m"], r["ik_residual_max_m"])
    return r


def rise():
    t = p.state()["tcp"]
    if t[1] < TRAVEL_Y - 0.01:
        go([t[0], TRAVEL_Y, t[2]], 0.3, 0.01)


def unwind():
    """Give the last joint room again.

    The arm has a spare joint, and its posture drifts with the path of the tool: circling one
    way winds the last joint towards its limit (-2.90), where the hand twists and a descent
    goes astray. Circling the other way, high up, unwinds it. Practice showed about 0.4 rad
    of spare-joint travel per round.
    """
    ring = [[0.30, 0.32, 0.25], [0.30, 0.32, -0.25], [-0.10, 0.32, -0.25], [-0.10, 0.32, 0.25]]
    t = p.state()["tcp"]
    k = 0 if t[2] > 0 else min(range(4), key=lambda i: p.horizontal_distance(ring[i], t))
    for i in range(4):
        go(ring[(k + i) % 4], 0.7, 0.03)


def hover(x, z):
    """Travel above a spot, with enough wrist room left for the descent."""
    t = p.state()["tcp"]
    if z > 0.03 and x < 0.18 and z - t[2] > 0.10:
        go([-0.10, 0.20, 0.26], 0.6, 0.03)      # coming in this way leaves the wrist most room
    go([x, TRAVEL_Y, z], FAST, 0.004)
    for _ in range(2):
        s = p.state()
        if s["joints"][6] > WRIST_LOW or s["step"] > 1450:
            break
        log("  unwinding, joint 7 at", round(s["joints"][6], 2), "step", s["step"])
        unwind()
        go([x, TRAVEL_Y, z], FAST, 0.004)
        log("  now", round(p.state()["joints"][6], 2), "step", p.state()["step"])


# ---------- choosing ----------
def free(cx, cz, hx, hz, others, m=MARGIN):
    return all(abs(cx - o[0]) >= hx + HALF + m or abs(cz - o[1]) >= hz + HALF + m for o in others)


def grip_plan(c, others):
    """(opening, x offset) that lets both fingers down beside the block, or None."""
    for dx in (0.0, 0.004, -0.004, 0.008, -0.008):
        for w in (0.070, 0.062, 0.056, 0.052):
            if all(free(c[0] + dx, c[1] + s * (w + FT) / 2, FX, FT / 2, others) for s in (1, -1)):
                return w, dx
    return None


def push_plan(c, others, gap=0.010):
    """(cost, direction, distance, start gap) for a slide along x after which the block can be gripped."""
    best = None
    for s in (1, -1):
        px = c[0] - s * (HALF + FX + gap)
        if not free(px, c[1], FX, PUSH_HZ, others):
            continue
        for mm in range(20, 100, 5):
            d = mm / 1000
            end = c[0] + s * d
            mid, hx = (c[0] + end) / 2, HALF + d / 2
            if not free(mid, c[1], hx, HALF, others, 0.002) or not -0.17 < end < 0.30:
                break
            g = grip_plan([end, c[1]], others)
            if g and abs(g[1]) < 0.001:
                cost = d + (0.02 if end > 0.2 or end < -0.1 else 0)
                if best is None or cost < best[0]:
                    best = (cost, s, d, gap)
                break
    if best is None and gap > 0.006:
        return push_plan(c, others, 0.006)      # start closer to the block in a tight spot
    return best


# ---------- acting ----------
def push(c, s, d, gap):
    px = c[0] - s * (HALF + FX + gap)
    rise()
    p.gripper(0.0)
    hover(px, c[1])
    go([px, PUSH_Y, c[1]], 0.2, 0.004)
    go([c[0] + s * (d - HALF - FX), PUSH_Y, c[1]], 0.10, 0.004)
    t = p.state()["tcp"]
    go([t[0] - s * 0.012, PUSH_Y, c[1]], SLOW, 0.006)
    rise()


def pick(c, w, dx):
    rise()
    p.gripper(w)
    x = c[0] + dx
    hover(x, c[1])
    r = go([x, GRASP_Y, c[1]], 0.2, 0.003)
    if r["error_m"] > 0.012:
        log("  descent blocked", r["reached"])
        rise()
        return False
    r = p.close_until_contact(0.003, 0.010)
    log("  closed", r["contact_at"], p.state()["gripper"], p.state()["step"])
    if r["contact_at"] is None:
        p.gripper(w)
        rise()
        return False
    go([x, TRAVEL_Y, c[1]], 0.25, 0.008)
    ok = p.state()["holding"]
    if not ok:
        log("  lost in lift")
        p.gripper(0.07)
    return ok


def place(t, dx):
    x = t[0] + dx
    hover(x, t[2])
    if not p.state()["holding"]:
        log("  lost in carry")
        return False
    go([x, GRASP_Y + 0.002, t[2]], 0.2, 0.003)
    p.gripper(0.060)
    go([x, 0.075, t[2]], 0.2, 0.01)
    p.gripper(0.080)               # success needs the jaw fully open
    go([x, TRAVEL_Y, t[2]], 0.3, 0.01)
    return True


def main(ctx):
    hexes = {o["name"]: o["appearance"]["rgb_hex"] for o in ctx.layout["parts"]}
    goal = {g["a"]: next(t["position"] for t in ctx.layout["targets"] if t["name"] == g["b"])
            for g in ctx.layout["goal"]}
    names = [o["name"] for o in ctx.layout["parts"]]
    known = {}
    trust = False
    for turn in range(14):
        found = locate(hexes, known, trust)
        known.update(found)
        log("TURN", turn, "step", p.state()["step"], {n: [round(c, 4) for c in q] for n, q in found.items()},
            "j7", round(p.state()["joints"][6], 2))
        for n, c in found.items():
            p.claim("object_position", id=names.index(n), position=[c[0], HALF, c[1]])
        todo = [n for n in found if max(abs(found[n][0] - goal[n][0]), abs(found[n][1] - goal[n][2])) > DONE_M]
        if not todo:
            if len(found) == len(names) and not trust:
                break
            trust = False
            continue
        trust = False
        options = []
        for n in todo:
            others = [c for m, c in known.items() if m != n]
            g = goal[n]
            crowded = 0 if free(g[0], g[2], HALF, 0.030 + FT, others) else 1
            grip = grip_plan(found[n], others)
            if grip:
                options.append((crowded, abs(grip[1]) + (0.07 - grip[0]), n, "pick", grip))
            slide = push_plan(found[n], others)
            if slide and not grip:
                options.append((crowded + 0.5, slide[0], n, "push", slide))
        if not options:
            log("  no option", known)
            n = todo[turn % len(todo)]
            options = [(9, 9, n, "pick", (0.052, 0.0))]
        _, _, n, act, how = min(options)
        log("DO", act, n, how, "of", [(o[2], o[3]) for o in options])
        if act == "push":
            push(found[n], *how[1:])
            continue
        if pick(found[n], *how) and place(goal[n], how[1]):
            known[n] = [goal[n][0], goal[n][2]]
            trust = True
    rise()
    log("END", p.state()["step"])
    p.gripper(0.080)
    go([0.0, 0.32, 0.0], FAST, 0.02)


p.run(main)
