# -*- coding: utf-8 -*-
"""ساخت بسته‌های قابل‌دانلود از تصاویر برش‌خورده و ارتقایافته.

خروجی: build/zips/story-images-2x.zip  (WEBP، مناسب وب/گالری)
        build/zips/story-images-4x.zip  (PNG، کیفیت کامل برای چاپ/آرشیو)
"""
import os, sys, json, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meta2 import CELLS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build", "out")
ZIPS = os.path.join(ROOT, "build", "zips")


def readme(fmt, files):
    lines = ["مجموعه‌ی «شکاف سرخ» — داستان‌بورد برش‌خورده و ارتقایافته",
             "=" * 58, "",
             "این بسته شامل تصاویری است که با برش دقیق از پنج شیت داستان‌بورد",
             "به دست آمده‌اند و با مدل Real-ESRGAN (نسخه‌ی anime) چهار برابر",
             "بزرگ‌نمایی و اصلاح شده‌اند.", "",
             f"قالب فایل‌ها: {fmt}", f"تعداد تصاویر: {len(files)}", "",
             "فهرست به ترتیب روایت:", ""]
    for meta in sorted(CELLS.values(), key=lambda m: m["order"]):
        lines.append(f"{meta['order']}. {meta['title']}  —  {meta['title_en']}")
        lines.append(f"   {meta['chapter']} | شیت: {meta['sheet_title']}")
        lines.append(f"   فایل: {meta['order']:02d}-{meta['slug']}.{fmt.lower()}")
        lines.append("")
    lines += ["", "تصاویر از شیت‌های زیر استخراج شده‌اند:",
              "  A: a_cinematic_anime_style_storyboard_collage_in_a_g.png (۳×۳)",
              "  B: six_frames_1672x941.png (۳×۲)",
              "  C: 6_frames_1672x941_each.png (۳×۲)",
              "  D: file_000000001a1482109c2fa8cf6b36834b.png (۲×۳)",
              "  E: 12_frames_1672x941_each.png (۳×۴)", ""]
    return "\n".join(lines)


def build(kind):
    os.makedirs(ZIPS, exist_ok=True)
    ext = "webp" if kind == "2x" else "png"
    zpath = os.path.join(ZIPS, "story-images-web.zip" if kind == "2x" else "story-images-full-png.zip")
    files = []
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for meta in sorted(CELLS.values(), key=lambda m: m["order"]):
            name = f"{meta['order']:02d}-{meta['slug']}"
            src = os.path.join(OUT, f"{name}.{ext}")
            if not os.path.exists(src):
                print("missing", src)
                continue
            z.write(src, f"{name}.{ext}")
            files.append(name)
        z.writestr("README.txt", readme(ext.upper(), files))
        meta_json = [dict(order=m["order"], file=f"{m['order']:02d}-{m['slug']}.{ext}",
                          title=m["title"], title_en=m["title_en"], chapter=m["chapter"],
                          description=m["desc"], tags=m["tags"],
                          sheet=m["sheet_title"], cell=key)
                     for key, m in sorted(CELLS.items(), key=lambda kv: kv[1]["order"])
                     if f"{m['order']:02d}-{m['slug']}" in files]
        z.writestr("metadata.json", json.dumps(meta_json, ensure_ascii=False, indent=1))
    print(f"{zpath}  {os.path.getsize(zpath)/1024/1024:.1f} MB  ({len(files)} images)")


if __name__ == "__main__":
    for k in (sys.argv[1:] or ["2x", "4x"]):
        build(k)
