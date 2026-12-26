"""Sort three clustered blocks to their targets.

Loop: look; pick the best next action from what is seen; act; look again.
- A block whose two z sides (the jaw closes along world z) have room is picked and placed.
- Otherwise a block is first pushed out of the row along x with the closed fingers, which
  moves it at right angles to its close neighbours, and is then picked.
"""
import math
from rah import policy as p

PARK = [-0.2, 0.45, 0.0]    # the arm hides nothing of the bench here
HALF = 0.02                 # half a block (overwritten from the layout)
FINGER_Z = 0.0115           # outer face of a finger beyond its inner face
FINGER_X = 0.0115           # half a finger's width across the jaw axis
OPEN_PICK = 0.058           # jaw opening for the descent
CARRY_Y = 0.125             # carried block's underside is well above standing blocks
GRASP_Y = 0.019
PUSH_Y = 0.017
HOVER_Y = 0.062             # empty fingers just clear the tops of standing blocks
GRIP_EXTRA = 0.0015
EDGE_X = -0.10              # nearer the base than this, straight descents are not dependable
DONE_M = 0.012              # closer than this to its target: leave it alone
FAST, SLOW = 0.45, 0.12


def r4(v):
    return [round(c, 4) for c in v] if isinstance(v, (list, tuple)) else round(v, 4)


def go(step, label, xyz, speed, tol=0.004):
    r = p.move_to(xyz, speed=speed, tolerance=tol)
    step.result[label] = {"to": r4(xyz), "err": r4(r["error_m"]), "at": r["state"]["step"]}
    step.check(label + " converged", r["converged"], error_m=r4(r["error_m"]))
    return r


def glide(step, label, start, end, speed, tol=0.004):
    """Straight move cut into short hops. One long hop near the arm's base lets the tool swing
    centimetres sideways while the joints rearrange themselves; short hops keep it on the line."""
    length = math.dist(start, end)
    near_base = min(start[0], end[0]) < 0.0
    hop = 0.012 if near_base else 0.03
    n = max(1, math.ceil(length / hop))
    r = None
    for i in range(1, n + 1):
        q = [a + (b - a) * i / n for a, b in zip(start, end)]
        r = p.move_to(q, speed=speed, tolerance=tol if i == n else 0.006)
    step.result[label] = {"to": r4(end), "err": r4(r["error_m"]), "at": r["state"]["step"]}
    step.check(label + " converged", r["converged"], error_m=r4(r["error_m"]))
    return r


def descend(step, x, y, z, speed, tol=0.004):
    """Come in above the blocks, then straight down between them."""
    go(step, "above", [x, 0.10, z], FAST, 0.004)
    go(step, "hover", [x, HOVER_Y, z], 0.3, 0.003)
    return glide(step, "down", [x, HOVER_Y, z], [x, y, z], speed, tol)


def rise(step, x, y, z, speed):
    """Straight up out of the blocks, then on to carrying height."""
    glide(step, "out", [x, y, z], [x, HOVER_Y, z], speed)
    return go(step, "up", [x, CARRY_Y, z], speed, 0.015)


def touches_robot(view, seg, margin=3):
    u0, v0, u1, v1 = seg.bbox()
    w, h, ids = view.width, view.height, view.segments
    for v in range(max(0, v0 - margin), min(h, v1 + margin + 1)):
        for u in range(max(0, u0 - margin), min(w, u1 + margin + 1)):
            if ids[v * w + u] == 1:
                return True
    return False


def locate(ctx, step):
    """{name: [x, y, z] centre} of the blocks seen whole, from the overhead camera."""
    view = p.look("overhead")
    colours = {q["name"]: q["appearance"]["rgb_hex"] for q in ctx.layout["parts"]}
    out = {}
    for name, (seg, hue) in p.assign_by_colour(p.objects(view), colours).items():
        if seg is None:
            continue
        if touches_robot(view, seg):
            step.result[name] = "touches robot"
            continue
        box = p.fit_box(seg.top_points(0.006))
        pos = [box.centre[0], box.upper[1] - HALF, box.centre[2]]
        out[name] = pos
        step.result[name] = {"pos": r4(pos), "size": r4(list(box.size)), "hue": round(hue, 1)}
        p.claim("object_position", id=int(name.split("_")[-1]), position=pos)
    return out


def see(ctx, tag):
    with p.step("look " + tag) as s:
        blocks = locate(ctx, s)
        if len(blocks) < len(ctx.layout["parts"]):
            go(s, "park", PARK, 0.6, 0.02)
            blocks = locate(ctx, s)
        s.check("all blocks seen", len(blocks) == len(ctx.layout["parts"]), n=len(blocks))
    return blocks


def room(name, pos, blocks):
    """Spare room (m) for the fingers either side of a block at pos, least of all neighbours."""
    reach_z = OPEN_PICK / 2 + FINGER_Z
    spare = 1.0
    for other, o in blocks.items():
        if other == name:
            continue
        dx = abs(o[0] - pos[0]) - (HALF + FINGER_X)
        dz = abs(o[2] - pos[2]) - (HALF + reach_z)
        spare = min(spare, max(dx, dz))
    return spare


def box_clear(x0, x1, z, half_z, name, blocks):
    """Least gap between a swept box (x0..x1, z +- half_z) and the other blocks."""
    lo, hi = min(x0, x1), max(x0, x1)
    gap = 1.0
    for other, o in blocks.items():
        if other == name:
            continue
        dx = max(lo - (o[0] + HALF), (o[0] - HALF) - hi)
        dz = abs(o[2] - z) - HALF - half_z
        gap = min(gap, max(dx, dz))
    return gap


