"""Sort three clustered blocks onto their targets.

Loop: park the arm, look, decide, act. The jaw closes along world z and cannot turn, so a block
with a neighbour beside it in z has no room for the fingers. Blocks with free sides are picked
first; when none is free, one is slid out of the row along x with the closed jaw. Every decision
starts from a fresh look, so anything dropped, moved or turned is simply handled again.
"""
import math
from rah import policy as p

PARKS = [[-0.2, 0.45, 0.0], [-0.2, 0.45, 0.25], [-0.2, 0.45, -0.25]]
HALF = 0.02              # half a block (set from the layout in main)
OPEN_PICK = 0.060        # narrower than fully open: smaller footprint beside neighbours
FINGER_X = 0.012         # half the finger's extent along x
JAW_REACH_Z = 0.055      # from the tool to the outside of a finger at OPEN_PICK (generous)
EXTRA = 0.004            # past first contact; 1 to 6 mm all held in practice
PLACED = 0.011           # nearer than this to its target counts as placed (the task allows 0.018)
PUSHES = (0.050, 0.043)
H = 0.12                 # travel height for short hops (a carried block clears the others by 6 cm)
HIGH = 0.27
BASE_X = -0.4            # the arm's own column (from the arm's descriptor in main)
# Measured in practice with careful 1 cm steps: closer to the column than this the elbow reaches
# its limit and the tool flies off. Between about 4 and 20 cm height it needs R_ANY; down at the
# bench it can go in to R_LOW.
R_ANY = 0.290
R_LOW = 0.252
R_CAREFUL = 0.42
R_ENTER = 0.355          # come down out here before sliding in low: the elbow then folds the good way


def radius(x, z):
    return math.hypot(x - BASE_X, z)


def out_to(x, z, r):
    """The nearest x, moving away from the arm's base at the same z, with radius r or more."""
    return x if radius(x, z) >= r else BASE_X + math.sqrt(max(0.0, r * r - z * z))


def go_above(x, z, speed=0.5, tolerance=0.006):
    """To (x, H, z) by way of a higher point where the low route would pass too near the base."""
    here = p.state()["tcp"]
    if here[1] > 0.2 or radius(x, z) < 0.36 or radius(here[0], here[2]) < 0.36:
        if here[1] < 0.2:
            p.move_to([here[0], HIGH, here[2]], speed=0.5, tolerance=0.02)
        p.move_to([x, HIGH, z], speed=0.6, tolerance=0.02)
        return p.move_to([x, H, z], speed=0.5, tolerance=tolerance)
    return p.move_to([x, H, z], speed=speed, tolerance=tolerance)


def descend(x, y, z, speed=0.2):
    """Straight down. Near the base the arm may refold on the way and swing the tool a centimetre or
    two, so there it goes slowly, stops just above the blocks, and goes on only once it is in line."""
    if radius(x, z) < R_CAREFUL:
        for k in range(4):
            r = p.move_to([x, 0.062, z], speed=0.07, tolerance=0.005)
            e = math.hypot(r["reached"][0] - x, r["reached"][2] - z)
            if e < 0.005:
                break
            print("not in line", round(e, 4), r["ik_residual_max_m"])
            p.wait(0.2)
        return p.move_to([x, y, z], speed=0.05)
    return p.move_to([x, y, z], speed=speed)


def park_at(park):
    here = p.state()["tcp"]
    if here[1] < 0.2 and radius(here[0], here[2]) < 0.40:
        p.move_to([here[0], HIGH, here[2]], speed=0.5, tolerance=0.02)
    p.move_to(park, speed=0.6, tolerance=0.02)


def fit_top(points):
    """Smallest rectangle around the top face: centre x, centre z, turn in degrees (-45..45), sides."""
    best = None
    for deg in range(-45, 45, 1):
        a = math.radians(deg)
        c, s = math.cos(a), math.sin(a)
        us = [q[0] * c + q[2] * s for q in points]
        vs = [-q[0] * s + q[2] * c for q in points]
        lu, hu, lv, hv = min(us), max(us), min(vs), max(vs)
        area = (hu - lu) * (hv - lv) + 1e-7 * abs(deg)
        if best is None or area < best[0]:
            u, v = (lu + hu) / 2, (lv + hv) / 2
            best = (area, u * c - v * s, u * s + v * c, deg, hu - lu, hv - lv)
    return best[1:]


def touches_robot(view, seg, margin=3):
    u0, v0, u1, v1 = [int(k) for k in seg.bbox()]
    for v in range(max(0, v0 - margin), min(view.height, v1 + margin + 1)):
        for u in range(max(0, u0 - margin), min(view.width, u1 + margin + 1)):
            if view.segments[v * view.width + u] == 1:
                return True
    return False


