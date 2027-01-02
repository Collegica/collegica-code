"""CPU paper illustration. Use Pillow and NumPy on macOS, from the repo root."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

site = Path(__file__).resolve().parents[3] / "website"
out = site / "ai/ifcopenshell-ifc-check"
canvas = Image.new("RGB", (3548, 1774), "#faf6ec")
draw = ImageDraw.Draw(canvas)
navy, copper = "#202b49", "#ae560c"
rng = np.random.default_rng(102)


def outline(points):
    return [(round(2*x), round(2*y)) for x, y in points]


def poly(points, fill):
    draw.polygon(outline(points), fill)


def line(points, color, width=1):
    draw.line(outline(points), fill=color, width=round(2*width))


def shadow(points, radius=8, alpha=90, offset=(4, 8)):
    dx, dy = offset
    mask = Image.new("L", canvas.size)
    ImageDraw.Draw(mask).polygon(outline([(x+dx, y+dy) for x, y in points]), alpha)
    canvas.paste("#251506", (0, 0, *canvas.size), mask.filter(ImageFilter.GaussianBlur(radius*2)))


def text(x, y, s, size, font, color=navy):
    face = ImageFont.truetype("/System/Library/Fonts/Supplemental/"+font+".ttf", size*2)
    draw.text((2*x, 2*y), s, font=face, fill=color, anchor="lt")


# A skewed blueprint with drafting lines beneath a layered card model.
def plan(x, y):
    return 902 + 746*x + 139*y, 307 - 130*x + 643*y


sheet = [plan(0,0), plan(1,0), plan(1,1), plan(0,1)]
shadow(sheet, 12, 105)
poly(sheet, "#27455d")
for t in np.arange(.02, .99, .032):
    line([plan(t, .01), plan(t, .99)], "#405c6e", .6)
    line([plan(.01, t), plan(.99, t)], "#405c6e", .6)
for t in [.026, .035, .11, .124]:
    line([plan(t,t), plan(1-t,t), plan(1-t,1-t), plan(t,1-t), plan(t,t)], "#cfdbdc", 1.7)
for x in [.27, .52, .77]:
    line([plan(x,.43), plan(x,.89)], "#c2d0cd", 3)
    line([plan(x+.012,.43), plan(x+.012,.89)], "#c2d0cd", 1)
    line([plan(x,.89),plan(x,.802)], "#eff0e7", 2)
    line([plan(x+.08*np.sin(a),.89-.088*np.cos(a)) for a in np.linspace(0,np.pi/2,22)], "#d7dfd8")
for x in np.arange(.10,.92,.05):
    line([plan(x-.005,.95),plan(x+.005,.924)], "#d5dbd2", 1.8)
line([plan(.07,.937),plan(.92,.937)], "#d5dbd2")


def p(x, y, z):
    return 1216+51*x-43*y, 286+21*x+29*y-48*z


def rect(x, y, z, w, h):
    return [p(x+i,y+j,z) for i,j in [(0,0),(w,0),(w,h),(0,h)]]


def block(x, y, z, w, h, t, colors):
    a,b,c,e = rect(x,y,z+t,w,h)
    poly([e,c,p(x+w,y+h,z),p(x,y+h,z)], colors[1])
    poly([b,c,p(x+w,y+h,z),p(x+w,y,z)], colors[2])
    poly([a,b,c,e], colors[0])
    line([e,c,b], "#fffae8", .6)


paper = ("#fff7dc","#e5d5b9","#bfa888")
wall = ("#fffae8","#f0e5d1","#d6c5aa")
wood = ("#d49b57","#a56c38","#735436")
teal = ("#538684","#336364","#21474b")
ochre = ("#f0b25b","#cf7a29","#8d481e")
base = rect(-.23,-.23,-.5,10.46,8.76)
shadow(base, 30, 145, (13,31))
shadow(base, 9, 128, (7,14))
for z in [-.55,-.38,-.21]:
    block(-.23,-.23,z,10.46,8.76,.17,paper)
for i in range(16):
    block(i*.625,0,0,.61,8.3,.035,("#f2ddba","#c79c65","#aa875c"))
    y = 1.6 + i%3*1.85
    line([p(i*.625,y,.04),p(i*.625+.61,y,.04)], "#cdb48e")
# Folded walls, window reveal and muntins.
block(0,0,0,10,.26,4.84,wall)
block(0,.26,0,.32,8.04,4.84,wall)
block(.32,1.34,1.2,.09,5.38,3.13,paper)
block(.42,1.52,1.37,.05,5,2.76,("#81888a","#757b80","#687f87"))
for j in range(3):
    for k in range(2):
        block(.49,1.65+j*1.62,1.49+k*1.31,.04,1.48,1.19,("#e8e5ce","#ebeadb","#f9f1ce"))
for j in range(4):
    block(.54,1.53+j*1.62,1.41,.09,.12,2.72,wood)
block(.45,1.16,1.15,.59,5.68,.16,paper)
# Recessed paper print on the rear wall.
for x,z,w,h,y,c in [(3.45,2.35,2.98,1.97,.28,wood),(3.59,2.49,2.7,1.7,.44,paper)]:
    block(x,y,z,w,.14,h,c)
poly([p(3.78,.6,2.7),p(4.66,.6,3.75),p(5.56,.6,2.7)], "#729292")
poly([p(4.35,.6,2.7),p(5.33,.6,3.5),p(6.09,.6,2.7)], "#365766")
# Rug, sofa cushions, folded pillows, table and book.
shadow(rect(2.1,2.2,.05,6.45,4.81),5,88)
block(2.1,2.2,.05,6.45,4.81,.07,("#c47530","#a25c24","#9c531c"))
for inset in [.15,.24]:
    ring=rect(2.1+inset,2.2+inset,.13,6.45-2*inset,4.81-2*inset)
    line(ring+[ring[0]], "#edbe7d", 2)
for i in range(35):
    line([p(2.14+i*.186,7.01,.08),p(2.14+i*.186,7.19,.08)], "#e3b579", 2.6)
shadow(rect(1.96,.84,0,6.25,2.14),12,145,(11,17))
block(2,.7,.12,6.1,2.16,.58,teal)
for i in range(3):
    x=2.41+i*1.78
    block(x,.73,.72,1.74,.57,1.36,teal)
    block(x,1.3,.7,1.74,1.58,.38,("#78a09a","#497a78","#325c61"))
for x in [1.98,7.73]:
    block(x,.79,.69,.44,2.15,.78,teal)
for x,c in [(2.74,paper),(6.53,ochre)]:
    a,b,e,f=[p(x+i,1.66,1.55+j) for i,j in [(0,.67),(.76,0),(0,-.54),(-.5,.11)]]
    poly([a,b,e,f],c[0])
    poly([a,b,e],c[1])
shadow(rect(4.02,4,.15,2.94,1.53),6,127,(6,10))
for x in [4.22,6.5]:
    block(x,4.26,.17,.2,1.03,.62,wood)
block(4,4,.79,2.98,1.51,.17,paper)
block(4.57,4.27,.97,1.1,.78,.09,teal)
block(4.65,4.31,1.06,.96,.67,.08,paper)
# Folded leaves in a paper planter.
shadow(rect(8.4,1.4,.1,1,1),7)
block(8.36,1.38,.1,1.08,1.04,.94,ochre)
for dx,dy in [(-73,-67),(48,-96),(-27,-127),(30,-56),(-46,-43)]:
    x,y=p(8.91,1.95,1.03)
    a,b=(x,y),(x+dx,y+dy)
    poly([a,(x+dx*.6-16,y+dy*.46),b], "#35605d")
    poly([a,(x+dx*.6+14,y+dy*.46),b], "#779284")

# Fine paper grain, with a larger mottled layer.
grain = np.zeros((canvas.height,canvas.width),dtype=np.float32)
for size,weight in [(1,4.8),(4,3.6),(12,1.6),(70,1.4)]:
    noise = rng.normal(0,weight,(canvas.height//size,canvas.width//size)).astype('float32')
    grain += np.asarray(Image.fromarray(noise).resize(canvas.size, Image.Resampling.BICUBIC))
canvas=Image.fromarray(np.clip(np.asarray(canvas)+grain[:,:,None],0,255).astype('uint8'))
draw=ImageDraw.Draw(canvas)
text(89,286,"A I    /    B U I L D I N G   D E S I G N",26,"Arial Bold",copper)
text(83,366,"How big is the",112,"Georgia")
text(81,510,"living room?",121,"Georgia Italic",copper)
text(90,727,"27.66 m² or 30.14 m²?",45,"Arial")
# Reuse only the existing Collegica mark and wordmark at their native size.
art=canvas.resize((1774,887),Image.Resampling.LANCZOS)
brand=Image.open(site/"static/img/ai/codebase-map-tools-bake-off-hero.jpg").convert("RGB")
region=(65,57,562,199)
mask=brand.crop(region).convert("L").point(lambda v:255 if v<192 else 0)
art.paste(brand.crop(region),region,mask.filter(ImageFilter.MaxFilter(7)))
for w in (1774,900):
    art.resize((w,w//2),Image.Resampling.LANCZOS).save(
        out/("hero.jpg" if w==1774 else "hero-900.jpg"),quality=92,optimize=True)
