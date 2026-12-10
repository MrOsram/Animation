# -*- coding: utf-8 -*-
"""اصلاح لبه‌ها پس از بزرگ‌نمایی.

شیت‌ها بین قاب‌ها «خط جداکننده‌ی روشن» و «فاصله‌ی سیاه» دارند. وقتی یک
سلول بریده می‌شود، گاهی دنباله‌ی «فاصله‌ی تیره + خط روشن» به لبه‌ی قاب
می‌چسبد. این اسکریپت از هر لبه به داخل نگاه می‌کند و اگر چنین دنباله‌ای
دید، آن را می‌بُرد؛ ولی اگر لبه‌ی تصویر خودش محتوای تیره‌ی طبیعی باشد
دست نمی‌زند.

قاعده‌ی تصمیم (به ترتیب):
  ۱) یک نوار روشنِ نازک (mean > BRIGHT، ضخامت < ۵٪ بعد) پیدا کن.
  ۲) مطمئن شو دو طرفش تیره‌تر است (یعنی خط جداست، نه آسمان روشن).
  ۳) برش را تا انتهای نوار + هر فاصله‌ی یکنواخت بعدش ادامه بده.
اگر نوار روشنی پیدا نشد، فقط «فاصله‌ی کاملاً یکنواخت و بسیار تیره»ی
چسبیده به لبه (std < 1.2، mean < 12) حذف می‌شود.
"""
import os, sys, glob, json
import cv2, numpy as np

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "out")
WEBP_W = 1920
BRIGHT = 90.0        # روشنایی خط جداکننده
BAND_MAX = 0.05      # حداکثر ضخامت خط روشن
BAND_TOL = 25.0      # تحمل افت روشنایی داخل خط (خط گاهی گرادیانی است)
MAX_TRIM = 0.06      # حداکثر برش از هر لبه
DEAD_MEAN, DEAD_STD = 12.0, 1.2   # فاصله‌ی کاملاً مرده


def profiles(gray, edge):
    if edge == "top":
        return gray.mean(axis=1), gray.std(axis=1)
    if edge == "bottom":
        return gray.mean(axis=1)[::-1], gray.std(axis=1)[::-1]
    if edge == "left":
        return gray.mean(axis=0), gray.std(axis=0)
    return gray.mean(axis=0)[::-1], gray.std(axis=0)[::-1]


def find_band(mean, std, limit):
    """نوار روشن نازک با دو طرف تیره‌تر را پیدا می‌کند؛ (start, end) یا None."""
    n = len(mean)
    band_lim = max(3, int(n * BAND_MAX))
    i = 0
    while i < min(limit, n - 1):
        if mean[i] > BRIGHT:
            j = i
            ref = mean[i]
            while j < min(i + band_lim, limit, n - 1):
                nxt = mean[j + 1]
                if nxt > BRIGHT:
                    j += 1
                    ref = max(ref, nxt) if nxt > ref else ref
                    continue
                break
            # خط باید بعدش افت روشنایی داشته باشد
            if j + 1 < n and mean[j + 1] < BRIGHT and mean[j] >= BRIGHT:
                below = mean[j + 1:min(j + 1 + max(6, band_lim), n)]
                if len(below) and below.mean() < BRIGHT:
                    return i, j
        i += 1
    return None


def trim_len(gray, edge):
    mean, std = profiles(gray, edge)
    n = len(mean)
    limit = int(n * MAX_TRIM)
    band = find_band(mean, std, limit)
    if band:
        start, end = band
        k = end + 1
        # فاصله‌ی یکنواخت/تیره‌ی بعد از خط را هم بردار (جداکننده‌های شیت
        # یک نوار سیاه دارند که در بزرگ‌نمایی کمی نویز می‌گیرد)
        while k < limit and mean[k] < 25.0 and std[k] < 12.0:
            k += 1
        # فاصله‌ی یکنواخت قبل از خط (چسبیده به لبه) هم بخشی از نوار است
        return k
    # هیچ خط روشنی نبود: فقط فاصله‌ی «مرده»ی چسبیده به لبه
    k = 0
    while k < limit and mean[k] < DEAD_MEAN and std[k] < DEAD_STD:
        k += 1
    return k if 0 < k < limit else 0


def process(path, dry=False):
    im = cv2.imread(path)
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    t, b = trim_len(g, "top"), trim_len(g, "bottom")
    l, r = trim_len(g, "left"), trim_len(g, "right")
    if not any([t, b, l, r]):
        return None
    H, W = g.shape
    if H - t - b < H * 0.9 or W - l - r < W * 0.9:
        return None
    rec = dict(file=os.path.basename(path), top=t, bottom=b, left=l, right=r)
    if dry:
        return rec
    cut = im[t:H - b, l:W - r]
    cv2.imwrite(path, cut)
    webp = path[:-4] + ".webp"
    tw = min(WEBP_W, cut.shape[1])
    small = (cv2.resize(cut, (tw, round(cut.shape[0] * tw / cut.shape[1])),
                        interpolation=cv2.INTER_LANCZOS4)
             if tw < cut.shape[1] else cut)
    cv2.imwrite(webp, small, [cv2.IMWRITE_WEBP_QUALITY, 92])
    rec["new"] = [cut.shape[1], cut.shape[0]]
    return rec


if __name__ == "__main__":
    dry = "--dry" in sys.argv
    files = sorted(glob.glob(os.path.join(OUT, "[0-9][0-9]-*.png")))
    changed = []
    for f in files:
        rec = process(f, dry)
        if rec:
            changed.append(rec)
            print(rec, flush=True)
    print(f"{len(changed)}/{len(files)} cells adjusted{' (dry run)' if dry else ''}")
    if not dry:
        json.dump(changed, open(os.path.join(OUT, "edge-fix.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
