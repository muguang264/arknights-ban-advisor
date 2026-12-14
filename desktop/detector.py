"""Pure-Python ban-screen detector (mirrors validated algorithm).

与网页版保持同一套匹配流程（绿窗检测 → 高斯模糊 → |亮度-中值| → NCC），
但版面定位改为「等距链」自适应：不再依赖 x < 0.70W 这种与宽高比绑定的硬阈值，
因此在 16:9 / 21:9 / 4:3 以及任意分辨率下都能定位盟约网格。
"""
import numpy as np
from PIL import Image, ImageFilter

SZ = 128


def gmask(a):
    r, g, b = a[:, :, 0].astype(int), a[:, :, 1].astype(int), a[:, :, 2].astype(int)
    return (g > 150) & (r < 120) & (g > b + 30)


def seg1d(vals, gap):
    vals = sorted(vals)
    if not vals:
        return []
    groups, cur = [], [vals[0]]
    for v in vals[1:]:
        if v - cur[-1] <= gap:
            cur.append(v)
        else:
            groups.append(cur)
            cur = [v]
    groups.append(cur)
    return groups


def _chain(centers, tol=0.35):
    """在升序中心点里找出最长的一条「基本等距」链，返回 (链, 步长)。

    用来剔除右侧独立的绿色元素（例如「准备就绪」按钮）造成的假列。
    """
    cs = sorted(centers)
    n = len(cs)
    if n < 2:
        return cs, 0.0
    best, best_d = cs[:1], 0.0
    for i in range(n):
        for j in range(i + 1, n):
            d0 = (cs[j] - cs[i]) / (j - i)
            if d0 <= 0:
                continue
            chain = [cs[i]]
            for k in range(i + 1, n):
                if abs((cs[k] - chain[-1]) - d0) <= d0 * tol:
                    chain.append(cs[k])
            if len(chain) > len(best):
                best, best_d = chain, d0
    return best, best_d


def _row_centers(gm, yc, half, xgap, min_pix):
    H = gm.shape[0]
    y0 = max(0, int(round(yc - half)))
    y1 = min(H, int(round(yc + half)) + 1)
    if y1 <= y0:
        return []
    xg = np.where(gm[y0:y1, :])[1]
    if len(xg) == 0:
        return []
    return [(min(s) + max(s)) / 2.0 for s in seg1d(list(xg), xgap) if len(s) >= min_pix]


def layout(a):
    H, W = a.shape[:2]
    gm = gmask(a)
    ys, _ = np.where(gm)
    if len(ys) == 0:
        raise ValueError('未检测到盟约图标')

    # 比例型阈值：与分辨率无关（16:9 / 21:9 / 4:3 都适用）
    ygap = max(6.0, H * 0.010)          # 行内 y 方向允许的空隙
    min_row = max(30, H * 0.012)        # 一行至少多少绿色像素
    xgap = max(8.0, W * 0.010)          # 同一图标内 x 方向空隙
    min_pix = max(10, W * 0.0035)       # 一个图标簇至少多少绿色像素

    bands = []
    for g in seg1d(list(ys), ygap):
        if len(g) < min_row:
            continue
        yc = (min(g) + max(g)) / 2.0
        half = (max(g) - min(g)) / 2.0
        bands.append({'yc': yc, 'half': half, 'cs': _row_centers(gm, yc, half, xgap, min_pix)})
    if not bands:
        raise ValueError('未能定位盟约行')

    # 取「簇数最接近 10、间距最规整」的一行作为列基准（= 附加盟约 1 行）
    cand = []
    for b in bands:
        chain, d = _chain(b['cs'])
        if d <= 0 or not (6 <= len(chain) <= 14):
            continue
        devs = [abs((chain[k + 1] - chain[k]) - d) / d for k in range(len(chain) - 1)]
        dev = max(devs) if devs else 0.0
        if dev > 0.28:
            continue
        cand.append({'yc': b['yc'], 'chain': chain, 'd': d, 'dev': dev})
    if not cand:
        raise ValueError('未能定位盟约列')

    near10 = min(abs(len(c['chain']) - 10) for c in cand)
    pool = [c for c in cand if abs(len(c['chain']) - 10) == near10]
    pool.sort(key=lambda c: c['yc'])
    add1 = pool[-1]                      # 同分取更靠下的一行（上面那行是核心行）

    cols = sorted(add1['chain'])
    d = float(np.median(np.diff(cols))) if len(cols) > 1 else add1['d']

    # 附加盟约 2：在首列下方纵向扫描（同网页版做法）
    x0 = int(max(0, cols[0] - 0.55 * d)); x1 = int(min(W, cols[0] + 0.55 * d))
    y0 = int(add1['yc'] + 0.6 * d)
    ys2 = np.where(gm[y0:, x0:x1])[0] if y0 < H else np.array([])
    add2y = None
    if len(ys2) > max(100, H * 0.02):
        seg = seg1d(list(ys2), ygap)[0]
        add2y = (min(seg) + max(seg)) / 2.0 + y0

    # 核心行：add1 上方最近的一条绿色行带（该行可能只剩少数绿图标，故用行带而非列链）
    above = [b for b in bands if b['yc'] < add1['yc'] - 0.25 * d]
    if above:
        corey = max(above, key=lambda b: b['yc'])['yc']
    elif add2y is not None:
        corey = add1['yc'] - (add2y - add1['yc'])      # 核心行全被 ban 时按行距反推
    else:
        corey = add1['yc']

    if add2y is None:
        add2y = add1['yc'] + (add1['yc'] - corey)

    return {'coreY': corey, 'add1Y': add1['yc'], 'add2Y': add2y,
            'cols': cols, 'd': d}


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
    if crop.size == 0:
        return 0.0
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
                if s > bs:
                    bs, best = s, k
            green = green_frac(a, yc, xc, rColor) > 0.12
            cells.append({"group": gname, "index": i, "id": best, "score": bs, "green": green})
    banned = []
    for c in cells:
        if not c["green"] and c["id"] not in banned:
            banned.append(c["id"])
    return {"layout": L, "cells": cells, "banned": banned}
