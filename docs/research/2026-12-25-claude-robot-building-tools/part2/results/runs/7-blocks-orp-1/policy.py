"""Sort three clustered blocks: look, pick whatever the jaw can straddle, push a block
clear when a neighbour is in the way, and look again after every action."""
from rah import policy as p

H = 0.02                 # half a block
FX, FT = 0.012, 0.0155   # finger half width (x) and thickness (z), the jaw closes along z
APPROACH = 0.056         # jaw opening when straddling a block
CARRY, HIGH = 0.15, 0.27
PARKS = ([0.0, 0.32, 0.0], [-0.05, 0.32, 0.28], [-0.05, 0.32, -0.28])
DONE = 0.012
BASE = -0.4              # the arm's base; too close to it the tool cannot be held high
NEAR = 0.30


def radius(x, z):
    return ((x - BASE) ** 2 + z ** 2) ** 0.5


def outward(x, z):
    """The nearest place, straight away from the base, where the arm can hold carry height."""
    r = radius(x, z)
    if r >= NEAR:
        return x, z
    return BASE + (x - BASE) * NEAR / r, z * NEAR / r


def full(b):
    return min(b.size[0], b.size[2]) >= 0.030


def slide(x, z):
    """Close to the base the arm reaches only low down. Such a block is gripped by its outer
    part, by sliding the open jaw in along the bench. Returns (grip x, entry x)."""
    if radius(x, z) >= NEAR - 0.005:
        return x, x
    entry = BASE + max(0.0, (NEAR + 0.004) ** 2 - z * z) ** 0.5
    grip = min(x + 0.012, max(x, entry))
    return grip, max(grip, entry)


