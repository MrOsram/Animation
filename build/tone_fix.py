# -*- coding: utf-8 -*-
"""بازگردانی ملایم جزئیات سایه در قاب‌های بسیار تیره.

بسیاری از فریم‌ها در شیت اصلی آن‌قدر تیره‌اند که جزئیات لباس و صورت در
سیاهی گم می‌شود (بیش از ۲۵٪ پیکسل‌ها ≤۳). اینجا فقط کانال روشنایی در
فضای LAB با CLAHE بسیار ملایم (clip 1.3، کاشی ۱۶) کشیده می‌شود تا رنگ‌ها
بدون تغییر بمانند و تنها سایه‌ها کمی باز شوند.
"""
import os, glob, json
import cv2, numpy as np

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "out")
WEBP_W = 1920
CRUSHED = 0.25      # نسبت پیکسل‌های ≤۳ که «خفه‌شده» حساب می‌شود
CLIP, TILE = 1.3, 16


def main():
    changed = []
    for f in sorted(glob.glob(os.path.join(OUT, "[0-9][0-9]-*.png"))):
        im = cv2.imread(f)
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        frac = float((g <= 3).mean())
        if frac <= CRUSHED:
            continue
        lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB)
        lab[:, :, 0] = cv2.createCLAHE(clipLimit=CLIP, tileGridSize=(TILE, TILE)).apply(lab[:, :, 0])
        out = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        cv2.imwrite(f, out)
        webp = f[:-4] + ".webp"
        tw = min(WEBP_W, out.shape[1])
        small = (cv2.resize(out, (tw, round(out.shape[0] * tw / out.shape[1])),
                            interpolation=cv2.INTER_LANCZOS4)
                 if tw < out.shape[1] else out)
        cv2.imwrite(webp, small, [cv2.IMWRITE_WEBP_QUALITY, 92])
        changed.append(dict(file=os.path.basename(f), crushed=round(frac, 3)))
        print(os.path.basename(f), round(frac, 3), flush=True)
    json.dump(changed, open(os.path.join(OUT, "tone-fix.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"{len(changed)} frames tone-adjusted")


if __name__ == "__main__":
    main()
