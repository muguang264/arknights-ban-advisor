"""Pure-Python ban-screen detector (mirrors validated algorithm)."""
import numpy as np
from PIL import Image, ImageFilter

SZ = 128

def gmask(a):
    r, g, b = a[:, :, 0].astype(int), a[:, :, 1].astype(int), a[:, :, 2].astype(int)
    return (g > 150) & (r < 120) & (g > b + 30)

def seg1d(vals, gap):
    vals = sorted(vals)
    groups, cur = [], [vals[0]]
    for v in vals[1:]:
        if v - cur[-1] <= gap:
            cur.append(v)
        else:
            groups.append(cur); cur = [v]
    groups.append(cur)
    return groups

def layout(a):
    H, W = a.shape[:2]
    gm = gmask(a); gm[:, int(W * 0.70):] = False
    ys, xs = np.where(gm)
    if len(ys) == 0:
        raise ValueError("未检测到盟约图标")
    scale = W / 2780.0
    ygap = 25 * scale; minY = 300 * scale * scale
    xgap = 40 * scale; minX = 200 * scale * scale; band = 60 * scale
    rows = []
    for g in seg1d(list(ys), ygap):
        if len(g) < minY: continue
        yc = (min(g) + max(g)) / 2
        y0 = max(0, int(yc - band)); y1 = int(yc + band)
        xg = np.where(gm[y0:y1, :])[1]
        if len(xg) == 0: continue
        xc = [(min(s) + max(s)) / 2 for s in seg1d(list(xg), xgap) if len(s) > minX]
        rows.append((yc, xc))
    if not rows:
        raise ValueError("未能定位盟约行")
    rows.sort(key=lambda t: t[0])
    cand = [r for r in rows if len(r[1]) >= 8]
    add1 = min(cand, key=lambda r: abs(len(r[1]) - 10)) if cand else max(rows, key=lambda r: len(r[1]))
    above = [r for r in rows if r[0] < add1[0]]
    core = max(above, key=lambda r: r[0]) if above else add1
    cols = sorted(add1[1]); d = float(np.median(np.diff(cols)))
    x0 = int(cols[0] - 0.55 * d); x1 = int(cols[0] + 0.55 * d); y0 = int(add1[0] + 0.6 * d)
    sub = gm[y0:, x0:x1]; ys2 = np.where(sub)[0]
    if len(ys2) > 100:
        g = seg1d(list(ys2), ygap)[0]
        add2y = (min(g) + max(g)) / 2 + y0
    else:
        add2y = add1[0] + (add1[0] - core[0])
    return {"coreY": core[0], "add1Y": add1[0], "add2Y": add2y, "cols": cols, "d": d}

def cell_gray(a, yc, xc, r):
    H, W = a.shape[:2]
    r = float(r)
    x0 = int(round(xc - r)); y0 = int(round(yc - r)); x1 = int(round(xc + r)); y1 = int(round(yc + r))
    x0 = max(0, x0); y0 = max(0, y0); x1 = min(W, x1); y1 = min(H, y1)
    crop = a[y0:y1, x0:x1]
    im = Image.fromarray(crop).convert("L").resize((SZ, SZ), Image.LANCZOS)
    return np.asarray(im, dtype=np.uint8)

def feat(gray):
    im = Image.fromarray(gray).filter(ImageFilter.GaussianBlur(1.0))
    g = np.asarray(im).astype(float)
    g = np.abs(g - np.median(g))
    yy, xx = np.mgrid[0:SZ, 0:SZ]; c = (SZ - 1) / 2.0
    g[((yy - c) ** 2 + (xx - c) ** 2) > (SZ * 0.49) ** 2] = 0.0
    g = g - g.mean()
    return g

def ncc(a, b):
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d > 1e-9 else 0.0

def green_frac(a, yc, xc, r):
    H, W = a.shape[:2]
    r = float(r)
    x0 = max(0, int(round(xc - r))); y0 = max(0, int(round(yc - r)))
    x1 = min(W, int(round(xc + r))); y1 = min(H, int(round(yc + r)))
    crop = a[y0:y1, x0:x1]
    if crop.size == 0: return 0.0
    return float(gmask(crop).mean())

def detect(a, templates):
    """a: RGB numpy (H,W,3). templates: {id: gray128 uint8}. Returns dict."""
    L = layout(a)
    rMatch = L["d"] * 0.32; rColor = L["d"] * 0.48
    feats = {k: feat(v) for k, v in templates.items()}
    groups = [("核心", L["coreY"], 10), ("附加1", L["add1Y"], 10), ("附加2", L["add2Y"], 6)]
    cells = []
    for gname, yc, n in groups:
        for i in range(min(n, len(L["cols"]))):
            xc = L["cols"][i]
            f = feat(cell_gray(a, yc, xc, rMatch))
            best, bs = None, -2
            for k, tf in feats.items():
                s = ncc(f, tf)
                if s > bs: bs, best = s, k
            green = green_frac(a, yc, xc, rColor) > 0.12
            cells.append({"group": gname, "index": i, "id": best, "score": bs, "green": green})
    banned = []
    for c in cells:
        if not c["green"] and c["id"] not in banned:
            banned.append(c["id"])
    return {"layout": L, "cells": cells, "banned": banned}
