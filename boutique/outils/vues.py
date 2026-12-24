#!/usr/bin/env python3
"""Une seule photo -> plusieurs vues, uniquement avec les vrais pixels de la pièce.

  python3 outils/vues.py ADN123 [--detail Nom:x,y,l,h ...]     (après preparer.py ; x,y,l,h en fractions de la pièce détourée)

Produit : pièce nettoyée (cintre effacé, lumière égalisée), vue à plat de biais, pliée, gros plans.
Ne produit jamais : le dos, l'étiquette, l'envers. Ils ne sont pas sur la photo, il faut les photographier.
La lumière est corrigée par un simple dégradé global : une tache ou une décoloration reste visible.
Dépendances : Pillow, numpy, opencv-python-headless.
"""
import argparse, json, os
import cv2, numpy as np
from PIL import Image

ICI = os.path.dirname(os.path.abspath(__file__)); PH = os.path.join(ICI, "..", "photos")
FOND = np.array([236, 233, 227], np.float32)
W, H = 1200, 1500

def lisse(a, s): return cv2.GaussianBlur(a, (0, 0), s)

def poser(fond, rgb, m, ombre=.34, dx=10, dy=22, flou=22):
    """Pose un calque avec ombre portée et ombre de contact."""
    M = np.float32([[1, 0, dx], [0, 1, dy]]); h, w = m.shape
    o = np.maximum(lisse(cv2.warpAffine(m, M, (w, h)), flou) * ombre, lisse(cv2.warpAffine(m, np.float32([[1, 0, 2], [0, 1, 5]]), (w, h)), 5) * ombre * .8)
    f = fond * (1 - o[..., None]) + np.array([40, 34, 28]) * o[..., None]
    return f * (1 - m[..., None]) + rgb * m[..., None]

def plateau():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); d = ((x / W - .4) ** 2 + (y / H - .35) ** 2)
    n = np.random.default_rng(2).normal(0, 1.3, (H, W))
    return FOND * (1.03 - .16 * d)[..., None] + n[..., None]

def ecrire(a, nom, q=88): Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(os.path.join(PH, nom), quality=q, optimize=True); return nom

