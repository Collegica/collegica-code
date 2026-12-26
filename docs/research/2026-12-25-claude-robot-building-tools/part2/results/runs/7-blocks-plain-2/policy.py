"""Sort three clustered blocks onto their colour-matched targets (Panda, cameras only).

The jaw closes along world z and cannot be turned, and a finger (about 14 mm thick)
does not fit in the gap between two blocks that are neighbours along z.  So:
  - look (wrist camera, straight down on the cluster),
  - pick any block whose two z sides are free,
  - if there is none, push one block out of the row along x with the closed jaw, look again.
The IK keeps the tool pointing down but lets the elbow drift; for blocks at +z the last
joint can run into its limit, and with the elbow nearly in plane the hand creeps sideways.
So the elbow is swung out when it gets near that plane (`prepare_elbow`), and every descent is
checked (position, twist, tilt); a bad one is backed out, the elbow is moved, and it is retried.
Everything is re-measured after each action, so a slip or a bump only costs time.
"""
import math

import rah.policy as p

HALF = 0.02          # half a block
F_X = 0.011          # half the finger's width along x
F_T = 0.014          # finger thickness along z
OPEN = 0.060         # jaw opening used near other blocks
CARRY_Y = 0.115
LOOK_Y = 0.24
FAST, SLOW, PUSH = 0.45, 0.15, 0.12


def log(*a):
    print(p.state()["step"], *a, flush=True)


def go(x, y, z, speed=FAST, tol=0.007, what=""):
    # A loose tolerance on purpose: while move_to waits for the last millimetres the hand can
    # creep sideways in some elbow positions.  Returning early and holding still does not.
    r = p.move_to([x, y, z], speed=speed, tolerance=tol)
    if not r["converged"] or r["ik_residual_max_m"] > 0.004:
        log("  poor move", what, [round(c, 4) for c in (x, y, z)], r["error_m"], r["ik_residual_max_m"])
    return r


def twist():
    """Yaw and tilt of the hand in degrees (0, 0 when it is square to the world)."""
    m = p.look("wrist").world_from_optical
    return (math.degrees(math.atan2(m[0][0], -m[2][0])),
            math.degrees(math.asin(max(-1.0, min(1.0, m[1][0])))))


def square(x, z, dx=0.007, dz=0.005, dy=None):
    """Is the hand where it was sent, and straight?"""
    t = p.state()["tcp"]
    yaw, tilt = twist()
    ok = abs(t[0] - x) < dx and abs(t[2] - z) < dz and abs(yaw) < 5 and abs(tilt) < 3
    if dy is not None:
        ok = ok and abs(t[1] - dy) < 0.008
    if not ok:
        log("  not square: tcp", [round(c, 4) for c in t], "for", round(x, 4), round(z, 4),
            "yaw", round(yaw, 1), "tilt", round(tilt, 1), [round(j, 2) for j in p.state()["joints"]])
    return ok


