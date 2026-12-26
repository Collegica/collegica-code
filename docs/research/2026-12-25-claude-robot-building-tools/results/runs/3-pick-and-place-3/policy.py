"""Pick up the round peg and stand it on the target. Interface: reset(), act(obs); see bench.py.

Sequence: hover over the peg, lower with the fingers open, close, lift, carry, correct, lower, open, lift clear.
The peg creeps outward between the pads while the arm swings, so the carry is slow, and before lowering
the camera is used to work out where the peg sits in the gripper and the arm is moved to make up for it.
Each step ends when the measured joints have settled where they were sent (or after a time cap).
"""
import math
import numpy as np

L1, L2 = .12, .10                              # link lengths, m
SH_MAX, EL_MAX = math.radians(120), math.radians(150)
DOWN, UP = -.0545, 0.                          # lift: pad tips about 4 mm above the table / clear of the peg
OPEN, SHUT = 0., .014                          # finger travel; pads meet the peg at about 0.008
TURN, CARRY = 1.8, .8                          # top joint speed we ask for, rad/s: empty / holding the peg
TAIL = 4.0                                     # s kept free after the carry
LIMIT = 15.
CREEP = .0092                                  # s, creep per unit of centrifugal acceleration x time
OFFSET = .004                                  # m, most we grip the peg off the middle of the pads
CAM_BIAS, CAM_MEAN = .00058, .00015            # spread of the camera's fixed offset / of an averaged reading, m
TOL = dict(shoulder=.003, elbow=.003, lift=.0015)


def fk(s, e):
    return np.array([L1*math.cos(s) + L2*math.cos(s+e), L1*math.sin(s) + L2*math.sin(s+e)])


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


def ik(xy):
    """Both elbow solutions inside the joint limits. If xy is just out of reach, the closest pose found."""
    x, y = xy
    c = (x*x + y*y - L1*L1 - L2*L2) / (2*L1*L2)
    e0 = math.acos(max(-1., min(1., c)))
    out = []
    for e in (e0, -e0):
        s = wrap(math.atan2(y, x) - math.atan2(L2*math.sin(e), L1 + L2*math.cos(e)))
        if abs(s) > SH_MAX:                    # stop the shoulder at its limit and point the forearm at xy
            s = math.copysign(SH_MAX, s)
            e = wrap(math.atan2(y - L1*math.sin(s), x - L1*math.cos(s)) - s)
        e = max(-EL_MAX, min(EL_MAX, e))
        out.append((float(np.linalg.norm(fk(s, e) - (x, y))), s, e))
    best = min(o[0] for o in out)
    return [(s, e) for miss, s, e in out if miss <= best + 1e-6]


def far(p, q):
    return max(abs(p[0] - q[0]), abs(p[1] - q[1]))


def carry_time(a, b, t):
    return max(.3, min(LIMIT - TAIL - t, 1.5 * far(a, b) / CARRY))


def creep(a, b, T):
    """Predicted slide of the peg along the pads in a carry from pose a to b (m). Centrifugal; CREEP was measured."""
    u = (np.arange(40) + .5) / 40
    w, v = u*u*(3 - 2*u), 6*u*(1 - u) / T
    s, e = b[0] - a[0], b[1] - a[1]
    return CREEP * T * float(np.mean((s*v)**2 * L1*np.cos(a[1] + w*e) + ((s + e)*v)**2 * L2))


def shifted(xy, x, near):
    """Pose near `near` that puts a peg standing at xy a distance x along the pads."""
    pose = near
    for _ in range(4):
        yaw = pose[0] + pose[1]
        pose = min(ik(np.array(xy) - x*np.array([math.cos(yaw), math.sin(yaw)])), key=lambda p: far(p, near))
    yaw = pose[0] + pose[1]
    miss = np.linalg.norm(fk(*pose) + x*np.array([math.cos(yaw), math.sin(yaw)]) - xy)
    return pose, float(miss)


