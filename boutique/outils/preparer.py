#!/usr/bin/env python3
"""Photo à l'arrache -> images de fiche produit.

  python3 outils/preparer.py ADN123 face.jpg [dos.jpg etiquette.jpg ...] [--detail x,y,l,h ...]

La première photo est détourée (outils/detourer.sh) : photos/ADN123.webp
Toutes les photos sont gardées telles quelles, allégées, sans données GPS : photos/ADN123-1.jpg, -2.jpg...
--detail : recadrages de la première photo, en fractions de 0 à 1.
Aucune retouche de couleur ici ; vues.py corrige seulement la lumière.
"""
import argparse, json, os, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ICI = os.path.dirname(os.path.abspath(__file__)); PHOTOS = os.path.join(ICI, "..", "photos")
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("ref"); ap.add_argument("photos", nargs="+"); ap.add_argument("--detail", action="append", default=[])
a = ap.parse_args()

def ouvrir(p):
    im = ImageOps.exif_transpose(Image.open(p))
    if im.mode in ("RGBA", "P", "LA"):
        im = im.convert("RGBA"); f = Image.new("RGB", im.size, "white"); f.paste(im, (0, 0), im); return f
    return im.convert("RGB")

def leger(im, nom, cote=1400):
    im = im.copy(); im.thumbnail((cote, cote), Image.LANCZOS); im.save(os.path.join(PHOTOS, nom), quality=82, optimize=True); return nom

src = ouvrir(a.photos[0])
with tempfile.TemporaryDirectory() as t:
    e, s = os.path.join(t, "e.png"), os.path.join(t, "s.png"); src.save(e)
    subprocess.run(["bash", os.path.join(ICI, "detourer.sh"), e, s], check=True, stdout=subprocess.DEVNULL)
    m = Image.open(s).convert("RGBA").getchannel("A").resize(src.size)
# creux à moitié transparents dans la pièce (ombres, doublure) : on rebouche
w = m.resize((m.width // 4, m.height // 4)).point(lambda v: 255 * (v > 110)).filter(ImageFilter.MaxFilter(25)).filter(ImageFilter.MinFilter(29)).resize(m.size)
m = Image.fromarray(np.where((np.asarray(w) > 128) & (np.asarray(m) > 10), 255, np.asarray(m)).astype(np.uint8))
# masque franc, puis on ne garde que la pièce : cintre, crochet et fils disparaissent
m = m.point(lambda v: max(0, min(255, int((v - 60) * 1.9))))
k = 400 / max(src.size); p = m.resize((int(m.width * k), int(m.height * k)), Image.BILINEAR).point(lambda v: 255 * (v > 90))
bord = ImageOps.expand(p, 20, 0)
o = bord.filter(ImageFilter.MinFilter(15)).filter(ImageFilter.MaxFilter(15))
n = np.asarray(o) > 0; reste, lot = n.copy(), None
while reste.any():                                                 # plus gros morceau d'un seul tenant
    y, x = np.argwhere(reste)[0]; f = Image.fromarray((reste * 255).astype(np.uint8)).copy(); ImageDraw.floodfill(f, (int(x), int(y)), 128)
    c = np.asarray(f) == 128
    if not c.any(): break
    reste &= ~c
    if lot is None or c.sum() > lot.sum(): lot = c
if lot is not None and lot.sum() > .7 * (np.asarray(bord) > 0).sum():   # sinon objet fin (lunettes, bijou) : on ne touche à rien
    o = Image.fromarray((lot * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).crop((20, 20, 20 + p.width, 20 + p.height))
    o = o.resize(src.size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(max(src.size) / 500)).point(lambda v: max(0, min(255, (v - 110) * 8)))
    m = Image.fromarray(np.minimum(np.asarray(m), np.asarray(o)))
m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(.7))
b = m.point(lambda v: 255 * (v > 40)).getbbox(); r = src.crop(b); r.putalpha(m.crop(b)); r.save(os.path.join(PHOTOS, f"{a.ref}-brut.png")); r.thumbnail((1300, 1300), Image.LANCZOS)
r.save(os.path.join(PHOTOS, f"{a.ref}.webp"), quality=86)
x = np.asarray(r.convert("RGBA"), np.float32); vis = x[x[..., 3] > 200][:, :3]
sat = ((vis.max(1) - vis.min(1)) / np.maximum(vis.max(1), 1)).mean()
vues = [leger(ouvrir(f), f"{a.ref}-{i + 1}.jpg") for i, f in enumerate(a.photos)]
details = []
for i, d in enumerate(a.detail):
    X, Y, L, H = (float(v) for v in d.split(",")); c = src.crop((int(X * src.width), int(Y * src.height), int((X + L) * src.width), int((Y + H) * src.height)))
    if c.width < 300: print(f"Détail {i + 1} : {c.width} px seulement, trop flou. Faire une vraie photo de près.")
    details.append(leger(c, f"{a.ref}-d{i + 1}.jpg", 1000))
print(json.dumps({"image": f"{a.ref}.webp", "ratio": round(r.width / r.height, 3), "titre_couleur": "noir" if sat > .45 else "rouge", "details": details, "vues": vues}, ensure_ascii=False))
