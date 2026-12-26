"""Forearm bar for a small robot arm: elbow hub, square guide, and a closed hollow box beam between them.

Run:  /home/you/tools/plain/bin/python bar.py      -> bar.step (one solid, mm)

The bar is a box beam: a top and a bottom skin at full height (thick near the elbow, thinner towards
the guide), joined by two side walls that leave the hub close together, spread, and run to the guide.
"""
import os
import numpy as np
import build123d as bd

H = 12.0                                   # full height
WALL = 1.21                                # side wall thickness, measured square to the wall (limit 1.2)
SKIN = [(8, 2.65), (20, 2.36), (34, 1.93), (50, 1.48), (70, 1.21), (95, 1.21)]   # x, skin thickness
PLAN = [(0, 10.0), (15, 12.995), (50, 12.995), (94, 5.9)]                            # x, half width of the skins
WEB = [(0, 3.0), (62, 10.4), (94, 5.6)]                                          # x, y of the side walls' outer faces
HUB_R, BORE_R = 10.0, 4.0
GUIDE_X, GUIDE_OUT, GUIDE_IN = 100.0, 12.6, 6.6


def prism(points, z0, z1):
    return bd.extrude(bd.make_face(bd.Polyline(*[(float(x), float(y), z0) for x, y in points], close=True)),
                      z1 - z0, dir=(0, 0, 1))


def mirrored(points):
    return points + [(x, -y) for x, y in points[::-1]]


def inner_line(line, w):
    """The line moved w towards the middle, square to each stretch."""
    parts = []
    for (x1, y1), (x2, y2) in zip(line[:-1], line[1:]):
        d = np.array([x2 - x1, y2 - y1], float)
        d /= np.hypot(*d)
        parts.append((np.array([x1, y1]) + w * np.array([d[1], -d[0]]), d))
    pts = [parts[0][0]]
    for (p, d), (q, e) in zip(parts[:-1], parts[1:]):
        s = np.linalg.solve(np.array([[d[0], -e[0]], [d[1], -e[1]]]), q - p)
        pts.append(p + s[0] * d)
    p, d = parts[-1]
    pts.append(p + d * (line[-1][0] + 1 - p[0]) / d[0])          # run on into the guide block
    return [tuple(q) for q in pts]


def make_bar():
    xs = np.linspace(9, 93.7, 400)
    assert (np.interp(xs, *zip(*PLAN)) >= np.interp(xs, *zip(*WEB))).all(), "skins must cover the side walls"
    hub = bd.Pos(0, 0, H / 2) * bd.Cylinder(HUB_R, H)
    guide = bd.Pos(GUIDE_X, 0, H / 2) * bd.Box(GUIDE_OUT, GUIDE_OUT, H)
    # the space between the two skins
    t = [(-2, SKIN[0][1])] + SKIN + [(96, SKIN[-1][1])]
    side = [(x, 0, H - s) for x, s in t] + [(x, 0, s) for x, s in t[::-1]]
    gap = bd.extrude(bd.make_face(bd.Polyline(*side, close=True)), 20, both=True, dir=(0, 1, 0))
    # of that space, what the side walls leave open: the closed hollow, and the recess outside each wall
    hollow = prism(mirrored(inner_line(WEB, WALL)), -1, H + 1)
    outside = prism([(-2, -14), (96, -14), (96, 14), (-2, 14)], -1, H + 1) - prism(mirrored(WEB), -1, H + 1)
    body = (prism(mirrored(PLAN), 0, H) + hub + guide) - (((hollow + outside) & gap) - hub - guide)
    body -= bd.Pos(0, 0, H / 2) * bd.Cylinder(BORE_R, 2 * H)
    body -= bd.Pos(GUIDE_X, 0, H / 2) * bd.Box(GUIDE_IN, GUIDE_IN, 2 * H)
    solids = body.clean().solids()
    assert len(solids) == 1, len(solids)
    part = bd.Solid(solids[0].wrapped)
    part.label = "bar"
    assert part.is_valid
    return part


if __name__ == "__main__":
    bar = make_bar()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bar.step")
    bd.export_step(bar, out)
    b = bar.bounding_box()
    print("mass g", round(bar.volume * 1.24e-3, 3), "box", b.min, b.max)
