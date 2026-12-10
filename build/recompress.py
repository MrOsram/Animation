# -*- coding: utf-8 -*-
"""بسته‌بندی دوباره‌ی تصاویر: AVIF با کیفیت بالا، حجم بسیار کم.

دو خروجی ساخته می‌شود:
  build/master/<NN-slug>.avif   — رزولوشن کامل ۴×، کیفیت ۹۰ (نسخه‌ی آرشیو)
  build/web/<NN-slug>.avif      — ۱۸۰۰ پیکسل عرض، کیفیت ۸۲ (نسخه‌ی وب/گالری)

هیچ پیکسلی دوباره نمونه‌برداری نمی‌شود مگر برای نسخه‌ی وب (کوچک‌کردن با
Lanczos). نسخه‌ی آرشیو همان خروجی Real-ESRGAN است، فقط با کدک AVIF ذخیره
می‌شود که در همان کیفیت دیداری، چند برابر PNG کوچک‌تر است.
"""
import os, sys, json, glob, io, time
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
import numpy as np

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "build", "out")
MASTER = os.path.join(ROOT, "build", "master")
WEB = os.path.join(ROOT, "build", "web")
WEB_W = 1800
Q_MASTER, Q_WEB = 90, 82


def ssim(a, b):
    from scipy.ndimage import uniform_filter
    a = a.astype(np.float64); b = b.astype(np.float64)
    C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    ma, mb = uniform_filter(a, 7), uniform_filter(b, 7)
    va, vb = uniform_filter(a * a, 7) - ma ** 2, uniform_filter(b * b, 7) - mb ** 2
    cab = uniform_filter(a * b, 7) - ma * mb
    s = ((2 * ma * mb + C1) * (2 * cab + C2)) / ((ma ** 2 + mb ** 2 + C1) * (va + vb + C2))
    return float(s.mean())


def one(path):
    name = os.path.basename(path)[:-4]
    im = Image.open(path).convert("RGB")
    W, H = im.size
    png_bytes = os.path.getsize(path)

    mpath = os.path.join(MASTER, name + ".avif")
    t0 = time.time()
    im.save(mpath, "AVIF", quality=Q_MASTER)
    t_master = time.time() - t0

    small = im.resize((min(WEB_W, W), round(H * min(WEB_W, W) / W)), Image.LANCZOS)
    wpath = os.path.join(WEB, name + ".avif")
    small.save(wpath, "AVIF", quality=Q_WEB)

    # سنجش کیفیت نسخه‌ی آرشیو روی یک برش (سرعت)
    box = (W // 3, H // 3, W // 3 + 900, H // 3 + 700)
    ref = np.asarray(im.crop(box).convert("L"))
    got = np.asarray(Image.open(mpath).convert("RGB").crop(box).convert("L"))
    mse = ((ref.astype(float) - got) ** 2).mean()
    rec = dict(name=name, w=W, h=H, png=png_bytes,
               master=os.path.getsize(mpath), web=os.path.getsize(wpath),
               psnr=round(float(10 * np.log10(255 ** 2 / mse)), 2) if mse else 99.0,
               ssim=round(ssim(ref, got), 5), secs=round(t_master, 1))
    print(f"{name:34s} PNG {png_bytes/1e6:6.2f} -> AVIF {rec['master']/1e6:5.2f} MB "
          f"({png_bytes/rec['master']:4.1f}x)  web {rec['web']/1e3:6.0f} KB  "
          f"PSNR {rec['psnr']:5.2f}  SSIM {rec['ssim']:.4f}", flush=True)
    return rec


if __name__ == "__main__":
    os.makedirs(MASTER, exist_ok=True)
    os.makedirs(WEB, exist_ok=True)
    files = sorted(glob.glob(os.path.join(SRC, "[0-9][0-9]-*.png")))
    only = sys.argv[1:] or None
    if only:
        files = [f for f in files if os.path.basename(f)[:2] in only]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=2) as ex:
        recs = list(ex.map(one, files))
    json.dump(recs, open(os.path.join(SRC, "avif-report.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    png = sum(r["png"] for r in recs) / 1e6
    mas = sum(r["master"] for r in recs) / 1e6
    web = sum(r["web"] for r in recs) / 1e6
    print(f"\n{len(recs)} frames in {time.time()-t0:.0f}s")
    print(f"  PNG masters : {png:7.1f} MB")
    print(f"  AVIF masters: {mas:7.1f} MB  ({png/mas:.1f}x smaller, "
          f"avg SSIM {sum(r['ssim'] for r in recs)/len(recs):.4f})")
    print(f"  AVIF web    : {web:7.1f} MB  (1800px)")
