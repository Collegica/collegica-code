"""Pick-and-place controller: look, reach, grasp, carry, release, check, and redo if the peg is off.

The pads are flat and the peg is round, so a fast swing makes the peg roll along the pads. The carry is
therefore slow, its path is bent so the outward pushes partly cancel, and the peg is grasped off-centre so what
creep is left is shared between both halves of the pad. Before lowering, the camera is used to see where the peg sits in the hand.

Every step waits for the measured joints to arrive and stop, with a timeout so it can never hang.
"""
import math
import numpy as np

L1, L2, SH, EL = .12, .10, math.radians(120), math.radians(150)
DOWN, UP, OPEN, CLOSED = -.055, 0., 0., .014
PEG_GRIP = .008            # finger travel at which the pads meet a 12 mm radius peg
CARRY_RATE, CARRY_MAX_S = 1.0, 7.0    # peak joint speed (rad/s) while holding the peg, longest carry
REDO_MM, REDO_BEFORE_S = 3.5, 9.0

def sides(xy):
    """Every in-range (shoulder, elbow) that puts the gripper over xy; the least bad one if none is."""
    x, y = xy
    c = min(1., max(-1., (x*x + y*y - L1*L1 - L2*L2) / (2*L1*L2)))
    out = []
    for e in (math.acos(c), -math.acos(c)):
        s = math.atan2(y, x) - math.atan2(L2*math.sin(e), L1 + L2*math.cos(e))
        s = math.atan2(math.sin(s), math.cos(s))
        out.append((max(0., abs(s) - SH) + max(0., abs(e) - EL), s, e))
    least = min(o[0] for o in out)
    return [(float(np.clip(s, -SH, SH)), float(np.clip(e, -EL, EL))) for o, s, e in out if o <= least + 1e-3]

def travel(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))

# --- carry path: shape a smooth joint move so the peg hardly creeps along the pads ---
CREEP = 8.8                # mm of creep per m/s of outward push, fitted on practice seeds 0-4
_U = np.linspace(0, 1, 121)
_F = 10*_U**3 - 15*_U**4 + 6*_U**5
_B = np.stack([np.sin(k*math.pi*_F) for k in (1, 2, 3)])      # bends; all start and end at rest

def carry_time(a, b):
    return min(CARRY_MAX_S, max(.3, 1.875*travel(a, b)/CARRY_RATE))

def shape(a, b, coef, T):
    """Joint paths for many bends at once: coef (n, 2, 3) -> shoulder, elbow (n, 121)."""
    bend = coef @ _B
    return a[0] + (b[0] - a[0])*_F + bend[:, 0], a[1] + (b[1] - a[1])*_F + bend[:, 1]

def judge(s, e, T):
    """Cost in mm: half the predicted span of creep on the way, plus penalties for joint limits, speed and jerkiness."""
    dt = T/120
    x, y = L1*np.cos(s) + L2*np.cos(s + e), L1*np.sin(s) + L2*np.sin(s + e)
    vx, vy = np.gradient(x, dt, axis=1), np.gradient(y, dt, axis=1)
    ax, ay = np.gradient(vx, dt, axis=1), np.gradient(vy, dt, axis=1)
    push = -(ax*np.cos(s + e) + ay*np.sin(s + e))
    creep = CREEP*np.cumsum(push, axis=1)*dt
    ws, we = np.abs(np.diff(s, axis=1)).max(1)/dt, np.abs(np.diff(e, axis=1)).max(1)/dt
    over = np.maximum(0, np.abs(s).max(1) - SH) + np.maximum(0, np.abs(e).max(1) - EL)
    fast = np.maximum(0, ws - 1.8) + np.maximum(0, we - 1.8)
    lo, hi = np.minimum(0, creep.min(1)), np.maximum(0, creep.max(1))
    return (hi - lo)/2 + 200*over + 50*fast + .3*np.hypot(ax, ay).max(1), (hi + lo)/2

def bend_path(a, b, T, rounds=40, n=60):
    """Small seeded random search (cross-entropy) for the bend with the least creep.
    Returns cost, bend, and the middle of the creep span in mm."""
    rng = np.random.default_rng(0); mean, sd = np.zeros((2, 3)), np.full((2, 3), .6)
    best = (math.inf, mean, 0.)
    if travel(a, b) < .3: rounds, n, sd = 1, 2, sd*0
    for _ in range(rounds):
        c = mean + sd*rng.normal(size=(n, 2, 3)); c[0] = mean; c[1] = best[1]
        cost, creep = judge(*shape(a, b, c, T), T)
        o = np.argsort(cost)[:10]
        if cost[o[0]] < best[0]: best = (float(cost[o[0]]), c[o[0]], float(creep[o[0]]))
        mean, sd = c[o].mean(0), c[o].std(0) + 1e-3
    return best

