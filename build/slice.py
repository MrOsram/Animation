# -*- coding: utf-8 -*-
"""برش دقیق شیت‌های داستان‌بورد.

منطق: مرز سلول‌ها به‌طور پیش‌فرض همان مرز دقیق شبکه است؛ فقط اگر گاتر واقعی
(نوار یکنواخت با پهنای کافی) نزدیک آن مرز پیدا شود، مرز به وسط گاتر منتقل می‌شود.
نوارهای سیاه/حاشیه‌ی یکنواخت هم از لبه‌ی هر سلول حذف می‌شوند.
"""
import numpy as np, cv2


def _runs(mask):
    idx = np.where(mask)[0]
    out = []
    if len(idx) == 0:
        return out
    s = p = idx[0]
    for i in idx[1:]:
        if i == p + 1:
            p = i
        else:
            out.append((s, p)); s = p = i
    out.append((s, p))
    return out


def find_gutters(prof, min_w=2, max_w_frac=0.06):
    """بازه‌های یکنواخت (گاتر) روی پروفایل انحراف معیار."""
    thr = max(4.0, 0.30 * float(np.median(prof)))
    maxw = max(min_w, int(len(prof) * max_w_frac))
    return [(a, b) for a, b in _runs(prof < thr) if min_w <= b - a + 1 <= maxw]


def boundaries(prof, n, dim, gutters, tol_frac=0.22):
    """مرزهای n سلول: مرز شبکه، یا وسط گاتر اگر نزدیک باشد."""
    step = dim / n
    out = [0]
    for k in range(1, n):
        guess = step * k
        tol = step * tol_frac
        near = [g for g in gutters if abs((g[0] + g[1]) / 2 - guess) <= tol]
        out.append(int(round((near[0][0] + near[0][1] + 1) / 2)) if near else int(round(guess)))
    out.append(dim)
    return out


def trim_dark_margins(cell, black=10, trigger_frac=0.02):
    """حاشیه‌های تیره‌ی بزرگ (فاصله‌ی مرده‌ی بین سلول‌ها) را حذف می‌کند.
    فقط وقتی که مجموع حاشیه‌ی تیره از trigger_frac بیشتر باشد — تا لبه‌های
    عمداً تیره‌ی نقاشی بریده نشوند."""
    g = cv2.cvtColor(cell, cv2.COLOR_BGR2GRAY)
    h, w = g.shape
    rowmax, colmax = g.max(axis=1), g.max(axis=0)

    def count(profile):
        n = 0
        for v in profile:
            if v <= black:
                n += 1
            else:
                break
        return n

    top = count(rowmax); bot = count(rowmax[::-1])
    left = count(colmax); right = count(colmax[::-1])
    if trigger_frac < (top + bot) / h < 0.62:
        cell = cell[top:h - bot if bot else h]
    if trigger_frac < (left + right) / w < 0.62:
        cell = cell[:, left:w - right if right else w]
    return cell


def solid_bands(prof_max, black=6, min_len=3):
    """بازه‌های کاملاً سیاه (جداکننده‌ی قطعی)."""
    return [(a, b) for a, b in _runs(prof_max <= black) if b - a + 1 >= min_len]


def segments_from_bands(bands, dim, min_len=40):
    """بازه‌های محتوا بین نوارهای سیاه."""
    segs, prev = [], 0
    for a, b in bands:
        if a > prev:
            segs.append((prev, a - 1))
        prev = b + 1
    if prev < dim:
        segs.append((prev, dim - 1))
    return [(a, b) for a, b in segs if b - a + 1 >= min_len]


def split_sheet(im, ncols, nrows, bar_black=10, bar_min=4):
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    H, W = gray.shape
    xs, ys = gray.std(axis=0), gray.std(axis=1)
    gx, gy = find_gutters(xs), find_gutters(ys)
    # مرز پیش‌فرض = مرز دقیق شبکه؛ گاتر تنها وقتی جابه‌جا می‌کند که پهن و مرکزی باشد
    xb = boundaries(xs, ncols, W, [g for g in gx if g[1] - g[0] + 1 >= 3])
    yb = boundaries(ys, nrows, H, [g for g in gy if g[1] - g[0] + 1 >= 3])

    # اگر مرزها با گاتر منطبق شدند، نیم‌گاتر باقی‌مانده هم از لبه‌ی سلول حذف می‌شود
    gx_centers = {(a + b + 1) // 2 for a, b in gx}
    gy_centers = {(a + b + 1) // 2 for a, b in gy}

    # اگر شیت با نوارهای کاملاً سیاه به ردیف/ستون تقسیم شده باشد، همان مرزها قطعی‌اند
    rb = solid_bands(gray.max(axis=1))
    cb = solid_bands(gray.max(axis=0))
    ysegs = segments_from_bands(rb, H)
    xsegs = segments_from_bands(cb, W)
    if len(ysegs) == nrows:
        yb = [ysegs[0][0]] + [sg[1] + 1 for sg in ysegs]
    if len(xsegs) == ncols:
        xb = [xsegs[0][0]] + [sg[1] + 1 for sg in xsegs]

    cells = []
    for r in range(nrows):
        for c in range(ncols):
            x0, x1, y0, y1 = xb[c], xb[c + 1], yb[r], yb[r + 1]
            cell = im[y0:y1, x0:x1].copy()
            cell = trim_bars(cell, bar_black, bar_min)
            cell = trim_dark_margins(cell, bar_black)
            cells.append(dict(img=cell, row=r, col=c, box=(x0, y0, x1, y1)))
    return cells, dict(xb=xb, yb=yb, gutters_x=gx, gutters_y=gy)


def trim_bars(cell, black=10, min_bar=4):
    """نوارهای تیره‌ی یکنواخت بالا/پایین/چپ/راست (لترباکس) را حذف می‌کند.
    فقط نوارهایی که به‌طور کامل سیاه‌اند و دست‌کم min_bar پیکسل‌اند."""
    g = cv2.cvtColor(cell, cv2.COLOR_BGR2GRAY)
    h, w = g.shape

    def count(profile):
        n = 0
        for v in profile:
            if v <= black:
                n += 1
            else:
                break
        return n

    top = count(g.max(axis=1))
    bot = count(g.max(axis=1)[::-1])
    left = count(g.max(axis=0))
    right = count(g.max(axis=0)[::-1])

    def keep(n):
        return n if n >= min_bar else 0

    top, bot, left, right = keep(top), keep(bot), keep(left), keep(right)
    if top + bot >= h * 0.6 or left + right >= w * 0.6:
        return cell
    return cell[top:h - bot if bot else h, left:w - right if right else w]
