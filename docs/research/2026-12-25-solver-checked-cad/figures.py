"""Draw the article's two figures from the solver fields and the STEP files.

    python figures.py SHORT_DIR LONG_DIR OUT_DIR

SHORT_DIR and LONG_DIR hold fields.npz from `wingcheck.py --keep`.
"""
import sys
from pathlib import Path

import numpy as np
from build123d import Face, Plane, import_step
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
INK, MUTED, PAPER, LINE = "#1B2340", "#5A6178", "#FBFAF7", "#C9CCD6"
RAMP = np.array([[0xE4, 0xEC, 0xF7], [0x9F, 0xBF, 0xE6], [0x4F, 0x86, 0xC6], [0x1F, 0x4E, 0x8C], [0x10, 0x25, 0x4A]], float)
S = 2                                              # supersampling


def font(size, bold=False):
    name = "Inter-SemiBold" if bold else "Inter-Regular"
    return ImageFont.truetype(f"/usr/share/fonts/opentype/inter/{name}.otf", size * S)


def shade(v):
    t = np.clip(v, 0, 1) * (len(RAMP) - 1); i = np.minimum(t.astype(int), len(RAMP) - 2)
    return RAMP[i] + (RAMP[i + 1] - RAMP[i]) * (t - i)[:, None]


def project(p, az=24, el=20):
    a, e = np.radians(az), np.radians(el)
    right = np.array([np.sin(a), np.cos(a), 0])
    view = np.array([np.cos(a) * np.cos(e), -np.sin(a) * np.cos(e), -np.sin(e)])
    up = np.cross(right, view); up *= np.sign(up[2])
    return p @ right, p @ up, p @ view, view


def draw_wing(d, folder, at, scale, top):
    f = np.load(Path(folder) / "fields.npz")
    xyz, u, vm, t = f["xyz"], f["u"], f["vm"], f["tris"][:, :3]
    x0 = xyz[:, 0].mean()
    halves = []
    for sign in (1, -1):
        q = xyz * [1, sign, 1] - [x0, 0, 0]
        halves.append((q, q + u * [1, sign, 1]))
    ghost = np.concatenate([h[0] for h in halves]); p = np.concatenate([h[1] for h in halves])
    tri = np.concatenate([t, t + len(xyz)]); value = np.concatenate([vm, vm])[tri].mean(1)
    X, Y, D, view = project(p)
    n = np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]])
    n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
    n[(n @ view) > 0] *= -1
    light = np.array([-0.45, -0.25, 0.86])
    c = shade(value / top) * (0.80 + 0.22 * np.clip(n @ light, 0, 1))[:, None]
    sx, sy = at[0] + X * scale, at[1] - Y * scale
    gx, gy, *_ = project(ghost)
    for k in np.argsort(-D[tri].mean(1)):
        col = tuple(int(min(255, v)) for v in c[k])
        d.polygon([(sx[i], sy[i]) for i in tri[k]], fill=col, outline=col)
    # Where the front edge was before loading.
    tips = [ghost[np.abs(ghost[:, 1] - y) < 1e-3] for y in (ghost[:, 1].min(), ghost[:, 1].max())]
    ends = np.array([q[q[:, 0].argmin()] for q in tips])
    ex, ey, *_ = project(ends)
    a, b = [np.array([at[0] + ex[i] * scale, at[1] - ey[i] * scale]) for i in (0, 1)]
    m = int(np.hypot(*(b - a)) / (14 * S))
    for i in range(m):
        d.line([tuple(a + (b - a) * i / m), tuple(a + (b - a) * (i + 0.5) / m)], fill="#B4560F", width=3 * S)


