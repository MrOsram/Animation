# -*- coding: utf-8 -*-
"""برش شیت‌های داستان‌بورد + ارتقای کیفیت با Real-ESRGAN (ONNX) + خروجی وب.

خروجی: build/out/NN-slug.png (کیفیت بالا) و build/out/NN-slug.webp (برای گالری)
"""
import argparse, json, os, sys, hashlib
import numpy as np, cv2
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slice import split_sheet
from meta2 import SHEETS, CELLS

Image.MAX_IMAGE_PIXELS = None
UPLOADS = "/tmp/arena-coding-uploads"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build", "out")
SR_MODEL = "/tmp/sr/RealESRGAN_ONNX-main/pretrained_models/RealESRGAN_ANIME_6B_512x512.onnx"


# ---------------------------------------------------------------- ارتقای کیفیت
class Upscaler:
    def __init__(self, model=SR_MODEL, tile=192, pad=10):
        self.net = cv2.dnn.readNetFromONNX(model)
        self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        self.tile, self.pad = tile, pad

    def up(self, bgr):
        """۴× با کاشی‌بندی هم‌پوشان و دوخت بی‌درز."""
        H, W = bgr.shape[:2]
        out = np.zeros((H * 4, W * 4, 3), np.uint8)
        T, P = self.tile, self.pad
        for y in range(0, H, T):
            for x in range(0, W, T):
                y1, x1 = min(y + T, H), min(x + T, W)
                y0, x0 = max(0, y - P), max(0, x - P)
                yb, xb = min(H, y1 + P), min(W, x1 + P)
                blob = cv2.dnn.blobFromImage(bgr[y0:yb, x0:xb], 1 / 255.0, swapRB=True)
                self.net.setInput(blob)
                o = self.net.forward()[0].transpose(1, 2, 0)
                o = cv2.cvtColor(np.clip(o * 255, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
                oy, ox = (y - y0) * 4, (x - x0) * 4
                out[y * 4:y1 * 4, x * 4:x1 * 4] = o[oy:oy + (y1 - y) * 4, ox:ox + (x1 - x) * 4]
        return out


# ---------------------------------------------------------------- پالایش ظاهری
def kill_seam_slivers(img, max_w=26, max_h=26, flat_std=6.0, bright=60, dark=14):
    """نوارهای باریکِ کاملاً یکنواخت چسبیده به لبه را می‌برد — چه روشن (خط درز)
    و چه کاملاً سیاه (باقی‌مانده‌ی گاتر شیت)."""
    def flat(strip):
        sd, mn = strip.std(), strip.mean()
        return sd < flat_std and (mn > bright or mn < dark)

    for _ in range(4):
        h, w = img.shape[:2]
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        cut = False
        for k in range(2, min(max_h, h // 3) + 1):
            if flat(g[:k]):
                img, cut = img[k:], True
                break
        if cut:
            continue
        for k in range(2, min(max_h, h // 3) + 1):
            if flat(g[h - k:]):
                img, cut = img[:h - k], True
                break
        if cut:
            continue
        for k in range(2, min(max_w, w // 3) + 1):
            if flat(g[:, :k]):
                img, cut = img[:, k:], True
                break
        if cut:
            continue
        for k in range(2, min(max_w, w // 3) + 1):
            if flat(g[:, w - k:]):
                img, cut = img[:, :w - k], True
                break
        if not cut:
            break
    return img


def grade(img, lift=1.0):
    """اصلاح ملایم: کشش کنتراست در سایه‌ها بدون تغییر رنگ."""
    # فقط اگر تصویر بیش از اندازه تیره باشد
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    p50 = float(np.percentile(g, 50))
    if p50 < 28:
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        l = cv2.createCLAHE(clipLimit=1.4, tileGridSize=(8, 8)).apply(l)
        img = cv2.cvtColor(cv2.merge([l, a, b]), cv2.COLOR_LAB2BGR)
    return img


# ---------------------------------------------------------------- اجرا
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="فقط سلول مشخص، مثل a1")
    ap.add_argument("--no-sr", action="store_true")
    ap.add_argument("--sheet", default=None, help="فقط یک شیت")
    ap.add_argument("--min-px", type=int, default=0,
                    help="فقط سلول‌هایی که پیش از ارتقا از این تعداد پیکسل بزرگ‌ترند")
    args = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    up = None if args.no_sr else Upscaler()

    report = []
    for sheet_id, spec in SHEETS.items():
        if args.sheet and sheet_id != args.sheet:
            continue
        path = os.path.join(UPLOADS, spec["file"])
        im = cv2.imread(path)
        cells, info = split_sheet(im, spec["cols"], spec["rows"])
        by_rc = {(c["row"], c["col"]): c for c in cells}
        for cell_id, meta in CELLS.items():
            if meta["sheet"] != sheet_id:
                continue
            if args.only and cell_id != args.only:
                continue
            r, c = meta["rc"]
            src_cell = by_rc[(r, c)]["img"]
            if args.min_px and src_cell.shape[0] * src_cell.shape[1] < args.min_px:
                continue
            cell = src_cell
            raw_h, raw_w = cell.shape[:2]
            cell = kill_seam_slivers(cell)
            # نسبت تصویر اصلی برای بررسی
            ar_raw = raw_w / raw_h
            ar_cut = cell.shape[1] / cell.shape[0]
            big = up.up(cell) if up else cv2.resize(
                cell, None, fx=4, fy=4, interpolation=cv2.INTER_LANCZOS4)
            big = grade(big)
            name = f"{meta['order']:02d}-{meta['slug']}"
            png = os.path.join(OUT, name + ".png")
            webp = os.path.join(OUT, name + ".webp")
            cv2.imwrite(png, big)
            # WEBP سبک برای گالری (حداکثر ۱۹۲۰ پیکسل عرض، حتی برای سلول‌های بزرگ)
            tw = min(1920, big.shape[1])
            h2 = cv2.resize(big, (tw, round(big.shape[0] * tw / big.shape[1])),
                            interpolation=cv2.INTER_LANCZOS4) if tw < big.shape[1] else big
            cv2.imwrite(webp, h2, [cv2.IMWRITE_WEBP_QUALITY, 92])
            report.append(dict(id=cell_id, sheet=sheet_id, name=name,
                               raw=[raw_w, raw_h], cut=list(cell.shape[1::-1]),
                               ar_raw=round(ar_raw, 3), ar_cut=round(ar_cut, 3),
                               out=list(big.shape[1::-1])))
            print(f"{cell_id} {sheet_id} r{r}c{c} {raw_w}x{raw_h} -> {cell.shape[1]}x{cell.shape[0]} -> {big.shape[1]}x{big.shape[0]}", flush=True)

    # ادغام با گزارش قبلی تا اجراهای تک‌شیتی، بقیه‌ی رکوردها را پاک نکنند
    rp = os.path.join(OUT, "cut-report.json")
    merged = {}
    if os.path.exists(rp):
        for r in json.load(open(rp, encoding="utf-8")):
            merged[r["id"]] = r
    for r in report:
        merged[r["id"]] = r
    with open(rp, "w", encoding="utf-8") as f:
        json.dump([merged[k] for k in sorted(merged, key=lambda x: (x[0], int(x[1:])))],
                  f, ensure_ascii=False, indent=1)
    print("done", len(report), "cells")


if __name__ == "__main__":
    main()
