"""Run with Pillow from repo root. Draw the CSV export exercise at 2x."""
from pathlib import Path
from xml.etree import ElementTree
from PIL import Image, ImageDraw, ImageFont

out = Path("website/ai/ai-coding-assistants")
ink, paper, teal, gold = "#212f50", "#fff6e3", "#18796f", "#ffb853"
canvas = Image.new("RGB", (3548, 1774), paper)
draw = ImageDraw.Draw(canvas)


def scaled(coords):
    return tuple(round(2 * x) for x in coords)


def box(rect, color, radius=20):
    draw.rounded_rectangle(scaled(rect), radius * 2, fill=color)


def line(points, color, width=12):
    draw.line(scaled(points), fill=color, width=2 * width, joint="curve")


def label(x, y, text, size, color=ink):
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", size * 2)
    draw.text(scaled((x, y)), text, font=font, fill=color, anchor="lt")


mark = ElementTree.parse("website/static/img/collegica-mark.svg")
for dot in mark.iterfind(".//{*}circle"):
    x, y, r = (float(dot.get(k)) / 20 for k in ("cx", "cy", "r"))
    draw.ellipse(scaled((75+x-r, 62+y-r, 75+x+r, 62+y+r)), fill="#3A4366")
label(192, 79, "Collegica", 58, "#3A4366")
label(74, 252, "A Practical Guide to", 78)
label(68, 372, "AI Coding", 148)
label(68, 542, "Assistants", 145)
box((78, 739, 359, 755), teal)
box((378, 739, 454, 755), gold)

# Three terminal windows feed a single checked export.
for i, y in enumerate((124, 364, 604)):
    x = 940 if i != 1 else 897
    line((x+200,y+74,1290,y+74,1290,438,1410,438), teal, 16)
    box((x+9,y+12,x+267,y+165), "#ddceb4")
    box((x,y,x+258,y+153), ink)
    line((x+32,y+52,x+63,y+78,x+32,y+104), gold, 13)
    for j, length in enumerate((92, 130, 66)):
        box((x+95,y+45+28*j,x+95+length,y+56+28*j), (paper,"#86dfc3",paper)[j], 5)
draw.polygon(scaled((1323,398,1373,438,1323,478)), fill=teal)
box((1385,244,1701,668), "#ddceb4")
box((1371,230,1687,654), teal)
label(1445, 271, "CSV", 76, paper)
for row in range(4):
    for col in range(3):
        x, y = 1406+84*col, 376+57*row
        box((x,y,x+74,y+46), paper if row else "#86dfc3", 5)
draw.ellipse(scaled((1537,528,1731,722)), fill=gold)
line((1585,626,1621,662,1684,589), ink, 19)
for width, name in [(1774, "hero.jpg"), (900, "hero-900.jpg")]:
    canvas.resize((width, width//2), Image.Resampling.LANCZOS).save(
        out/name, quality=91, optimize=True, subsampling=0)