def stress(short, long, out):
    W, H = 1000, 1060                              # tall, so labels stay readable on a phone
    im = Image.new("RGB", (W * S, H * S), PAPER); d = ImageDraw.Draw(im)
    scale, top = 0.64 * S, 27.0
    for y, head, lines, folder, at in (
            (36, "Short wing: FAIL", ["620 mm span", "Stress 26.2 MPa (limit 24.75)", "Tip up 52.0 mm (limit 31)"], short, (690, 208)),
            (420, "Run C’s redesign: PASS", ["1,420 mm span, hollow", "Stress 10.3 MPa (limit 24.75)", "Tip up 47.3 mm (limit 71)"], long, (505, 742))):
        d.text((44 * S, y * S), head, font=font(44, True), fill=INK)
        for i, line in enumerate(lines):
            d.text((44 * S, (y + 62 + 42 * i) * S), line, font=font(31), fill=MUTED)
        draw_wing(d, folder, (at[0] * S, at[1] * S), scale, top)
    x, y, w = 44 * S, 968 * S, 380 * S
    for i in range(w):
        d.line([(x + i, y), (x + i, y + 22 * S)], fill=tuple(int(v) for v in shade(np.array([i / w]))[0]))
    d.text((x, y - 46 * S), "Stress, MPa", font=font(30), fill=INK)
    for v, anchor in ((0, "la"), (9, "ma"), (18, "ma"), (27, "ra")):
        d.text((x + w * v / top, y + 30 * S), str(v), font=font(28), fill=MUTED, anchor=anchor)
    for i in range(5):
        d.line([((500 + 14 * i) * S, 979 * S), ((507 + 14 * i) * S, 979 * S)], fill="#B4560F", width=3 * S)
    d.text((580 * S, 942 * S), "Front edge before loading.", font=font(29), fill=INK)
    d.text((580 * S, 982 * S), "Bending at true scale.", font=font(29), fill=INK)
    im.resize((W, H), Image.Resampling.LANCZOS).save(Path(out) / "stress.png", optimize=True)


def loops(step, y=1.0, n=260):
    w = import_step(step)
    b = w.bounding_box()
    plane = Plane(origin=(0, y, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    cut = w & Face.make_rect(600, 200, plane)
    faces = cut.faces() if hasattr(cut, "faces") else [f for c in cut for f in c.faces()]
    rings = []
    for f in faces:
        for ring in [f.outer_wire(), *f.inner_wires()]:
            pts = [ring.position_at(t) for t in np.linspace(0, 1, n)]
            rings.append([(p.X - b.min.X, p.Z) for p in pts])
    return rings


def sections(out):
    rows = [("Run A, turn 1", "A/turn1.step", "solid, 10.0 mm deep"),
            ("Run A, turn 2", "A/turn2.step", "two webs, 26.6 mm deep"),
            ("Run B, turn 2", "B/turn2.step", "three webs, 26.7 mm deep"),
            ("Run C, turn 2", "C/turn2.step", "three webs, 26.8 mm deep")]
    k, left, step = 3.25, 24, 176
    H = step * len(rows) + 66
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {H}" role="img" aria-labelledby="t">'
         '<title id="t">Wing cross-sections at the centreline, drawn to one scale</title>'
         f'<rect width="640" height="{H}" fill="{PAPER}"/>'
         f'<g font-family="Inter, Arial, sans-serif" fill="{INK}">']
    for i, (name, step_file, what) in enumerate(rows):
        base = 34 + i * step; cy = base + 74
        path = "".join("M" + "L".join(f"{left + x * k:.1f},{cy - z * k:.1f}" for x, z in r) + "Z"
                       for r in loops(str(HERE / "results/runs" / step_file)))
        s.append(f'<path d="{path}" fill="#1F4E8C" fill-rule="evenodd"/>'
                 f'<text x="{left}" y="{base}" font-size="24"><tspan font-weight="600">{name}:</tspan>'
                 f'<tspan dx="7" fill="{MUTED}">{what}</tspan></text>')
    y = H - 34
    s.append(f'<path d="M{left},{y}h{100 * k}m0,-7v14m-{100 * k},0v-14" stroke="{INK}" stroke-width="2" fill="none"/>'
             f'<text x="{left + 100 * k + 14}" y="{y + 8}" font-size="24">100 mm</text></g></svg>')
    (Path(out) / "sections.svg").write_text("\n".join(s) + "\n")


if __name__ == "__main__":
    sys.argv[3:] or sys.exit(__doc__)
    Path(sys.argv[3]).mkdir(parents=True, exist_ok=True)
    stress(sys.argv[1], sys.argv[2], sys.argv[3]); sections(sys.argv[3])