class Sorter:
    def __init__(self, ctx):
        self.ctx = ctx
        self.colours = {q["name"]: q["appearance"]["rgb_hex"] for q in ctx.layout["parts"]}
        self.goal = {g["a"]: list(ctx.target(g["b"])) if not isinstance(ctx.target(g["b"]), dict)
                     else ctx.target(g["b"])["position"] for g in ctx.layout["goal"]}
        self.pos = {}
        self.fails = {}

    # ---------------------------------------------------------------- seeing
    def look(self, cam="wrist"):
        v = p.look(cam)
        segs = [s for s in p.objects(v, 60)]
        seen = {}
        if segs:
            for n, (s, d) in p.assign_by_colour(segs, self.colours).items():
                if s is None or d > 25:
                    continue
                pts = s.top_points(0.006)
                if len(pts) < 20:
                    continue
                b = p.fit_box(pts)
                if min(b.size[0], b.size[2]) < 0.028:      # partly hidden or cut off
                    log("  partial view", cam, n, b.size)
                    if n in self.pos or n in seen:
                        continue
                seen[n] = [b.centre[0], b.upper[1], b.centre[2]]
        self.pos.update(seen)
        log("look", cam, {n: [round(c, 4) for c in q] for n, q in seen.items()})
        return seen

    def placed(self, n):
        a, b = self.pos[n], self.goal[n]
        return abs(a[0] - b[0]) ** 2 + abs(a[2] - b[2]) ** 2 < 0.013 ** 2 and a[1] < 0.05

    def todo(self):
        return [n for n in self.goal if n not in self.pos or not self.placed(n)]

    def view_pose(self):
        """Where to look from: over the blocks that are left, inside easy reach."""
        known = [self.pos[n] for n in self.todo() if n in self.pos]
        if not known:
            return 0.02, 0.32, 0.0
        x = sum(q[0] for q in known) / len(known)
        z = sum(q[2] for q in known) / len(known)
        far = min(q[0] for q in known) < -0.03
        return max(x, 0.0), (0.32 if far else LOOK_Y), max(-0.2, min(0.2, z))

    def prepare_elbow(self, side):
        log("prepare elbow", side)
        go(0.0, 0.10, 0.30 * side, what="elbow")
        go(0.0, 0.32, 0.0, what="elbow home")
        log("  joints", [round(j, 2) for j in p.state()["joints"]])

    def descend(self, x, y, z, what):
        """Go down at (x, z); on a bad arrival back off, rearrange the elbow, try again."""
        j3 = p.state()["joints"][2]
        if abs(j3) < 0.40 and x < 0.09:          # elbow nearly in plane: the hand creeps there
            self.prepare_elbow(1)
        for attempt in range(3):
            go(x, 0.09, z, what=what + " above")
            if square(x, z, 0.01, 0.01):
                go(x, y, z, SLOW * 1.5, what=what + " down")
                p.wait(0.12)
                if square(x, z, dy=y):
                    return True
                p.wait(0.25)
                if square(x, z, dy=y):
                    return True
            go(x, 0.12, z, what=what + " back up")
            go(0.0, 0.32, 0.0, what="reset")
            self.prepare_elbow(1 if attempt % 2 == 0 else -1)
        return False

    # ---------------------------------------------------------------- planning
    def blockers(self, n, x=None, z=None):
        """Blocks a finger would hit when straddling block n."""
        x = self.pos[n][0] if x is None else x
        z = self.pos[n][2] if z is None else z
        out = []
        for m, q in self.pos.items():
            if m != n and abs(q[0] - x) < F_X + HALF + 0.005 \
                    and abs(q[2] - z) < OPEN / 2 + F_T + HALF + 0.003:
                out.append(m)
        return out

    def push_plan(self):
        best = None
        for n in self.todo():
            x, _, z = self.pos[n]
            row = self.blockers(n)
            if not row:
                continue
            for d in (-1, 1):
                # far enough that every z neighbour is clear of the fingers
                end = (max if d > 0 else min)(self.pos[m][0] + d * 0.052 for m in row)
                end = (max if d > 0 else min)(end, x + d * 0.02)
                start = x - d * (HALF + F_X + 0.012)
                bad = 0.0
                for m, q in self.pos.items():
                    if m == n:
                        continue
                    if abs(q[0] - start) < HALF + F_X + 0.002 and abs(q[2] - z) < HALF + F_T + 0.002:
                        bad += 10                                     # no room for the jaw
                    if abs(q[2] - z) < 2 * HALF + 0.001 and (q[0] - x) * d > 0 \
                            and (end - q[0]) * d > -2 * HALF - 0.004:
                        bad += 10                                     # would hit m
                for t in self.goal.values():
                    if abs(t[0] - end) < 0.06 and abs(t[2] - z) < 0.075:
                        bad += 2
                if not -0.2 < end < 0.3:
                    bad += 5
                if end < -0.09:
                    bad += 1                                          # awkward, close to the base
                if start < -0.14:
                    bad += 1
                left = 0
                after = dict(self.pos)
                self.pos = dict(after)
                self.pos[n] = [end, after[n][1], z]
                left = sum(1 for m in self.todo() if self.blockers(m))
                self.pos = after
                cost = bad + left + 3 * abs(end - x) + 0.5 * abs(end - 0.05)
                if best is None or cost < best[0]:
                    best = (cost, n, d, start, end)
        return best

    # ---------------------------------------------------------------- acting
    def push(self, plan):
        cost, n, d, start, end = plan
        z = self.pos[n][2]
        log("push", n, "dir", d, "from", round(self.pos[n][0], 4), "to", round(end, 4), "cost", round(cost, 2))
        p.gripper(0.0)
        if not self.descend(start, 0.018, z, "push"):
            return
        stop = end - d * (HALF + F_X - 0.001)
        go(stop, 0.018, z, PUSH, what="push")
        p.wait(0.1)
        go(stop - d * 0.008, 0.018, z, what="push back off")
        go(stop - d * 0.008, 0.10, z, what="push up")
        self.pos[n][0] = end

    def pick_place(self, n):
        x, _, z = self.pos[n]
        t = self.goal[n]
        p.gripper(OPEN)
        if not self.descend(x, 0.019, z, "pick"):
            return False
        c = p.close_until_contact(0.002, 0.006)
        log("grip", n, "contact", c["contact_at"], "holding", c["state"]["holding"], c["state"]["gripper"])
        if c["contact_at"] is None:
            p.gripper(OPEN)
            go(x, 0.12, z)
            return False
        go(x, CARRY_Y, z, 0.3, what="lift")
        s = p.state()
        if not s["holding"]:
            log("  lost it on the lift", n)
            p.gripper(OPEN)
            go(x, 0.12, z)
            return False
        go(t[0], CARRY_Y, t[2], what="carry")
        go(t[0], t[1] + 0.001, t[2], SLOW * 1.3, what="lower")
        p.wait(0.15)
        if not square(t[0], t[2]):
            p.wait(0.6)
        log("release", n, "holding", p.state()["holding"])
        p.gripper(OPEN)
        go(t[0], 0.10, t[2], 0.3, what="leave")
        self.pos[n] = [t[0], 0.04, t[2]]
        return True

    def run(self):
        self.look("wrist")
        if len(self.pos) < 3:
            self.look("overhead")
        for turn in range(30):
            left = self.todo()
            if not left:
                go(0.02, 0.32, 0.0)
                p.gripper(0.08)
                p.wait(0.3)
                self.pos = {}
                self.look("overhead")
                self.look("wrist")
                left = self.todo()
                if not left:
                    go(*self.ctx.layout["home_tcp"])
                    p.wait(1.0)
                    continue
            known = [n for n in left if n in self.pos]
            if len(known) < len(left):
                go(0.02, 0.32, 0.0)
                self.look("wrist")
                self.look("overhead")
                known = [n for n in left if n in self.pos]
                if not known:
                    p.wait(0.3)
                    continue
            # look again from above the blocks that are left
            go(*self.view_pose(), what="view")
            self.look("wrist")
            known = [n for n in self.todo() if n in self.pos]
            free = [n for n in known if not self.blockers(n)]
            if free:
                # nearest its own target last keeps the carry clear; prefer few failures
                n = min(free, key=lambda n: (self.fails.get(n, 0), -self.pos[n][0]))
                if not self.pick_place(n):
                    self.fails[n] = self.fails.get(n, 0) + 1
            elif known:
                self.push(self.push_plan())


def main(ctx):
    Sorter(ctx).run()


p.run(main)
