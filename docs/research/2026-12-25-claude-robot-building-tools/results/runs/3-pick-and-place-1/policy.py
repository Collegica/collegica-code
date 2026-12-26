"""Pick up the peg and stand it on the target: hover, look, lower, grip, lift, carry, lower, let go, back off.

One generator (`plan`) runs the sequence; each `yield` is one 50 Hz control step. If the camera shows the
peg was not picked up, or was left off target, and there is time, the sequence is tried again.
"""
import math
import numpy as np

L1, L2, SH, EL = .12, .10, math.radians(120), math.radians(150)
DT = 1 / 50
UP, DOWN = 0.0, -.050          # lift: travel height, and gripping height (finger tips about 9 mm off the table)
PRESS = -.0510                 # placing height: 1 mm lower, so the peg is on the table before the fingers open
OPEN, CLOSED = 0.0, .014
VEL, ACC = 1.85, 7.0           # joint limits for smooth moves, below the bench's 2 rad/s ramp
CARRY_VEL = 0.8                # preferred speed with the peg in hand: it creeps outward along the pads in fast swings
PLACED_BY = 13.0               # carry faster than that if needed to have let go by about this time (s)
PLACE_S = 3.0                  # from the end of the carry to letting go (s)
CYCLE_S = 9.0                  # do not start another try with less time than this


def fk(s, e):
    return np.array([L1*math.cos(s) + L2*math.cos(s + e), L1*math.sin(s) + L2*math.sin(s + e)])


def ik(p):
    """Every in-range (shoulder, elbow) that puts the gripper over p. Never empty: a spot just past a joint limit
    (camera error at the edge of reach) gives the closest pose at the limit instead."""
    x, y = p
    c = (x*x + y*y - L1*L1 - L2*L2) / (2*L1*L2)
    c = min(1.0, max(-1.0, c))
    out, edge = [], []
    for e in (math.acos(c), -math.acos(c)):
        s = math.atan2(y, x) - math.atan2(L2*math.sin(e), L1 + L2*math.cos(e))
        s = math.atan2(math.sin(s), math.cos(s))
        q = np.array([np.clip(s, -SH, SH), np.clip(e, -EL, EL)])
        (out if abs(s) <= SH and abs(e) <= EL else edge).append(q)
    return out or [min(edge, key=lambda q: np.linalg.norm(fk(*q) - p))]


def swing_time(d, vel=VEL):
    """Shortest smooth move of d radians."""
    return max(1.875*d/vel, math.sqrt(5.774*d/ACC))


def nearest(p, q):
    return min(ik(p), key=lambda s: np.max(np.abs(s - q)))