def locate(ctx, names, tag):
    """{name: dict(x, z, y, yaw)} for every block that can be seen clearly."""
    seen = {}
    with p.step("look " + tag) as s:
        for park in PARKS:
            park_at(park)
            view = p.look("overhead")
            found = p.assign_by_colour(p.objects(view), {n: ctx.part(n)["appearance"]["rgb_hex"] for n in names})
            for n, (seg, hue) in found.items():
                if n in seen or seg is None or hue > 25 or touches_robot(view, seg):
                    continue
                pts = seg.top_points()
                if len(pts) < 150:
                    continue
                x, z, yaw, a, b = fit_top(pts)
                top = max(q[1] for q in pts)
                seen[n] = {"x": x, "z": z, "top": top, "yaw": yaw, "sides": (round(a, 4), round(b, 4))}
                p.claim("object_position", id=int(n.split("_")[-1]), position=[x, top - HALF, z])
            if len(seen) == len(names):
                break
        s.check("all seen", len(seen) == len(names))
        for n in sorted(seen):
            q = seen[n]
            print("%5d %s x %.4f z %.4f top %.3f yaw %d %s" % (p.state()["step"], n, q["x"], q["z"], q["top"], q["yaw"], q["sides"]))
    return seen


def jaw_room(n, seen):
    """Smallest spare distance (m) between the open fingers at n and any other block. >0 is free."""
    room = 1.0
    for m, q in seen.items():
        if m == n:
            continue
        ext = HALF * (abs(math.cos(math.radians(q["yaw"]))) + abs(math.sin(math.radians(q["yaw"]))))
        gx = abs(q["x"] - seen[n]["x"]) - ext - FINGER_X
        gz = abs(q["z"] - seen[n]["z"]) - ext - JAW_REACH_Z
        room = min(room, max(gx, gz))
    return room


def way_in(n, seen):
    """x where the tool comes down for block n: right above it, or out in front of it near the base."""
    q = seen[n]
    if radius(q["x"], q["z"]) >= R_ANY:
        return q["x"]
    for r in (R_ENTER, 0.32, R_ANY):
        xs = out_to(q["x"], q["z"], r)
        if strip_free(n, seen, xs):
            break
    return xs


def strip_free(n, seen, xs):
    q = seen[n]
    return all(m == n or abs(o["z"] - q["z"]) > JAW_REACH_Z + HALF or o["x"] < q["x"] or o["x"] - xs > 2 * HALF + 0.004
               for m, o in seen.items())


def corridor_free(n, seen):
    """Near the base the tool comes in along the bench from +x: is that strip empty?"""
    q = seen[n]
    xs = out_to(q["x"], q["z"], R_ANY)
    if xs <= q["x"]:
        return True
    if radius(q["x"], q["z"]) < R_LOW - 0.004:
        return False
    return strip_free(n, seen, xs)


def push_start(q, d):
    return q["x"] - d * (HALF * (1.4 if abs(q["yaw"]) > 12 else 1.0) + FINGER_X + 0.012)


def plan_push(todo, seen, targets):
    """Best (score, name, direction, length, ...) for sliding a block along x with the closed jaw."""
    best = None
    for n in todo:
        q = seen[n]
        for d in (-1, 1):
            for length in PUSHES:
                start = push_start(q, d)
                end = q["x"] + d * length
                tool_end = end - d * (HALF + FINGER_X)
                clear = 1.0
                for m, o in seen.items():
                    if m == n:
                        continue
                    # where the jaw comes down
                    clear = min(clear, max(abs(o["x"] - start) - HALF - FINGER_X, abs(o["z"] - q["z"]) - HALF - 0.022))
                    # what the block sweeps over
                    lo, hi = min(q["x"], end), max(q["x"], end)
                    gx = max(lo - o["x"], o["x"] - hi) - 2 * HALF
                    gz = abs(o["z"] - q["z"]) - 2 * HALF
                    clear = min(clear, max(gx, gz))
                for t in targets.values():
                    clear = min(clear, max(abs(t[0] - end) - 0.045, abs(t[2] - q["z"]) - 0.085))
                after = dict(seen)
                after[n] = dict(q, x=end, yaw=0)
                freed = sum(1 for m in todo if jaw_room(m, after) > 0 and (m == n or corridor_free(m, after)))
                score = min(clear, 0.006) * 1000 + freed + (2 if abs(q["yaw"]) > 12 else 0)
                score += 0 if d > 0 else 0.5
                if radius(end, q["z"]) < R_ANY:
                    score -= 1.5
                elif length == PUSHES[0]:
                    score += 0.3
                if radius(start, q["z"]) < R_ANY or radius(tool_end, q["z"]) < R_LOW + 0.005 or radius(end, q["z"]) < R_LOW:
                    score -= 1000
                if best is None or score > best[0]:
                    best = (score, n, d, length, clear, freed)
    return best


def push(n, d, length, q):
    with p.step("slide " + n, direction=d, length=length) as s:
        x0, z = push_start(q, d), q["z"]
        p.gripper(0.0)
        go_above(x0, z)
        r = descend(x0, 0.02, z)
        s.check("down", r["converged"], error_m=r["error_m"])
        x1 = q["x"] + d * (length - HALF - FINGER_X)
        r = p.move_to([x1, 0.02, z], speed=0.1)
        print("push", n, d, length, "end", r["reached"], r["error_m"], r["ik_residual_max_m"])
        x2 = x1 - d * 0.012
        if radius(x2, z) < R_ANY:
            x2 = out_to(x2, z, R_ANY) if d < 0 else x2
        p.move_to([x2, 0.02, z], speed=0.15, tolerance=0.006)
        p.move_to([x2, H, z], speed=0.5, tolerance=0.01)