def ik_pick(peg, target, near):
    """Pose to grasp the peg in: the elbow side with the least creep and time, set off-centre to split the creep."""
    best = None
    for q in sides(peg):
        for t in sides(target):
            T = carry_time(q, t); cost, _, mid = bend_path(q, t, T)
            score = cost + .3*(T + travel(q, near)/2)
            if best is None or score < best[0]: best = (score, q, mid)
    q, mid = best[1], min(6., max(-6., best[2]))/1000
    s = q[0] + q[1]
    return same_side(np.array(peg) + mid*np.array([math.cos(s), math.sin(s)]), q)

def same_side(xy, q):
    """Joint angles for a small shift from pose q, never flipping the elbow."""
    x, y = xy
    e = math.copysign(math.acos(min(1., max(-1., (x*x + y*y - L1*L1 - L2*L2) / (2*L1*L2)))), q[1])
    s = math.atan2(y, x) - math.atan2(L2*math.sin(e), L1 + L2*math.cos(e))
    return float(np.clip(q[0] + math.remainder(s - q[0], 2*math.pi), -SH, SH)), float(np.clip(e, -EL, EL))

def ik_place(xy, a):
    """Elbow side at the target for a carry starting from pose a."""
    return min(sides(xy), key=lambda t: bend_path(a, t, carry_time(a, t))[0] + .3*carry_time(a, t))

def fk(s, e):
    return np.array([L1*math.cos(s) + L2*math.cos(s + e), L1*math.sin(s) + L2*math.sin(s + e)])

class Controller:
    def __init__(self):
        self.cmd = dict(shoulder=0., elbow=0., lift=UP, grip=OPEN)
        self.cam, self.last, self.still, self.run = [], None, 0, self.plan()
        self.obs = None

    def act(self, obs):
        self.obs = obs
        q = np.array([obs[k] for k in ("shoulder", "elbow", "lift", "grip_left", "grip_right")])
        tol = np.array([.0008, .0008, .0001, .00005, .00005])      # per 20 ms step
        moving = self.last is None or bool(np.any(np.abs(q - self.last) > tol))
        self.still = 0 if moving else self.still + 1
        self.last = q
        self.cam.append(obs["peg_xy"])
        next(self.run, None)
        return dict(self.cmd)

    # each helper is a generator: one yield per control step
    def wait(self, n):
        for _ in range(n): yield

    def go(self, timeout, **cmd):
        """Command a move, then wait until arm and lift have arrived and everything has stopped."""
        self.cmd.update(cmd); self.still = 0
        for k in range(int(timeout*50)):
            yield
            o, c = self.obs, self.cmd
            there = (abs(o["shoulder"] - c["shoulder"]) < .004 and abs(o["elbow"] - c["elbow"]) < .004
                     and abs(o["lift"] - c["lift"]) < .002)
            if k >= 5 and there and self.still >= 5: return

    def look(self, n):
        """Average n fresh camera readings (the peg must be at rest)."""
        self.cam = []
        yield from self.wait(n)
        return np.mean(self.cam[-n:], axis=0)

    def carry(self, b):
        """Slow joint move for use while holding the peg; long ones are bent to cancel creep."""
        a = (self.cmd["shoulder"], self.cmd["elbow"])
        T = carry_time(a, b)
        coef = bend_path(a, b, T)[1]
        s, e = shape(a, b, coef[None], T)
        n = int(math.ceil(T*50))
        for k in range(1, n + 1):
            self.cmd.update(shoulder=float(np.interp(k/n, _U, s[0])), elbow=float(np.interp(k/n, _U, e[0]))); yield
        yield from self.go(1.0)

    def plan(self):
        target = np.array(self.obs["target_xy"])
        peg = yield from self.look(15)
        while True:
            q = ik_pick(peg, target, (self.obs["shoulder"], self.obs["elbow"]))
            yield from self.go(3.5, lift=UP, grip=OPEN, shoulder=q[0], elbow=q[1])
            yield from self.go(1.2, lift=DOWN)
            yield from self.go(1.0, grip=CLOSED)
            missed = min(self.obs["grip_left"], self.obs["grip_right"]) > PEG_GRIP + .003
            if not missed:
                yield from self.go(1.2, lift=UP)
                yield from self.carry(ik_place(target, (self.cmd["shoulder"], self.cmd["elbow"])))
                seen = yield from self.look(15)
                tip = fk(self.obs["shoulder"], self.obs["elbow"])
                yield from self.carry(same_side(tip + target - seen, (self.cmd["shoulder"], self.cmd["elbow"])))     # shift so the peg, not the hand, is on target
                yield from self.go(1.2, lift=DOWN)
            yield from self.go(1.0, grip=OPEN)
            yield from self.go(1.2, lift=UP)
            peg = yield from self.look(15)
            if np.linalg.norm(peg - target)*1000 <= REDO_MM or self.obs["t"] > REDO_BEFORE_S: return

_c = None

def reset():
    global _c
    _c = Controller()

def act(obs):
    return _c.act(obs)
