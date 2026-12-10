# -*- coding: utf-8 -*-
"""انتخاب بهترین خروجی برای هر سلول بین دو مدل، با سنجه‌ی بی‌مرجع.

سنجه: تیزی (واریانس لاپلاسین) + جریمه‌ی نویز (انحراف معیار فیلتر بالاگذر در نواحی یکنواخت).
"""
import os, sys, json
import cv2, numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "build", "out")        # anime6b (کندتر، دقیق‌تر)
B = os.path.join(ROOT, "build", "out_alt")    # animevideo (سریع‌تر)


def metrics(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    lap = cv2.Laplacian(g, cv2.CV_32F)
    sharp = float(lap.var())
    # نواحی یکنواخت: میانگین محلی نزدیک به هم
    blur = cv2.blur(g.astype(np.float32), (5, 5))
    flat = np.abs(g.astype(np.float32) - blur) < 1.0
    noise = float(lap[flat].std()) if flat.sum() > 1000 else float(lap.std())
    return sharp, noise


def main():
    rows = []
    names = sorted(f for f in os.listdir(B) if f.endswith(".png"))
    for f in names:
        pa, pb = os.path.join(A, f), os.path.join(B, f)
        if not os.path.exists(pa):
            continue
        ia, ib = cv2.imread(pa), cv2.imread(pb)
        if ia is None or ib is None:
            continue
        sa, na = metrics(ia)
        sb, nb = metrics(ib)
        # امتیاز: تیزی نرمال‌شده منهای جریمه‌ی نویز
        score_a = sa / (1 + na)
        score_b = sb / (1 + nb)
        pick = "A" if score_a >= score_b else "B"
        rows.append(dict(file=f, sharpA=round(sa, 1), noiseA=round(na, 1),
                         sharpB=round(sb, 1), noiseB=round(nb, 1),
                         scoreA=round(score_a, 1), scoreB=round(score_b, 1), pick=pick))
        print(f'{f:40s} A sharp={sa:8.1f} noise={na:5.1f} | B sharp={sb:8.1f} noise={nb:5.1f} -> {pick}', flush=True)
    with open(os.path.join(ROOT, "build", "out", "choice.json"), "w", encoding="utf-8") as fh:
        json.dump(rows, fh, ensure_ascii=False, indent=1)
    print("count", len(rows), "A wins", sum(r["pick"] == "A" for r in rows))


if __name__ == "__main__":
    main()
