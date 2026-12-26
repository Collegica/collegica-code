"""Sort three packed blocks: look, take whichever block the jaw fits round, and where
none fits, slide one out along x (the jaw opens along z) with the closed fingertips."""
from rah import policy as p

H = 0.02            # half a block
T = 0.0207          # finger thickness along z where it passes the block tops (14 mm at the tip)
FX = 0.0110         # half a finger's width along x
TRAVEL_Y = 0.13     # tool height that carries a block over the others
GRASP_Y = 0.020
PUSH_Y = 0.016
PROBE = False
BASE_X = -0.4       # the arm's base; closer to it than NEAR the wrist cannot point down
NEAR = 0.296
NEAR_PUSH = 0.288   # a push tolerates a few millimetres of error
HOME = [0.0, 0.32, 0.0]
WAY = [-1]          # which way round last unwound it
Q0 = []             # joints at the start; the spare joint drifts away from these


class Unreachable(Exception):
    pass


def reachable(x, z, near=NEAR):
    return ((x - BASE_X) ** 2 + z * z) ** 0.5 >= near



def log(*a):
    print(*[round(v, 4) if isinstance(v, float) else v for v in a], flush=True)


def f3(v):
    return [round(q, 4) for q in v]


# ---------------------------------------------------------------- seeing
def top_box(seg):
    pts = seg.world_points()
    if len(pts) < 20:
        return None
    ymax = sorted(q[1] for q in pts)[int(len(pts) * 0.98)]
    top = [q for q in pts if q[1] > ymax - 0.0012]
    if len(top) < 20:
        return None
    b = p.fit_box(top)
    return b.centre[0], b.centre[2], b.size[0], b.size[2], ymax


def see(names):
    """{name: (x, z, size_x, size_z)} from whichever camera shows more of the top."""
    best = {}
    for cam in ("wrist", "overhead"):
        view = p.look(cam)
        for name, (seg, dh) in p.assign_by_colour(p.objects(view), names).items():
            if seg is None or dh > 25:
                continue
            b = top_box(seg)
            if b is None:
                continue
            q = abs(b[2] - 2 * H) + abs(b[3] - 2 * H) + (0.001 if cam == "overhead" else 0)
            if name not in best or q < best[name][0]:
                best[name] = (q, b, cam)
    for n in sorted(best):
        log("  see", n, best[n][2], f3(best[n][1]))
    return {n: v[1] for n, v in best.items()}


# ---------------------------------------------------------------- planning
def sep(a, b):
    """Gap between two rectangles (cx, cz, hx, hz); negative when they overlap."""
    return max(abs(a[0] - b[0]) - a[2] - b[2], abs(a[1] - b[1]) - a[3] - b[3])


def rect(b):
    return (b[0], b[1], max(H, b[2] / 2), max(H, b[3] / 2))


def plan_pick(me, others, least=0.0025):
    """Best (score, dx, dz, opening) for a grasp of `me`."""
    best = None
    r = rect(me)
    for iw in range(0, 14):
        w = 2 * r[3] + 0.006 + 0.002 * iw
        if w > 0.0795:
            break
        for idz in range(-12, 13):
            dz = idz * 0.001
            inner = w / 2 - r[3] - abs(dz)
            if inner < 0.0025:
                continue
            for dx in (0.0, -0.004, 0.004, -0.008, 0.008, 0.012):
                if not reachable(me[0] + dx, me[1] + dz) and least > 0:
                    continue
                room = 0.02
                for s in (-1, 1):
                    fing = (me[0] + dx, me[1] + dz + s * (w / 2 + T / 2), FX, T / 2)
                    for o in others:
                        room = min(room, sep(fing, rect(o)))
                score = min(room, 0.008) + min(inner, 0.006) * 0.5 - 0.15 * abs(dx) - 0.05 * abs(dz)
                if room < least:
                    continue
                if best is None or score > best[0]:
                    best = (score, dx, dz, w)
    return best


