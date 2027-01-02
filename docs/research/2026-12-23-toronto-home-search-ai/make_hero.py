#!/usr/bin/env python3
"""Draw the article hero locally: SVG to PNG with headless Chrome, then JPEG with sips.

No image service is used. Usage: python3 make_hero.py  (macOS with Google Chrome).
"""
import pathlib
import subprocess
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "website/ai/toronto-home-search-ai"
FONTS = ROOT / "website/static/fonts"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
NAVY, AMBER, TEAL, CORAL, CREAM, GREY = "#2F3A63", "#C07016", "#35777A", "#E2735A", "#EFE6D2", "#D8D0C0"

dots = "".join(f'<circle cx="{x}" cy="{y}" r="273"/>' for x, y in
               [(285, 285), (921, 285), (1557, 285), (285, 921), (285, 1557), (921, 1557), (1557, 1557)])


def windows(x, y, cols, rows, dx=52, dy=62, fill=CREAM):
    return "".join(f'<rect x="{x + c * dx}" y="{y + r * dy}" width="30" height="38" rx="3" fill="{fill}"/>'
                   for c in range(cols) for r in range(rows))


svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1774" height="887" viewBox="0 0 1774 887">
<defs><filter id="s" x="-30%" y="-30%" width="160%" height="170%">
<feDropShadow dx="6" dy="12" stdDeviation="10" flood-color="#3b2f1c" flood-opacity=".25"/></filter></defs>
<rect width="1774" height="887" fill="#F7F3E8"/>
<g transform="translate(90 80) scale(.0412)" fill="{NAVY}">{dots}</g>
<g font-family="Instrument" fill="{NAVY}">
<text x="200" y="145" font-size="88">Collegica</text>
<text x="86" y="378" font-size="105">Toronto home</text>
<text x="86" y="482" font-size="105">search with AI:</text>
<text x="86" y="586" font-size="105" font-style="italic" fill="{AMBER}">a platform comparison</text></g>
<g font-family="Plex">
<text x="90" y="268" font-size="27" font-weight="600" letter-spacing="8" fill="{AMBER}">AI  /  TORONTO HOMES</text>
<text x="90" y="660" font-size="36" fill="#3d382f">Buying, renting, and which services</text>
<text x="90" y="710" font-size="36" fill="#3d382f">your own assistant can use</text></g>
<g filter="url(#s)">
<path d="M930 735 L1700 700 L1720 790 L950 820 Z" fill="{GREY}"/>
<rect x="1000" y="250" width="190" height="500" fill="{TEAL}"/>{windows(1025, 285, 3, 6)}
<rect x="1500" y="190" width="170" height="545" fill="{NAVY}"/>{windows(1522, 225, 3, 7)}
<path d="M1150 455 L1345 300 L1540 455 Z" fill="{CORAL}"/>
<rect x="1180" y="450" width="330" height="300" fill="{CREAM}"/>
<rect x="1215" y="495" width="80" height="80" fill="{TEAL}"/><rect x="1395" y="495" width="80" height="80" fill="{TEAL}"/>
<rect x="1290" y="580" width="110" height="170" fill="#4a3b2a"/>
<path d="M1290 580 L1235 610 L1235 775 L1290 750 Z" fill="{AMBER}"/>
<circle cx="1248" cy="690" r="8" fill="{CREAM}"/>
</g>
<path d="M975 822 C1060 755 1180 830 1345 735" fill="none" stroke="{NAVY}" stroke-width="12" stroke-linecap="round"/>
<g filter="url(#s)"><rect x="920" y="797" width="70" height="46" rx="10" fill="{AMBER}" transform="rotate(-28 955 820)"/></g>
<g filter="url(#s)"><path d="M1270 105 h250 a26 26 0 0 1 26 26 v70 a26 26 0 0 1 -26 26 h-150 l-45 40 v-40 h-55 a26 26 0 0 1 -26 -26 v-70 a26 26 0 0 1 26 -26 z" fill="#FFFDF7"/></g>
<g fill="{NAVY}"><circle cx="1330" cy="166" r="13"/><circle cx="1395" cy="166" r="13"/><circle cx="1460" cy="166" r="13"/></g>
</svg>"""

font = lambda family, file, style="normal", weight="400": (
    f"@font-face{{font-family:{family};src:url('{(FONTS / file).as_uri()}');font-style:{style};font-weight:{weight}}}")
html = ("<!doctype html><meta charset=utf-8><style>html,body{margin:0}svg{display:block}"
        + font("Instrument", "InstrumentSerif-Regular.woff2")
        + font("Instrument", "InstrumentSerif-Italic.woff2", "italic")
        + font("Plex", "IBMPlexSans-Regular.woff2")
        + font("Plex", "IBMPlexSans-SemiBold.woff2", weight="600")
        + "</style>" + svg)

with tempfile.TemporaryDirectory() as tmp:
    page, png = pathlib.Path(tmp, "hero.html"), pathlib.Path(tmp, "hero.png")
    page.write_text(html)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--disable-background-networking", "--hide-scrollbars", "--force-device-scale-factor=1",
                    "--allow-file-access-from-files", f"--user-data-dir={tmp}/profile",
                    "--virtual-time-budget=3000", "--window-size=1774,887",
                    f"--screenshot={png}", page.as_uri()], check=True, capture_output=True, timeout=120)
    for name, width in (("hero.jpg", 1774), ("hero-900.jpg", 900)):
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "85", "--resampleWidth",
                        str(width), str(png), "--out", str(OUT / name)], check=True, capture_output=True)
print("wrote", OUT)
