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
    c = lisse(m.astype(np.float32), max(h, w) / 260); c = np.clip((c - .5) * max(h, w) / 260 * 1.6 + .42, 0, 1)   # contour sans crans
    # bords : on y ramène la couleur de l'intérieur, les restes de mur disparaissent
    e = max(3, int(max(h, w) / 300)); sur = cv2.erode((m > .9).astype(np.uint8), np.ones((2 * e + 1,) * 2, np.uint8)).astype(np.float32); n = lisse(sur, e * 1.6)
    dedans = np.dstack([lisse(rgb[..., i] * sur, e * 1.6) for i in range(3)]) / np.maximum(n, 1e-3)[..., None]
    ec = np.abs(rgb - dedans).max(2); z = lisse(((sur < .5) & (n > .01) & ((ec > 55) | (m < .9))).astype(np.float32), .8)[..., None]; rgb = rgb * (1 - z) + dedans * z
    return rgb.astype(np.float32), lisse(np.minimum(c, np.maximum(m, (c > .9) * 1.)).astype(np.float32), .8)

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

def volume(m):
    """Relief gonflé (équation de Poisson sur la silhouette) : la pièce comme portée par un mannequin invisible."""
    h, w = m.shape; k = 220 / max(h, w); q = (cv2.resize(m, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA) > .5).astype(np.float32); q = np.pad(q, 2); z = q * 0
    for _ in range(3500): z = q * ((np.roll(z, 1, 0) + np.roll(z, -1, 0) + np.roll(z, 1, 1) + np.roll(z, -1, 1)) / 4 + 1)
    z = np.sqrt(z[2:-2, 2:-2]); z = z / z.max() * .23 * w
    return cv2.GaussianBlur(cv2.resize(z, (w, h), interpolation=cv2.INTER_CUBIC), (0, 0), w / 90)

def tourner(rgb, m, z, deg, W=W, H=H):
    """Rotation autour de l'axe vertical. Le dessous des bords n'étant pas connu, on reste sous 30 degrés."""
    t = np.radians(deg); c, s = np.cos(t), np.sin(t); h, w = m.shape; n = 3
    f = lambda a: cv2.resize(a, (w * n, h), interpolation=cv2.INTER_LINEAR)
    x = (np.arange(w * n) + .5) / n - w / 2; Z = f(z); X = x * c + Z * s; P = -x * s + Z * c; A, M = f(rgb), f(m)
    gx = np.gradient(Z, axis=1) * n; gy = np.gradient(Z, axis=0); N = np.sqrt(1 + gx ** 2 + gy ** 2); nx, ny, nz = (-gx * c + s) / N, -gy / N, (c + gx * s) / N
    lum = np.clip((nx * -.38 + ny * -.32 + nz * .87), 0, 1); lum = .62 + .42 * lum
    iy = np.repeat(np.arange(h), w * n).reshape(h, -1); ix = np.clip(np.round(X + w / 2).astype(int), 0, w - 1); ok = (nz > .02) & (M > .02)
    o = np.argsort(P[ok], kind="stable"); yy, xx = iy[ok][o], ix[ok][o]; R, K = np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32)
    R[yy, xx] = (A * lum[..., None])[ok][o]; K[yy, xx] = M[ok][o]
    v = K > .02; g = cv2.blur(v.astype(np.float32), (3, 1)); g3 = cv2.blur(R, (3, 1)) / np.maximum(g, .01)[..., None]
    trou = (~v) & (cv2.morphologyEx(v.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((1, 5), np.uint8)) > 0); R[trou] = g3[trou]; K[trou] = 1
    d = cv2.dilate(R, np.ones((3, 3), np.uint8)); vide = K < .02; R[vide] = d[vide]
    return R, lisse(K, .7)

