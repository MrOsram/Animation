# -*- coding: utf-8 -*-
"""پاک‌سازی نهایی لبه‌ها روی خروجی‌های ارتقایافته + ساخت WEBP سبک برای گالری.

چون نوار گاتر پیش از بزرگ‌نمایی کاملاً یکنواخت بوده، برش آن پس از بزرگ‌نمایی
همان نتیجه‌ی برش قبل از بزرگ‌نمایی را می‌دهد.
"""
import os, sys, json
import cv2, numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = [os.path.join(ROOT, "build", "out"), os.path.join(ROOT, "build", "out_alt")]
FLAT_STD, DARK, BRIGHT, MAXPX = 7.0, 22, 200, 60
WEBP_W, WEBP_Q = 1920, 92


def edge_sliver(gray, side, maxpx):
    """طول نوار یکنواخت در یک لبه (۰ اگر نباشد)."""
    h, w = gray.shape
    limit = min(maxpx, (h if side in ("top", "bottom") else w) // 3)
    for k in range(limit, 0, -1):
        if side == "top":
            strip = gray[:k]
        elif side == "bottom":
            strip = gray[h - k:]
        elif side == "left":
            strip = gray[:, :k]
        else:
            strip = gray[:, w - k:]
        sd, mn = float(strip.std()), float(strip.mean())
        if sd < FLAT_STD and (mn < DARK or mn > BRIGHT):
            return k
    return 0


def trim(img, maxpx=MAXPX):
    """تا چهار دور، نوارهای یکنواخت لبه را حذف می‌کند. خروجی: (تصویر، فهرست برش‌ها)."""
    cuts = []
    for _ in range(6):
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        h, w = g.shape
        changed = False
        for side in ("top", "bottom", "left", "right"):
            k = edge_sliver(g, side, maxpx)
            if not k:
                continue
            if side == "top":
                img = img[k:]
            elif side == "bottom":
                img = img[:h - k]
            elif side == "left":
                img = img[:, k:]
            else:
                img = img[:, :w - k]
            cuts.append((side, k))
            changed = True
            break
        if not changed:
            break
    return img, cuts


def main():
    report = []
    for d in DIRS:
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith(".png"):
                continue
            p = os.path.join(d, f)
            img = cv2.imread(p)
            if img is None:
                continue
            before = img.shape[:2]
            img, cuts = trim(img)
            cv2.imwrite(p, img)
            # WEBP سبک برای گالری
            if os.path.basename(d) == "out":
                w = min(WEBP_W, img.shape[1])
                h = round(img.shape[0] * w / img.shape[1])
                small = (cv2.resize(img, (w, h), interpolation=cv2.INTER_LANCZOS4)
                         if w < img.shape[1] else img)
                cv2.imwrite(os.path.join(d, f[:-4] + ".webp"), small,
                            [cv2.IMWRITE_WEBP_QUALITY, WEBP_Q])
            report.append(dict(dir=os.path.basename(d), file=f, before=list(before),
                               after=list(img.shape[:2]), cuts=cuts))
            if cuts:
                print(f"{os.path.basename(d)}/{f}: {before} -> {img.shape[:2]} cuts={cuts}", flush=True)
    with open(os.path.join(ROOT, "build", "out", "trim-report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    print("trimmed files:", sum(1 for r in report if r["cuts"]), "/", len(report))


if __name__ == "__main__":
    main()
