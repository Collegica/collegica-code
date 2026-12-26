import json, math
from rah import policy as p

HALF = 0.020          # block half size
FW = 0.011            # finger half width along x
FT = 0.021            # finger thickness along z (jaw axis is world z), widest part beside a block
CARRY = 0.13          # tool height while carrying over the other blocks
LOOK = [0.0, 0.32, 0.0]
DONE = 0.011
PUSH = 0.045
TARGETS = []

def log(*a):
    print(p.state()["step"], *a)

def r3(v):
    return [round(float(x), 4) for x in v]

def faces(view, colours):
    """Whole top faces seen in one view: {name: (x, z)}. Half-hidden blocks are left out."""
    out = {}
    for n, (s, d) in p.assign_by_colour(p.objects(view), colours).items():
        if s is None or d > 25:
            continue
        face = [q for q in s.world_points() if abs(q[1] - 2 * HALF) < 0.004]
        if len(face) < 60:
            continue
        b = p.fit_box(face)
        if b.size[0] < 0.033 or b.size[2] < 0.033 or b.size[0] > 0.062 or b.size[2] > 0.062:
            continue
        c = p.centroid(face)
        out[n] = (c[0], c[2])
    return out

def locate(colours):
    """Centres (x, z) of the blocks: the wrist camera first, the overhead one for what the hand hides."""
    w = faces(p.look("wrist"), colours)
    o = faces(p.look("overhead"), colours)
    log("wrist", {n: r3(c) for n, c in w.items()}, "overhead", {n: r3(c) for n, c in o.items()})
    out = {}
    for n in colours:
        if n in w:
            out[n] = {"x": w[n][0] + 0.0009, "z": w[n][1] - 0.0007}
        elif n in o:
            out[n] = {"x": o[n][0], "z": o[n][1]}
    return out

def gap_rects(ax, az, ah, aw, bx, bz, bh=HALF, bw=HALF):
    """Separation of two axis-aligned rectangles (negative when they overlap)."""
    dx = abs(ax - bx) - ah - bh
    dz = abs(az - bz) - aw - bw
    if dx > 0 and dz > 0:
        return math.hypot(dx, dz)
    return max(dx, dz)

def finger_clearance(x, z, opening, others):
    c = 1.0
    for s in (-1, 1):
        fz = z + s * (opening / 2 + FT / 2)
        for o in others:
            c = min(c, gap_rects(x, fz, FW, FT / 2, o["x"], o["z"]))
    return c

def best_grasp(n, seen):
    b = seen[n]
    others = [seen[m] for m in seen if m != n]
    best = None
    for op in (0.08, 0.07, 0.06, 0.052):
        for dx in (0.0, 0.004, -0.004, 0.008, -0.008):
            c = finger_clearance(b["x"] + dx, b["z"], op, others)
            score = min(c, 0.009) - abs(dx) * 0.3 - (0.08 - op) * 0.05
            if best is None or score > best[0]:
                best = (score, c, op, dx)
    return best

def best_push(todo, seen):
    best = None
    pw = 0.022
    for n in todo:
        b = seen[n]
        others = [seen[m] for m in seen if m != n]
        for d in (-1, 1):
            start = b["x"] - d * (HALF + FW + 0.018)
            end = b["x"] + d * (PUSH - HALF - FW)
            mid, half = (start + end) / 2, abs(end - start) / 2 + FW
            bend = b["x"] + d * PUSH
            c = 1.0
            for o in others:
                c = min(c, gap_rects(mid, b["z"], half, pw, o["x"], o["z"]))
                c = min(c, gap_rects((b["x"] + bend) / 2, b["z"], PUSH / 2 + HALF, HALF, o["x"], o["z"]))
            if bend > 0.27 or bend < -0.2:
                continue
            after = {m: dict(seen[m]) for m in seen}
            after[n]["x"] = bend
            free = sum(best_grasp(m, after)[1] > 0.004 for m in todo)
            room = min(math.hypot(bend - t[0], b["z"] - t[2]) for t in TARGETS)
            score = min(c, 0.006) + 0.004 * free - 0.01 * abs(bend - 0.05) - 0.3 * max(0.0, 0.085 - room)
            if best is None or score > best[0]:
                best = (score, n, d, start, end, c)
    return best