def plan_push(todo, blocks, targets):
    best = None
    for n in todo:
        me = blocks[n]
        r = rect(me)
        others = {k: b for k, b in blocks.items() if k != n}
        for s in (-1, 1):
            for i in range(3, 15):
                d = 0.005 * i
                x1 = me[0] + s * d
                if x1 < -0.2 or x1 > 0.3:
                    break
                swept = (me[0] + s * d / 2, me[1], r[2] + d / 2, r[3])
                tool0 = me[0] - s * (r[2] + FX + 0.008)
                tool1 = x1 - s * (r[2] + FX)
                tool = ((tool0 + tool1) / 2, me[1], abs(tool1 - tool0) / 2 + FX, T + 0.001)
                if not (reachable(tool0, me[1], NEAR_PUSH) and reachable(tool1, me[1], NEAR_PUSH)
                        and plan_pick((x1, me[1], me[2], me[3]), [])):
                    continue
                room = min([sep(swept, rect(o)) for o in others.values()] +
                           [sep(tool, rect(o)) for o in others.values()] + [0.02])
                if room < 0.003:
                    continue
                if any(k != n and abs(x1 - t[0]) < 0.072 and abs(me[1] - t[2]) < 0.072
                       for k, t in targets.items()):
                    continue
                moved = dict(blocks)
                moved[n] = (x1, me[1], me[2], me[3])
                gains = [plan_pick(moved[k], [b for j, b in moved.items() if j != k]) for k in todo]
                gains = [g[0] for g in gains if g]
                if not gains:
                    continue
                score = max(gains) + 0.002 * len(gains) - 0.03 * d
                if best is None or score > best[0]:
                    best = (score, n, s, d, tool0, tool1)
    return best


# ---------------------------------------------------------------- moving
def go(x, y, z, speed=0.3, tol=0.004):
    r = p.move_to([x, y, z], speed=speed, tolerance=tol)
    for _ in range(2):                        # the arm may still be swinging: let it arrive
        if tol > 0.003 or r["error_m"] < 0.003 or r["ik_residual_max_m"] > 0.004:
            break
        r = p.move_to([x, y, z], speed=speed, tolerance=tol)
    if r["ik_residual_max_m"] > 0.004:
        log("  out of reach", f3((x, y, z)), "ik", r["ik_residual_max_m"], "step", p.state()["step"])
        raise Unreachable()
    if not r["converged"] or r["error_m"] > tol * 1.5:
        log("  move missed", f3((x, y, z)), "error", r["error_m"], "ik", r["ik_residual_max_m"])
    return r


def drift():
    return sum((a - b) ** 2 for a, b in zip(p.state()["joints"], Q0)) ** 0.5


def home(tol=0.01):
    p.move_to(HOME, speed=0.45, tolerance=tol)


def unwind():
    """Circle the tool to turn the spare joint back towards where it started."""
    p.move_to([p.state()["tcp"][0], 0.2, p.state()["tcp"][2]], speed=0.3, tolerance=0.02)
    home()
    before, way = drift(), WAY[0]
    log("  unwind from", before)
    for _ in range(3):
        for q in ([0.2, 0.25, -0.22 * way], [0.2, 0.25, 0.22 * way], HOME):
            p.move_to(q, speed=0.5, tolerance=0.02)
        now = drift()
        log("   circle", way, "->", now, "step", p.state()["step"])
        if now > before:
            way = -way
            WAY[0] = way
        before = now
        if now < 0.12:
            break


def up():
    t = p.state()["tcp"]
    go(t[0], TRAVEL_Y, t[2], 0.3, 0.01)


def place(name, me, plan, target):
    _, dx, dz, w = plan
    x, z = me[0] + dx, me[1] + dz
    with p.step("pick " + name, at=[x, z], opening=w) as s:
        go(x, TRAVEL_Y, z, 0.35, 0.003)
        p.gripper(w)
        go(x, GRASP_Y + 0.03, z, 0.25, 0.002)
        r = go(x, GRASP_Y, z, 0.12, 0.0015)
        log("  at grasp", f3(r["reached"]), "err", r["error_m"], "step", p.state()["step"])
        p.gripper(0.030)
        st = p.state()
        s.check("holding", st["holding"], jaw=st["gripper"])
        log("  holding", st["holding"], st["gripper"])
        go(x, TRAVEL_Y, z, 0.25, 0.01)
        st = p.state()
        s.check("still holding", st["holding"], jaw=st["gripper"])
        if not st["holding"]:
            return False
    with p.step("place " + name, at=target) as s:
        # the jaw centres the block along z; along x it keeps the grasp offset
        tx, tz = target[0] + dx, target[2]
        for attempt in range(3):
            try:
                home(0.03)                    # out and back the same way: no net twist
                go(tx, TRAVEL_Y, tz, 0.35, 0.003)
                go(tx, GRASP_Y + 0.02, tz, 0.25, 0.004)
                go(tx, GRASP_Y + 0.001, tz, 0.12, 0.002)
                break
            except Unreachable:
                unwind()
        else:
            return True                       # still held, over the home spot: main sorts it out
        s.check("still holding", p.state()["holding"])
        p.gripper(0.050)
        go(tx, TRAVEL_Y, tz, 0.3, 0.01)
        p.gripper(0.08)                       # the goal wants the jaw fully open
    return True