class Policy:
    def __init__(self):
        self.step, self.t0, self.seen, self.held = 0, 0., [], ([], [])
        self.cmd = dict(shoulder=0., elbow=0., lift=UP, grip=OPEN)
        self.start = self.goal = self.pick = (0., 0.)
        self.T = 0.

    def aim(self, pose, speed, longest=9.):
        """Begin a smooth joint move to pose."""
        self.start, self.goal = (self.cmd["shoulder"], self.cmd["elbow"]), pose
        self.T = max(.3, min(longest, 1.5 * far(pose, self.start) / speed))   # smoothstep peaks at 1.5x its mean

    def look(self, obs, k):
        """Store camera-minus-gripper for a still gripper that holds the peg (k: 0 at pick-up, 1 at the target)."""
        s, e = obs["shoulder"], obs["elbow"]
        self.held[k].append([*(np.array(obs["peg_xy"]) - fk(s, e)), s + e])

    def slip(self):
        """How far the peg sits along the pads now. The pads centre it the other way, which exposes the camera offset."""
        A, b = [], []
        for k in (0, 1):
            dx, dy, yaw = np.mean(self.held[k], 0)
            for i, (r, u) in enumerate(((dx, math.cos(yaw)), (dy, math.sin(yaw)))):
                row = [0.]*4; row[k] = u; row[2+i] = 1.
                A.append(np.array(row)/CAM_MEAN); b.append(r/CAM_MEAN)
        for i in (2, 3):
            row = np.zeros(4); row[i] = 1/CAM_BIAS; A.append(row); b.append(0.)
        return float(np.linalg.lstsq(np.array(A), np.array(b), rcond=None)[0][1])

    def travel(self, t):
        u = min(1., (t - self.t0) / self.T)
        w = u*u*(3 - 2*u)
        for n, s, g in zip(("shoulder", "elbow"), self.start, self.goal):
            self.cmd[n] = s + w*(g - s)
        return u >= 1.

    def settled(self, obs, *names):
        return all(abs(obs[n] - self.cmd[n]) < TOL[n] for n in names)

    def next(self, t):
        self.step, self.t0 = self.step + 1, t

    def act(self, obs):
        t, dt = obs["t"], obs["t"] - self.t0
        if self.step <= 2:                     # peg untouched: average the noisy camera
            self.seen.append(obs["peg_xy"])
        peg, tgt = np.mean(self.seen, 0), obs["target_xy"]

        if self.step == 0:                     # look briefly, then set off
            if len(self.seen) >= 10:
                self.next(t)
                here = (self.cmd["shoulder"], self.cmd["elbow"])
                best = None
                for p in ik(peg):              # pick the pair of poses in which the peg creeps least
                    start = t + 1.5*far(p, here)/TURN + 2.5
                    for g in ik(tgt):
                        T = carry_time(p, g, start)
                        c = creep(p, g, T)
                        cost = abs(c) + 1e-4*(T + far(p, here))
                        if best is None or cost < best[0]: best = (cost, p, g, c)
                _, self.pick, self.place, c = best
                self.off = -max(-OFFSET, min(OFFSET, c/2))
                while abs(self.off) > 1e-4 and shifted(peg, self.off, self.pick)[1] > 2e-4:
                    self.off /= 2              # at the edge of the reach: grip nearer the middle
                self.pick = shifted(peg, self.off, self.pick)[0]
                self.aim(self.pick, TURN)
        elif self.step == 1:                   # travel to the peg
            if self.travel(t):
                self.next(t); self.aim(shifted(peg, self.off, self.pick)[0], TURN)
        elif self.step == 2:                   # small correction with the better average
            if self.travel(t) and (self.settled(obs, "shoulder", "elbow") and dt > self.T + .1 or dt > 1.5):
                self.next(t); self.cmd["lift"] = DOWN
        elif self.step == 3:                   # lower
            if dt > .65 and self.settled(obs, "lift") or dt > 1.2:
                self.next(t); self.cmd["grip"] = SHUT
        elif self.step == 4:                   # close
            if dt > .7:
                self.next(t); self.cmd["lift"] = UP
        elif self.step == 5:                   # lift
            if self.settled(obs, "shoulder", "elbow"): self.look(obs, 0)
            if dt > .65 and self.settled(obs, "lift") or dt > 1.2:
                self.next(t)
                self.aim(self.place, CARRY, LIMIT - TAIL - t)
        elif self.step == 6:                   # carry, then hold still and look at the peg
            if self.travel(t):
                if dt > self.T + .15: self.look(obs, 1)
                if len(self.held[1]) >= 25:
                    self.next(t)
                    self.aim(shifted(tgt, self.slip(), self.goal)[0], CARRY)
        elif self.step == 7:                   # shift so that the peg, not the gripper, is over the target
            if self.travel(t) and dt > self.T + .15:
                self.next(t); self.cmd["lift"] = DOWN
        elif self.step == 8:                   # lower
            if dt > .75 and self.settled(obs, "lift") or dt > 1.2:
                self.next(t); self.cmd["grip"] = OPEN
        elif self.step == 9:                   # let go
            if dt > .7:
                self.next(t); self.cmd["lift"] = UP
        return dict(self.cmd)


_p = Policy()

def reset():
    global _p
    _p = Policy()

def act(obs):
    return _p.act(obs)