def transfer(ctx, n, seen, target, extra):
    """Pick n where it was seen and set it down on its target. True if it was still held at the end."""
    q = seen[n]
    x, z, y = q["x"], q["z"], q["top"] - HALF
    xs = way_in(n, seen)
    with p.step("pick " + n) as s:
        p.gripper(OPEN_PICK)
        go_above(xs, z, tolerance=0.005)
        r = descend(xs, y, z)
        if xs > x:
            r = p.move_to([x, y, z], speed=0.12)
            print("low approach", n, xs, r["reached"], r["error_m"], r["ik_residual_max_m"])
        s.check("down", r["converged"], error_m=r["error_m"])
        blocked = r["reached"][1] - y > 0.012
        if blocked:
            print("BLOCKED", n, r["reached"])
        r = p.close_until_contact(increment=0.002, extra=extra)
        p.wait(0.15)
        st = p.state()
        off = [st["tcp"][0] - x, st["tcp"][1] - y]
        print("%5d grasp %s extra %.4f contact %s grip %.4f hold %s off %.4f %.4f" % (
            st["step"], n, extra, r["contact_at"], st["gripper"], st["holding"], off[0], off[1]))
        if xs > x:
            xs = out_to(x, z, R_ANY + 0.01)
            p.move_to([xs, y + 0.003, z], speed=0.12)
        r = p.move_to([xs, H, z], speed=0.25 if radius(xs, z) >= R_CAREFUL else 0.12, tolerance=0.008)
        s.check("held", r["state"]["holding"])
        if not r["state"]["holding"]:
            print("LOST at lift", n)
            p.gripper(0.08)
            return False
    with p.step("place " + n) as s:
        tx, tz, ty = target[0] + off[0], target[2], target[1] + off[1]
        r = go_above(tx, tz, speed=0.35) if radius(xs, z) < 0.36 else p.move_to([tx, H, tz], speed=0.35, tolerance=0.006)
        if not r["state"]["holding"]:
            print("LOST in carry", n)
            p.gripper(0.08)
            return False
        r = p.move_to([tx, ty + 0.001, tz], speed=0.15, tolerance=0.003)
        s.check("low", r["converged"], error_m=r["error_m"])
        print("%5d low %s reached %s hold %s" % (r["state"]["step"], n, [round(k, 4) for k in r["reached"]], r["state"]["holding"]))
        p.gripper(OPEN_PICK)
        p.wait(0.1)
        p.move_to([tx, H, tz], speed=0.4, tolerance=0.01)
        p.gripper(ctx.devices["gripper"]["open"])
    return True


def main(ctx):
    global HALF, BASE_X
    BASE_X = ctx.devices["arm"]["frames"]["base"]["xyz"][0]
    names = [q["name"] for q in ctx.layout["parts"]]
    HALF = ctx.layout["parts"][0]["height_m"] / 2
    goal = {g["a"]: g["b"] for g in ctx.layout["goal"]}
    targets = {n: ctx.target(goal[n]) for n in goal}
    extra = EXTRA
    tries = {n: 0 for n in names}
    for turn in range(14):
        seen = locate(ctx, names, str(turn))
        todo = [n for n in seen if n in goal and
                math.hypot(seen[n]["x"] - targets[n][0], seen[n]["z"] - targets[n][2]) > PLACED]
        if not todo:
            p.gripper(ctx.devices["gripper"]["open"])
            if len(seen) == len(names):
                p.wait(1.0)
            continue

        def taken(n):
            return any(m != n and abs(q["x"] - targets[n][0]) < 0.05 and abs(q["z"] - targets[n][2]) < 0.075
                       for m, q in seen.items())
        free = [n for n in todo if jaw_room(n, seen) > 0 and abs(seen[n]["yaw"]) <= 12
                and not taken(n) and corridor_free(n, seen)]
        print("rooms", {n: round(jaw_room(n, seen), 4) for n in todo}, "free", free)
        if free:
            n = max(free, key=lambda k: (-tries[k], radius(seen[k]["x"], seen[k]["z"]) >= R_ANY, min(jaw_room(k, seen), 0.02)))
            tries[n] += 1
            transfer(ctx, n, seen, targets[n], extra)
            continue
        score, n, d, length, clear, freed = plan_push(todo, seen, targets)
        print("PUSH", n, d, length, "clear %.4f freed %d score %.2f" % (clear, freed, score))
        if score < -500:                       # no slide is reachable: take the roomiest block as it is
            n = max(todo, key=lambda k: (-tries[k], corridor_free(k, seen), jaw_room(k, seen)))
            tries[n] += 1
            transfer(ctx, n, seen, targets[n], extra)
            continue
        push(n, d, length, seen[n])


p.run(main)
