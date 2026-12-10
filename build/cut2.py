# -*- coding: utf-8 -*-
"""اجرای موازی با مدل سریع‌تر (RealESRGAN AnimeVideo v3) برای مقایسه و انتخاب بهترین خروجی."""
import os, sys, json
import cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slice import split_sheet
from meta2 import SHEETS, CELLS
from cut import kill_seam_slivers, grade

UPLOADS = "/tmp/arena-coding-uploads"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build", "out_alt")
MODEL = "/tmp/sr/RealESRGAN-AnimeVideo-v3-x4-ONNX-main/RealESR-AnimeVideo-v3_x4.onnx"


def up4(net, bgr, tile=512, pad=10):
    H, W = bgr.shape[:2]
    out = np.zeros((H * 4, W * 4, 3), np.uint8)
    for y in range(0, H, tile):
        for x in range(0, W, tile):
            y1, x1 = min(y + tile, H), min(x + tile, W)
            y0, x0 = max(0, y - pad), max(0, x - pad)
            yb, xb = min(H, y1 + pad), min(W, x1 + pad)
            blob = cv2.dnn.blobFromImage(bgr[y0:yb, x0:xb], 1 / 255.0, swapRB=True)
            net.setInput(blob)
            o = net.forward()[0].transpose(1, 2, 0)
            o = cv2.cvtColor(np.clip(o * 255, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
            oy, ox = (y - y0) * 4, (x - x0) * 4
            out[y * 4:y1 * 4, x * 4:x1 * 4] = o[oy:oy + (y1 - y) * 4, ox:ox + (x1 - x) * 4]
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    net = cv2.dnn.readNetFromONNX(MODEL)
    for sheet_id, spec in SHEETS.items():
        im = cv2.imread(os.path.join(UPLOADS, spec["file"]))
        cells, _ = split_sheet(im, spec["cols"], spec["rows"])
        by_rc = {(c["row"], c["col"]): c for c in cells}
        for key, meta in sorted(CELLS.items(), key=lambda kv: kv[1]["order"]):
            if meta["sheet"] != sheet_id:
                continue
            cell = kill_seam_slivers(by_rc[meta["rc"]]["img"])
            big = grade(up4(net, cell))
            name = f"{meta['order']:02d}-{meta['slug']}"
            cv2.imwrite(os.path.join(OUT, name + ".png"), big)
            print(key, name, big.shape[1], "x", big.shape[0], flush=True)


if __name__ == "__main__":
    main()