def nettoyer(rgb, m):
    hsv = cv2.cvtColor(rgb.astype(np.uint8), cv2.COLOR_RGB2HSV); h, w = m.shape; dans = m > .5
    bois = (hsv[..., 0] > 8) & (hsv[..., 0] < 26) & (hsv[..., 1] > 70) & (hsv[..., 2] > 70)
    haut = np.zeros_like(bois); haut[:int(h * .16)] = True
    if (bois & dans).sum() < .08 * dans.sum():                     # sinon la pièce elle-même est beige ou marron
        b = cv2.morphologyEx((bois & haut & (m > .05)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        nb, lab, st, _ = cv2.connectedComponentsWithStats(b); repeindre = np.zeros((h, w), np.uint8)
        vide = cv2.dilate((m < .3).astype(np.uint8), np.ones((9, 9), np.uint8))
        for i in range(1, nb):
            if st[i, 4] < h * w * 2e-5: continue
            c = (lab == i).astype(np.uint8); g = cv2.dilate(c, np.ones((9, 9), np.uint8)); tour = g - cv2.erode(c, np.ones((3, 3), np.uint8))
            if (vide & tour).sum() > .3 * tour.sum(): m = np.where(cv2.dilate(c, np.ones((7, 7), np.uint8)) > 0, 0, m)
            else: repeindre |= g
        if repeindre.any(): rgb = cv2.inpaint(rgb.astype(np.uint8), repeindre, 7, cv2.INPAINT_TELEA).astype(np.float32)
    # lumière : on retire le dégradé général (un plan), rien de local
    L = np.log(np.maximum(rgb.mean(2), 4)); y, x = np.mgrid[0:h, 0:w]; X = np.stack([x / w - .5, y / h - .5, np.ones_like(L)], -1)
    s = dans & (np.random.default_rng(1).random((h, w)) < .05); md = np.median(L[s]); s &= np.abs(L - md) < .7
    c = np.linalg.lstsq(X[s], L[s], rcond=None)[0]; rgb = rgb * np.exp(-.8 * np.clip(X[..., :2] @ c[:2], -.35, .35))[..., None]
    p = np.percentile(rgb[dans].max(1), 97); g = np.clip(225 / p, .95, 1.18); rgb = rgb * g
    rgb = np.clip(rgb + .45 * (rgb - np.dstack([lisse(rgb[..., i].copy(), 1.4) for i in range(3)])), 0, 255)
    return rgb.astype(np.float32), lisse(m.astype(np.float32), .8)

def cadrer(rgb, m, bw, bh, cy=.5):
    h, w = m.shape; k = min(bw / w, bh / h); M = np.float32([[k, 0, (W - w * k) / 2], [0, k, H * cy - h * k / 2]])
    fl = cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC
    return np.clip(cv2.warpAffine(rgb, M, (W, H), flags=fl, borderMode=cv2.BORDER_REPLICATE), 0, 255), np.clip(cv2.warpAffine(m, M, (W, H), flags=fl), 0, 1)

def biais(rgb, m):
    """Pièce posée à plat, vue de biais : une perspective exacte, la pièce étant plane."""
    h, w = m.shape; a = np.radians(-17); P = np.float32([[0, 0], [w, 0], [w, h], [0, h]]) - [w / 2, h / 2]
    R = np.float32([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]); Q = (P @ R.T) / max(w, h)
    t = np.radians(30); z = 2.6 - Q[:, 1] * np.sin(t); D = np.stack([Q[:, 0] / z, Q[:, 1] * np.cos(t) / z], 1)
    e = min(W * .9 / np.ptp(D[:, 0]), H * .8 / np.ptp(D[:, 1])); D = D * e; D += [W / 2, H / 2] - (D.max(0) + D.min(0)) / 2
    M = cv2.getPerspectiveTransform((P + [w / 2, h / 2]).astype(np.float32), D.astype(np.float32))
    r = np.clip(cv2.warpPerspective(rgb, M, (W, H), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE), 0, 255); k = np.clip(cv2.warpPerspective(m, M, (W, H)), 0, 1)
    return poser(plateau(), r, k, .4, 6, 14, 12)

def decouper_col(m, pts):
    """Arrière du col sali par un cintre : on coupe net au-dessus du bord avant (courbe donnée en fractions)."""
    h, w = m.shape; P = np.array(pts); x = np.arange(w) / w; k = np.polyfit(P[:, 0], P[:, 1], 6)
    y = np.where((x > P[0, 0]) & (x < P[-1, 0]), np.polyval(k, x), -1) * h
    return m * np.clip(np.arange(h)[:, None] - y[None] + .5, 0, 1)

def plier(rgb, m, bornes=None):
    """Haut plié : le panneau central réel, bords arrondis et épaisseurs dessous."""
    h, w = m.shape; mil = m[int(h * .5):int(h * .8)] > .5; xs = np.where(mil.mean(0) > .9)[0]
    # corps = colonnes pleines autour du centre (les manches pendantes sont séparées par des ombres, on borne à 62 % de la largeur)
    x0, x1 = xs.min(), xs.max(); cx = (x0 + x1) / 2; demi = min((x1 - x0) * .5, w * .31) * .9
    a, b = (int(w * v) for v in bornes) if bornes else (int(cx - demi), int(cx + demi)); ph = int(min((b - a) * 1.22, h * .8)); r, k = rgb[:ph, a:b].copy(), m[:ph, a:b].copy()
    y, x = np.mgrid[0:ph, 0:b - a].astype(np.float32); lw = b - a
    d = np.minimum(np.minimum(x, lw - 1 - x), ph - 1 - y) / lw
    r *= (.62 + .38 * np.clip(d / .045, 0, 1) ** .5)[..., None]    # l'étoffe tourne sur les plis
    ray = lw * .035; cx2 = np.clip(x, ray, lw - ray); cy2 = np.minimum(y, ph - ray); k *= np.clip(ray + .5 - np.hypot(x - cx2, y - cy2), 0, 1)
    f = plateau(); teinte = np.median(rgb[m > .9], axis=0); R, K = cadrer(r, k, W * .66, H * .62, .48)
    for i in (3, 2, 1):                                            # épaisseurs
        M = np.float32([[1, 0, 0], [0, 1, i * 11]]); km = cv2.warpAffine(K, M, (W, H)); km[:int(H * .5)] = 0
        n = np.random.default_rng(i).normal(0, 5, (H, W, 1)); f = poser(f, np.clip(teinte * (.78 - .1 * i) + n, 0, 255), km, .42 if i == 3 else .25, 8, 16, 18)
    return poser(f, R, K, .3, 0, 5, 5)

def gros_plan(rgb, m, box):
    h, w = m.shape; x, y, l, t = box; l *= w; t *= h; x *= w; y *= h
    if l / t > W / H: n = l * H / W; y -= (n - t) / 2; t = n
    else: n = t * W / H; x -= (n - l) / 2; l = n
    k = W / l; M = np.float32([[k, 0, -x * k], [0, k, -y * k]]); fl = cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC
    if k > 2.6: print(f"  agrandi {k:.1f} fois : mou, à remplacer par une vraie photo de près")
    return poser(plateau(), np.clip(cv2.warpAffine(rgb, M, (W, H), flags=fl, borderMode=cv2.BORDER_REPLICATE), 0, 255), np.clip(cv2.warpAffine(m, M, (W, H), flags=fl), 0, 1), .3)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ref"); ap.add_argument("--detail", action="append", default=[]); ap.add_argument("--sans-pli", action="store_true", help="pièce qui ne se plie pas : chaussures, sac, bijou")
    ap.add_argument("--pli", help="bornes gauche,droite du pli, si le motif est coupé"); ap.add_argument("--col", help="courbe du bord avant du col : x,y x,y ...")
    a = ap.parse_args(); r = a.ref; im = np.asarray(Image.open(os.path.join(PH, r + "-brut.png")).convert("RGBA"), np.float32)
    rgb, m = nettoyer(im[..., :3], im[..., 3] / 255); vues = []
    c = Image.fromarray(np.dstack([rgb, m * 255]).clip(0, 255).astype(np.uint8)); b = c.getchannel("A").point(lambda v: 255 * (v > 30)).getbbox(); c = c.crop(b); rgb, m = rgb[b[1]:b[3], b[0]:b[2]], m[b[1]:b[3], b[0]:b[2]]
    if a.col: m = decouper_col(m, [[float(q) for q in v.split(',')] for v in a.col.split()]); c = Image.fromarray(np.dstack([rgb, m * 255]).clip(0, 255).astype(np.uint8))
    p = c.copy(); p.thumbnail((1300, 1300), Image.LANCZOS); p.save(os.path.join(PH, r + ".webp"), quality=88)
    vues.append([ecrire(poser(plateau(), *cadrer(rgb, m, W * .86, H * .84)), r + "-face.jpg"), "De face"])
    vues.append([ecrire(biais(rgb, m), r + "-biais.jpg"), "À plat"])
    if not a.sans_pli: vues.append([ecrire(plier(rgb, m, [float(q) for q in a.pli.split(",")] if a.pli else None), r + "-plie.jpg"), "Pliée, montage à partir de la photo"])
    for i, d in enumerate(a.detail):
        n, v = d.split(":"); vues.append([ecrire(gros_plan(rgb, m, [float(q) for q in v.split(",")]), f"{r}-g{i + 1}.jpg"), n])
    vues.append([r + "-1.jpg", "Photo d'origine"]); print(json.dumps(vues, ensure_ascii=False))