class Policy:
    def __init__(self):
        self.q = np.zeros(2); self.lift = UP; self.grip = OPEN
        self.obs = None; self.gen = self.plan()

    def act(self, obs):
        self.obs = obs
        next(self.gen, None)
        return dict(shoulder=float(self.q[0]), elbow=float(self.q[1]), lift=self.lift, grip=self.grip)

    # --- building blocks -------------------------------------------------------------------------------
    def wait(self, seconds):
        for _ in range(round(seconds / DT)): yield

    def swing(self, goal, seconds=0):
        """Smooth (zero start and end speed and acceleration) joint move, both joints arriving together."""
        a, b = self.q.copy(), np.array(goal); d = float(np.max(np.abs(b - a)))
        n = max(1, math.ceil(max(swing_time(d), seconds) / DT))
        for k in range(1, n + 1):
            u = k/n; self.q = a + (b - a)*(u**3*(10 - 15*u + 6*u*u)); yield

    def raise_to(self, z, speed):
        while abs(z - self.lift) > 1e-9:
            self.lift += float(np.clip(z - self.lift, -speed*DT, speed*DT)); yield

    def look(self, seconds):
        """Average the noisy camera; returns the peg position."""
        s = []
        for _ in range(round(seconds / DT)): s.append(self.obs["peg_xy"]); yield
        return np.median(s, axis=0)

    @staticmethod
    def aim(spot, along, start):
        """Arm pose near `start` (same elbow side) that puts a peg held `along` metres up the pads (link 2 direction)
        over `spot`. Returns the pose and how far off it still is, which is nonzero only at a joint limit."""
        side, q = math.copysign(1, start[1]), np.array(start)
        held = lambda q: fk(*q) + along*np.array([math.cos(q[0] + q[1]), math.sin(q[0] + q[1])])
        for _ in range(8):
            x, y = spot - (held(q) - fk(*q))
            c = min(1.0, max(-1.0, (x*x + y*y - L1*L1 - L2*L2) / (2*L1*L2)))
            e = side*min(math.acos(c), EL)
            s = math.atan2(y, x) - math.atan2(L2*math.sin(e), L1 + L2*math.cos(e))
            s = math.atan2(math.sin(s), math.cos(s))
            q = np.array([min(SH, max(-SH, s)), e])
        return q, float(np.linalg.norm(held(q) - spot))

    # --- the job ---------------------------------------------------------------------------------------
    def plan(self):
        tgt = np.array(self.obs["target_xy"])
        while True:
            peg = yield from self.look(.4)
            # Choose the pair of arm poses (elbow left or right) with the least travel.
            pairs = [(a, b) for a in ik(peg) for b in ik(tgt)]
            pick, place = min(pairs, key=lambda ab: swing_time(np.max(np.abs(ab[0] - self.q)))
                       + 1.5*swing_time(np.max(np.abs(ab[1] - ab[0]))))
            # On a long carry the peg creeps outward, so grip it a little inboard to leave it room on the pads.
            lead = float(np.interp(np.max(np.abs(place - pick)), [1.5, 3.5], [0, .004]))
            inboard, off = self.aim(peg, -lead, pick)
            if off < .0005: pick = inboard
            yield from self.swing(pick)
            yield from self.wait(.15)
            yield from self.raise_to(DOWN, .09)
            yield from self.wait(.15)
            self.grip = CLOSED
            yield from self.wait(.55)
            yield from self.raise_to(UP, .08)
            yield from self.wait(.1)
            # Did the peg come up with the gripper?
            seen = yield from self.look(.2)
            hand = fk(self.obs["shoulder"], self.obs["elbow"])
            if np.linalg.norm(seen - hand) > .015 or min(self.obs["grip_left"], self.obs["grip_right"]) > .0115:
                self.grip = OPEN
                yield from self.wait(.5)
                if self.obs["t"] < 15 - CYCLE_S: continue
                return
            goal = nearest(tgt, self.q)
            slow = swing_time(np.max(np.abs(goal - self.q)), CARRY_VEL)
            yield from self.swing(goal, min(slow, PLACED_BY - PLACE_S - self.obs["t"]))
            yield from self.wait(.15)
            # The peg may have crept along the pads. Turn its offset into the hand frame and re-aim with it.
            seen = yield from self.look(.3)
            s, e = self.obs["shoulder"], self.obs["elbow"]; off = seen - fk(s, e)
            along = float(np.clip(off @ [math.cos(s + e), math.sin(s + e)], -.012, .012))   # across the pads it is centred
            goal, off = self.aim(tgt, along, self.q)
            if off > .002 and self.obs["t"] < 10:       # at a joint limit: see whether the other elbow side does better
                best = min((self.aim(tgt, along, q) for q in ik(tgt)), key=lambda g: g[1])
                if best[1] < off - .001 and self.obs["t"] + swing_time(np.max(np.abs(best[0] - self.q))) < 11.5: goal = best[0]
            yield from self.swing(goal)
            yield from self.wait(.15)
            yield from self.raise_to(DOWN + .006, .08)
            yield from self.raise_to(PRESS, .02)
            yield from self.wait(.25)
            # Open gently at first so the peg is not flicked, then fully.
            while self.grip > OPEN:
                self.grip = max(OPEN, self.grip - (.012 if self.grip > .006 else .03)*DT); yield
            yield from self.wait(.25)
            yield from self.raise_to(UP, .05)
            seen = yield from self.look(.3)
            if np.linalg.norm(seen - tgt) < .0035 or self.obs["t"] > 15 - CYCLE_S: return


_p = None


def reset():
    global _p
    _p = None


def act(obs):
    global _p
    if _p is None: _p = Policy()
    return _p.act(obs)