def best_push(todo, blocks):
    """The push along x that leaves the most blocks pickable. (name, direction, new x)"""
    best = None
    for name in todo:
        b = blocks[name]
        for d in (-1, 1):
            for dist in (0.044, 0.052, 0.06):
                x1 = b[0] + d * dist
                start = b[0] - d * (HALF + FINGER_X + 0.012)
                if not (-0.17 < x1 < 0.27 and -0.19 < start < 0.28):
                    continue
                if box_clear(start - FINGER_X, start + FINGER_X, b[2], 0.012, name, blocks) < 0.003:
                    continue        # no room to lower the closed fingers
                if box_clear(b[0] - d * HALF, x1 + d * HALF, b[2], HALF, name, blocks) < 0.003:
                    continue        # it would run into another block
                after = dict(blocks)
                after[name] = [x1, b[1], b[2]]
                good = sum(1 for n in todo if room(n, after[n], after) > 0.003)
                if room(name, after[name], after) <= 0.003:
                    good -= 1
                # The arm folds up close to its base: avoid coming down there, least of all
                # astride a block (the later pick at x1).
                fold = max(0.0, EDGE_X - start) + 2 * max(0.0, EDGE_X - x1) if abs(b[2]) < 0.2 else 0.0
                score = 10 * good - 20 * dist - abs(x1 - 0.05) - 30 * fold
                if best is None or score > best[0]:
                    best = (score, name, d, x1)
    return best


def push(name, b, d, x1):
    contact = HALF + FINGER_X
    start = b[0] - d * (contact + 0.012)
    with p.step("push " + name, frm=r4(b), to_x=r4(x1)) as s:
        p.gripper(0.0)
        descend(s, start, PUSH_Y, b[2], 0.25)
        end = x1 - d * (contact - 0.004)        # 4 mm more: the tool lags its command
        glide(s, "push", [start, PUSH_Y, b[2]], [end, PUSH_Y, b[2]], 0.12)
        back = end - d * 0.012
        go(s, "back", [back, PUSH_Y, b[2]], 0.2)
        rise(s, back, PUSH_Y, b[2], 0.3)


def transfer(name, b, target):
    with p.step("pick " + name, at=r4(b)) as s:
        here = p.state()["tcp"]
        if here[1] < CARRY_Y - 0.03:
            go(s, "rise", [here[0], CARRY_Y, here[2]], FAST, 0.02)
        p.gripper(OPEN_PICK)
        descend(s, b[0], GRASP_Y, b[2], 0.2, 0.003)
        r = p.close_until_contact(increment=0.002, extra=GRIP_EXTRA)
        s.result["contact_at"] = r["contact_at"]
        s.check("holding", r["state"]["holding"])
        if not r["state"]["holding"]:
            p.gripper(OPEN_PICK)
            rise(s, b[0], GRASP_Y, b[2], 0.3)
            return False
        r = rise(s, b[0], GRASP_Y, b[2], 0.25)
        s.check("still holding", r["state"]["holding"])
        if not r["state"]["holding"]:
            p.gripper(OPEN_PICK)
            return False
    with p.step("place " + name, target=r4(target)) as s:
        r = go(s, "over", [target[0], CARRY_Y, target[2]], 0.35, 0.004)
        s.check("still holding", r["state"]["holding"])
        if r["state"]["holding"]:
            go(s, "lower", [target[0], GRASP_Y + 0.001, target[2]], 0.15, 0.003)
        s.result["released_at"] = r4(p.state()["tcp"])
        p.gripper(OPEN_PICK)
        go(s, "leave", [target[0], CARRY_Y, target[2]], 0.3, 0.02)
    return True


def choose(blocks, goals, failures):
    """("pick", name), ("push", move), ("forced", name) or ("done", None)."""
    todo = [n for n in goals if n in blocks and p.horizontal_distance(blocks[n], goals[n]) > DONE_M]
    if not todo:
        return "done", None
    ready = []
    for n in todo:
        t = goals[n]
        blocked = any(abs(o[0] - t[0]) < 0.05 and abs(o[2] - t[2]) < 0.065
                      for m, o in blocks.items() if m != n)     # something stands on its target
        space = room(n, blocks[n], blocks)
        if space > 0.002 and not blocked:
            ready.append((failures[n], -min(space, 0.01), n))
    if ready:
        return "pick", min(ready)[2]
    move = best_push(todo, blocks)
    if move:
        return "push", move
    # no clean option: take the roomiest one
    return "forced", max(todo, key=lambda k: room(k, blocks[k], blocks) - 0.01 * failures[k])


def main(ctx):
    global HALF
    HALF = ctx.layout["parts"][0]["height_m"] / 2
    goals = {g["a"]: ctx.target(g["b"]) for g in ctx.layout["goal"]}
    goals = {n: (t if isinstance(t, (list, tuple)) else t["position"]) for n, t in goals.items()}
    failures = {n: 0 for n in goals}
    for turn in range(14):
        blocks = see(ctx, str(turn))
        kind, what = choose(blocks, goals, failures)
        print("turn", turn, kind, what, flush=True)
        if kind == "done":
            if len(blocks) == len(goals):
                with p.step("retract"):
                    p.gripper(ctx.devices["gripper"]["open"])   # fully open: judged as released
                    p.move_to(PARK, speed=0.5)
                    p.wait(0.5)
        elif kind == "push":
            push(what[1], blocks[what[1]], what[2], what[3])
        elif not transfer(what, blocks[what], goals[what]):
            failures[what] += 1
    here = p.state()["tcp"]                     # out of turns: still let go and pull back
    p.gripper(ctx.devices["gripper"]["open"])
    p.move_to([here[0], 0.2, here[2]], speed=0.3)
    p.move_to(PARK, speed=0.5)


p.run(main)