def push(name, me, plan):
    _, _, s, d, x0, x1 = plan
    with p.step("push " + name, sign=s, dist=d):
        go(x0, TRAVEL_Y, me[1], 0.35, 0.004)
        p.gripper(0.0)
        go(x0, PUSH_Y + 0.03, me[1], 0.25, 0.003)
        go(x0, PUSH_Y, me[1], 0.12, 0.002)
        go(x1, PUSH_Y, me[1], 0.10, 0.002)
        go(x1 - s * 0.006, PUSH_Y, me[1], 0.10, 0.003)
        up()


def main(ctx):
    names = {q["name"]: q["appearance"]["rgb_hex"] for q in ctx.layout["parts"]}
    targets = {g["a"]: ctx.target(g["b"]) for g in ctx.layout["goal"]}
    HOME[:] = ctx.layout["home_tcp"]
    Q0[:] = p.state()["joints"]
    if PROBE:
        v = p.look("wrist")
        segs = p.segments(v)
        for sg in (segs.values() if isinstance(segs, dict) else segs):
            if sg.id == 1:
                rows = {}
                for q in sg.world_points():
                    if q[2] > 0:
                        rows.setdefault(int((q[1] - HOME[1]) * 500), []).append(q)
                for k in sorted(rows):
                    zs = [q[2] for q in rows[k]]
                    xs = [q[0] for q in rows[k]]
                    log("  finger y", k * 2, "mm z", min(zs), max(zs), "x", min(xs), max(xs))
    last = {}
    misses = {n: 0 for n in names}
    for turn in range(20):
        if turn:
            home()
            log("home, drift", drift(), "step", p.state()["step"])
        blocks = see(names)
        for n in names:                       # hidden from both cameras: assume it stayed
            if n not in blocks and n in last:
                blocks[n] = last[n]
        last = dict(blocks)
        todo = [n for n in blocks
                if max(abs(blocks[n][0] - targets[n][0]), abs(blocks[n][1] - targets[n][2])) > 0.009]
        log("turn", turn, "step", p.state()["step"], "todo", todo)
        if not todo:
            p.gripper(0.08)
            p.wait(0.5)
            continue
        picks = []
        for n in todo:
            t = targets[n]
            if any(k != n and max(abs(b[0] - t[0]), abs(b[1] - t[2])) < 0.045 for k, b in blocks.items()):
                continue                      # something sits on its target
            g = plan_pick(blocks[n], [b for k, b in blocks.items() if k != n])
            if g:
                picks.append((g[0] - 0.004 * misses[n], n, g))
        n = None
        try:
            if picks:
                _, n, g = max(picks)
                log(" pick", n, f3(g))
                if not place(n, blocks[n], g, targets[n]):
                    p.gripper(0.06)
                continue
            g = plan_push(todo, blocks, targets)
            if g:
                log(" push", g[1], g[2], f3(g[3:]))
                push(g[1], blocks[g[1]], g)
                continue
            loose = [(q[0], n, q) for n in todo for q in
                     [plan_pick(blocks[n], [b for k, b in blocks.items() if k != n], -0.05)] if q]
            log(" no clean plan; least bad grasp of", len(loose))
            if loose:
                _, n, q = max(loose)
                place(n, blocks[n], q, targets[n])
            else:
                p.wait(0.5)
        except Unreachable:
            if n in misses:
                misses[n] += 1
            unwind()


p.run(main)