class Sorter:
    def __init__(self, ctx):
        self.parts = {q["name"]: q["appearance"]["rgb_hex"] for q in ctx.layout["parts"]}
        self.goal = {}
        for g in ctx.layout["goal"]:
            self.goal[g["a"]] = list({t["name"]: t["position"] for t in ctx.layout["targets"]}[g["b"]])
        self.pos = {}
        self.size = {}
        self.fails = {}

    # ---------- seeing
    def look_once(self, need):
        found = {}
        for cam in ("overhead", "wrist"):
            segs = p.objects(p.look(cam))
            if not segs:
                continue
            for n, (seg, dh) in p.assign_by_colour(segs, self.parts).items():
                if seg is None or dh > 25 or n in found:
                    continue
                pts = seg.top_points(0.004)
                if len(pts) < 20:
                    continue
                b = p.fit_box(pts)
                if full(b) and max(b.size[0], b.size[2]) < 0.065:
                    found[n] = b
            if all(n in found for n in need):
                break
        for n, b in found.items():
            self.pos[n] = [b.centre[0], b.upper[1] - H, b.centre[2]]
            self.size[n] = max(b.size[0], b.size[2])
        return found

    def see(self):
        need = set(self.parts)
        need -= set(self.look_once(need))
        for park in PARKS:
            if not need:
                break
            self.go(park[0], park[1], park[2], 0.4)
            need -= set(self.look_once(need))
        print("see", p.state()["step"], {n: [round(c, 4) for c in v] for n, v in self.pos.items()}, "missing", need)
        return need

    # ---------- moving
    def go(self, x, y, z, speed=0.35, tol=0.004):
        r = p.move_to([x, y, z], speed=speed, tolerance=tol)
        if not r["converged"] or r["ik_residual_max_m"] > 0.004:
            print("  move", [round(c, 3) for c in (x, y, z)], "err", r["error_m"], "ik", r["ik_residual_max_m"])
        return r

    def up(self, y=CARRY, speed=0.3):
        t = p.state()["tcp"]
        if t[1] < y - 0.005:
            ox, oz = outward(t[0], t[2])
            if (ox, oz) != (t[0], t[2]) and t[1] < 0.058:
                self.go(t[0], 0.06, t[2], 0.15)
            if y > 0.09:
                self.go(ox, y, oz, speed)
            elif (ox, oz) == (t[0], t[2]):
                self.go(t[0], y, t[2], speed)

    def above(self, x, z, opening):
        """Carry height, jaw set, then just clear of the block tops over (x, z)."""
        ox, oz = outward(x, z)
        self.go(ox, CARRY, oz)
        p.gripper(opening)
        self.go(x, 0.07 if (ox, oz) == (x, z) else 0.06, z, 0.3, 0.002)

    # ---------- planning
    def others(self, n):
        return [(m, v) for m, v in self.pos.items() if m != n]

    def blockers(self, n, x, z, opening=APPROACH):
        reach = opening / 2 + FT + H + 0.002
        return [m for m, v in self.others(n)
                if abs(v[0] - x) < H + FX + 0.003 and abs(v[2] - z) < reach]

    def boxed(self, n):
        """Blocks in the way of the open jaw, slide included."""
        x, _, z = self.pos[n]
        a, b = slide(x, z)
        return [m for k in range(4) for m in self.blockers(n, a + (b - a) * k / 3, z)]

    def target_busy(self, n):
        t = self.goal[n]
        return [m for m, v in self.others(n) if abs(v[0] - t[0]) < 0.044 and abs(v[2] - t[2]) < 0.062]

    def done(self, n):
        return n in self.pos and p.horizontal_distance(self.pos[n], self.goal[n]) < DONE

    def plan_push(self, todo):
        best = None
        for n in todo:
            x, _, z = self.pos[n]
            for s, gap in ((-1, 0.014), (1, 0.014), (-1, 0.009), (1, 0.009), (-1, 0.004), (1, 0.004)):
                start = x - s * (H + FX + gap)
                bad = 0
                # room for the closed fingers to come down behind the block
                for m, v in self.others(n):
                    if abs(v[0] - start) < H + FX + 0.002 and abs(v[2] - z) < H + 0.0155 + 0.003:
                        bad += 10
                for k in range(8, 34):
                    d = 0.003 * k
                    e = x + s * d
                    if not -0.24 <= e <= 0.30:
                        break
                    hit = 0
                    for m, v in self.others(n):
                        lo, hi = min(x, e) - 0.04, max(x, e) + 0.04
                        if abs(v[2] - z) < 0.043 and lo - 0.003 < v[0] < hi + 0.003:
                            hit += 1
                    for m, t in self.goal.items():
                        if m != n and abs(e - t[0]) < 0.046 and abs(z - t[2]) < 0.066:
                            hit += 1
                    save = self.pos[n]
                    self.pos[n] = [e, save[1], z]
                    # 5 mm of slack for where the block really ends up
                    free = [q for q in todo if not self.boxed(q)
                            and not any(abs(abs(v[0] - self.pos[q][0]) - (H + FX + 0.003)) < 0.006
                                        and abs(v[2] - self.pos[q][2]) < 0.066
                                        and abs(v[0] - self.pos[q][0]) > H + FX
                                        for _, v in self.others(q))]
                    self.pos[n] = save
                    if not free:
                        continue
                    rs = radius(start, z)
                    reach = (20 + 100 * max(0, 0.275 - rs) if rs < 0.275 else 0) + 10 * max(0, NEAR - radius(e, z))
                    if radius(e + 0.012, z) < 0.254:
                        reach += 20
                    cost = reach + 100 * (0.014 - gap) + 10 * bad + 10 * hit + d * 20 - 2 * len(free) + (0.3 if s > 0 else 0) + self.fails.get(n, 0)
                    if best is None or cost < best[0]:
                        best = (cost, n, s, d, gap)
        return best

    # ---------- acting
    def push(self, n, s, d, gap=0.014):
        x, _, z = self.pos[n]
        with p.step("push " + n, start=[x, z], direction=s, distance=d) as st:
            self.up()
            sx = x - s * (H + FX + gap)
            self.above(sx, z, 0.0)
            self.go(sx, 0.02, z, 0.15, 0.003)
            r = self.go(x + s * (d - H - 0.0105), 0.02, z, 0.08, 0.002)
            st.result["error_m"] = r["error_m"]
            # back off; when pushing towards the base, all the way to where the arm can rise
            self.go(sx if s < 0 else x + d - H - 0.0105 - 0.012, 0.02, z, 0.15)
            self.up()
            p.gripper(0.08)

    def pick_place(self, n):
        x, y, z = self.pos[n]
        t = self.goal[n]
        opening = APPROACH + (0.008 if self.size[n] > 0.0425 and not self.blockers(n, x, z, 0.066) else 0.0)
        with p.step("pick " + n, at=[x, z]) as st:
            self.up()
            gx, ex = slide(x, z)
            near = radius(gx, z) < 0.34
            self.above(ex, z, opening)
            r = self.go(ex, 0.019, z, 0.07 if near else 0.12, 0.002)
            if ex - gx > 0.001:
                r = self.go(gx, 0.019, z, 0.08, 0.002)
            if r["error_m"] > 0.009:
                print("  descent went astray", r["reached"])
                self.up()
                self.go(*PARKS[0])
                self.fails[n] = self.fails.get(n, 0) + 1
                return False
            gy, off = r["reached"][1], gx - x
            c = p.close_until_contact(0.002, 0.008)
            if ex - gx > 0.001:
                self.go(gx, gy + 0.008, z, 0.08)
                self.go(ex, gy + 0.008, z, 0.12)
            self.up(0.08, 0.15)
            h = p.state()
            st.result["contact"] = c["contact_at"]
            st.check("holding", h["holding"], gripper=h["gripper"])
            if not h["holding"]:
                p.gripper(0.08)
                self.up()
                self.fails[n] = self.fails.get(n, 0) + 1
                return False
        with p.step("place " + n, at=t) as st:
            self.up(CARRY)
            self.go(t[0] + off, CARRY, t[2], 0.35)
            self.go(t[0] + off, 0.06, t[2], 0.3, 0.002)
            r = self.go(t[0] + off, gy + 0.0015, t[2], 0.12, 0.002)
            st.check("still holding", p.state()["holding"])
            p.gripper(0.06)
            p.wait(0.15)
            self.go(t[0] + off, 0.08, t[2], 0.2)
            p.gripper(0.08)
        self.pos[n] = [t[0], t[1], t[2]]
        return True

    def run(self):
        for turn in range(30):
            self.see()
            todo = [n for n in self.parts if n in self.pos and not self.done(n)]
            if not todo:
                self.up(HIGH)
                p.gripper(0.08)
                self.go(*PARKS[0])
                p.wait(0.5)
                if turn > 25 or len(self.pos) == len(self.parts):
                    # a success would have ended the episode; look once more with a clear view
                    self.see()
                    if all(self.done(n) for n in self.parts):
                        global DONE
                        DONE = max(0.004, DONE - 0.003)
                continue
            free = [n for n in todo if not self.boxed(n)]
            ready = [n for n in free if not self.target_busy(n)]
            if ready or (free and len(todo) == 1):
                # fewest failures first, then the one farthest from its neighbours
                n = min(ready or free, key=lambda q: (self.fails.get(q, 0),
                                                           radius(self.pos[q][0], self.pos[q][2]) < NEAR - 0.005, -min(
                    [p.horizontal_distance(self.pos[q], v) for _, v in self.others(q)] or [1.0])))
                print("pick", n, "free", free, "step", p.state()["step"])
                ok = self.pick_place(n)
                print("  ->", ok, p.state()["step"])
                continue
            b = self.plan_push(todo)
            print("push plan", b)
            if b is None:
                self.pick_place(todo[turn % len(todo)])
            else:
                self.push(*b[1:])


p.run(lambda ctx: Sorter(ctx).run())