def plier(rgb, m, bornes=None):
    """Haut plié posé sur une table : panneau central réel, côtés rabattus, épaisseurs prises dans le tissu de la pièce."""
    h, w = m.shape; xs = np.where((m[int(h * .5):int(h * .8)] > .5).mean(0) > .9)[0]; x0, x1 = xs.min(), xs.max(); cx = (x0 + x1) / 2; demi = min((x1 - x0) * .5, w * .31) * .92
    a, b = (int(w * v) for v in bornes) if bornes else (int(cx - demi), int(cx + demi)); lw = b - a; ph = int(min(lw * 1.2, h * .82)); mg = int(lw * .04)
    # contour souple : l'épaule arrondie du haut, les flancs légèrement bombés, le bas roulé
    y, x = np.mgrid[0:ph, 0:lw].astype(np.float32); u, v = x / lw, y / ph; rng = np.random.default_rng(4)
    onde = lisse(rng.normal(0, 1, (ph, 2)).astype(np.float32), ph / 14); onde = onde / np.abs(onde).max() * lw * .006
    serre = lw * (.022 * np.abs(2 * v - 1) ** 2.2); g = serre + onde[:, :1] + lw * .004; dr = serre + onde[:, 1:] + lw * .004
    r, k = rgb[:ph, a:b].copy(), m[:ph, a:b].copy(); bas = ph - 1 - lw * .006 * (2 * u - 1) ** 2
    ray = lw * .05; X = np.maximum(np.maximum(g + ray - x, x - (lw - 1 - dr - ray)), 0); Y = np.maximum(np.maximum(y - (bas - ray), 0), 0)
    k *= np.clip(ray + .5 - np.hypot(X, Y), 0, 1); d = np.minimum(np.minimum(x - g, lw - 1 - dr - x), bas - y) / lw
    q = np.clip(d / .05, 0, 1); r *= (.55 + .45 * np.sqrt(1 - (1 - q) ** 2) + .05 * np.exp(-((d - .06) / .025) ** 2))[..., None]
    # dessous : la même silhouette, décalée vers le bas et un peu rentrée, dans le vrai tissu, plus sombre au contact
    ep = int(lw * .021); nb = 2; hh = ph + ep * nb + 4; T = np.zeros((hh, lw, 3), np.float32); K = np.zeros((hh, lw), np.float32)
    for i in range(nb, 0, -1):
        M = np.float32([[1 - .012 * i, 0, lw * .006 * i], [0, 1, ep * i]]); ki = cv2.warpAffine(k, M, (lw, hh)); ki[:ph // 2] = 0; ti = cv2.warpAffine(rgb[int(h * .12):int(h * .12) + ph, a:b], M, (lw, hh), borderMode=cv2.BORDER_REFLECT)
        yy, xx = np.mgrid[0:hh, 0:lw].astype(np.float32); prof = np.clip((yy - (ph - 1 + ep * (i - 1))) / ep, 0, 1)          # 0 sous l'épaisseur du dessus, 1 au bord
        ti = lisse(ti, 1) * (.42 + .4 * np.sin(np.pi * np.clip(prof * .8 + .06, 0, 1)))[..., None]
        T = T * (1 - ki[..., None]) + ti * ki[..., None]; K = np.maximum(K, ki)
    T[:ph] = T[:ph] * (1 - k[..., None]) + r * k[..., None]; K[:ph] = np.maximum(K[:ph], k)
    R, K = cadrer(T, K, W * .7, H * .66, .5)
    e = .035; M = cv2.getPerspectiveTransform(np.float32([[0, 0], [W, 0], [W, H], [0, H]]), np.float32([[W * e, H * .03], [W * (1 - e), H * .03], [W, H * .985], [0, H * .985]]))
    return poser(plateau(), np.clip(cv2.warpPerspective(R, M, (W, H), borderMode=cv2.BORDER_REPLICATE), 0, 255), np.clip(cv2.warpPerspective(K, M, (W, H)), 0, 1), .42, 7, 16, 16)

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
    ap.add_argument("--sans-volume", action="store_true"); ap.add_argument("--pli", help="bornes gauche,droite du pli, si le motif est coupé")
    a = ap.parse_args(); r = a.ref; im = np.asarray(Image.open(os.path.join(PH, r + "-brut.png")).convert("RGBA"), np.float32)
    rgb, m = nettoyer(im[..., :3], im[..., 3] / 255); vues = []
    c = Image.fromarray(np.dstack([rgb, m * 255]).clip(0, 255).astype(np.uint8)); b = c.getchannel("A").point(lambda v: 255 * (v > 30)).getbbox(); c = c.crop(b); rgb, m = rgb[b[1]:b[3], b[0]:b[2]], m[b[1]:b[3], b[0]:b[2]]
    p = c.copy(); p.thumbnail((1300, 1300), Image.LANCZOS); p.save(os.path.join(PH, r + ".webp"), quality=88)
    vues.append([ecrire(poser(plateau(), *cadrer(rgb, m, W * .86, H * .84)), r + "-face.jpg"), "De face"])
    # trois quarts et rotation
    kk = 1500 / max(m.shape); taille = (int(m.shape[1] * kk), int(m.shape[0] * kk)); g = int(taille[0] * .06)
    pad = lambda x: cv2.copyMakeBorder(x, 4, 4, g, g, cv2.BORDER_REPLICATE if x.ndim == 3 else cv2.BORDER_CONSTANT)
    v3, vm = pad(cv2.resize(rgb, taille, interpolation=cv2.INTER_AREA if kk < 1 else cv2.INTER_CUBIC).clip(0, 255)), pad(cv2.resize(m, taille).clip(0, 1)); z = volume(vm)
    for n, deg in (("gauche", -26), ("droite", 26)):
        if not a.sans_volume: vues.append([ecrire(poser(plateau(), *cadrer(*tourner(v3, vm, z, deg), W * .94, H * .86), .3, 26, 26, 30), f"{r}-{n}.jpg"), f"Trois quarts {n}, volume reconstitué"])
    if not a.sans_volume:
        for i, deg in enumerate(np.linspace(-26, 26, 13)):
            ph = poser(plateau(), *cadrer(*tourner(v3, vm, z, deg), W * .94, H * .86), .3, 26, 26, 30)
            Image.fromarray(ph.clip(0, 255).astype(np.uint8)).resize((720, 900), Image.LANCZOS).save(os.path.join(PH, f"{r}-r{i:02d}.webp"), quality=74)
    vues.append([ecrire(biais(rgb, m), r + "-biais.jpg"), "À plat"])
    if not a.sans_pli: vues.append([ecrire(plier(rgb, m, [float(q) for q in a.pli.split(",")] if a.pli else None), r + "-plie.jpg"), "Pliée, montage à partir de la photo"])
    for i, d in enumerate(a.detail):
        n, v = d.split(":"); vues.append([ecrire(gros_plan(rgb, m, [float(q) for q in v.split(",")]), f"{r}-g{i + 1}.jpg"), n])
    vues.append([r + "-1.jpg", "Photo d'origine"]); print(json.dumps(vues, ensure_ascii=False))