def main(ctx):
    colours = {q["name"]: q["appearance"]["rgb_hex"] for q in ctx.layout["parts"]}
    goal = {g["a"]: list(ctx.target(g["b"])) for g in ctx.layout["goal"]}
    H = 0.02
    TARGETS[:] = list(goal.values())
    placed = {}
    idle = 0
    for cycle in range(20):
        p.move_to([LOOK[0] - 0.05 * (idle % 2), LOOK[1] + 0.04 * (idle % 3), LOOK[2]], speed=0.5, tolerance=0.01)
        seen = locate(colours)
        for spot in ([-0.08, 0.36, 0.0], [0.08, 0.36, 0.0], [0.0, 0.42, 0.0]):
            if all(n in seen or n in placed for n in goal):
                break                          # never act while a block is unaccounted for
            log("cannot see", [n for n in goal if n not in seen and n not in placed])
            p.move_to(spot, speed=0.5, tolerance=0.01)
            more = locate(colours)
            seen = {**seen, **more}
        for n in placed:                       # let go at its target and hidden now: trust the release
            if n not in seen and idle == 0:
                seen[n] = {"x": placed[n][0], "z": placed[n][1]}
        for n in goal:
            if n in seen:
                p.claim("object_position", id=int(n.split("_")[1]), position=[seen[n]["x"], H, seen[n]["z"]])
        todo = [n for n in goal if n not in seen or math.hypot(seen[n]["x"] - goal[n][0], seen[n]["z"] - goal[n][2]) > (DONE if idle == 0 else 0.007)]
        cand = [n for n in todo if n in seen]
        if not cand:
            log("nothing left to do", todo)    # a finished try ends by itself; still here means look again
            idle += 1
            p.gripper(0.08 if idle % 2 else 0.0)
            p.wait(0.3)
            continue
        g = {n: best_grasp(n, seen) for n in cand}
        def place_room(k):
            c = finger_clearance(goal[k][0], goal[k][2], 0.052, [seen[m] for m in seen if m != k])
            return min(c, min([gap_rects(goal[k][0], goal[k][2], HALF, HALF, seen[m]["x"], seen[m]["z"]) for m in seen if m != k] or [1.0]))
        n = max(cand, key=lambda k: g[k][0] + 3 * min(0.0, place_room(k) - 0.003))
        log("GRASPS", {k: [round(a, 4) for a in g[k]] for k in g})
        if g[n][1] < 0.003:
            q = best_push(cand, seen)
            log("PUSH", q)
            if q is not None:
                _, n, d, start, end, c = q
                z = seen[n]["z"]
                with p.step("push " + n, plan=[start, end, z, c]) as s:
                    p.gripper(0.0)
                    p.move_to([start, 0.08, z], speed=0.5, tolerance=0.008)
                    p.move_to([start, H, z], speed=0.3)
                    r = p.move_to([end, H, z], speed=0.12)
                    s.check("converged", r["converged"], error_m=r["error_m"])
                    p.move_to([end - d * 0.012, H, z], speed=0.3, tolerance=0.006)
                    p.move_to([end - d * 0.012, 0.12, z], speed=0.5, tolerance=0.01)
                continue
        score, c, op, dx = g[n]
        x, z = seen[n]["x"] + dx, seen[n]["z"]
        t = goal[n]
        with p.step("pick " + n, at=[x, z], opening=op, clearance=c) as s:
            p.gripper(op)
            p.move_to([x, 0.10, z], speed=0.5, tolerance=0.004)
            r = p.move_to([x, H, z], speed=0.25)
            s.check("down", r["converged"], error_m=r["error_m"])
            p.gripper(0.028)
            st = p.state()
            s.check("holding", st["holding"], gripper=st["gripper"])
            log("closed", st["gripper"], st["holding"])
            p.move_to([x, CARRY, z], speed=0.3, tolerance=0.01)
            st = p.state()
            if not st["holding"]:
                log("LOST after lift", n)
                p.gripper(0.08)
                continue
        with p.step("place " + n, target=t) as s:
            p.move_to([t[0] + dx, CARRY, t[2]], speed=0.4, tolerance=0.006)
            r = p.move_to([t[0] + dx, t[1] + 0.001, t[2]], speed=0.2, tolerance=0.003)
            log("at place", r["error_m"], r["converged"], p.state()["holding"])
            others = [seen[m] for m in seen if m != n]
            op = 0.07 if finger_clearance(t[0] + dx, t[2], 0.07, others) > 0.004 else 0.052
            held = p.state()["holding"]
            p.gripper(op)
            if held:
                placed[n] = (t[0], t[2])
            p.move_to([t[0] + dx, 0.12, t[2]], speed=0.3, tolerance=0.01)
        log("placed", n)
    p.gripper(0.08)
    p.move_to(LOOK, speed=0.5)

p.run(main)
