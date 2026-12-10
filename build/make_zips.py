# -*- coding: utf-8 -*-
"""ساخت بسته‌های قابل‌دانلود (AVIF) همراه توضیحات و فراداده.

خروجی:
  downloads/story-images-web-avif.zip   — ۱۸۰۰ پیکسل، ~۶ مگابایت
  downloads/story-images-full-avif.zip  — رزولوشن کامل ۴×، ~۴۲ مگابایت
"""
import os, sys, json, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meta2 import CELLS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DL = os.path.join(ROOT, "downloads")


def readme(label, px, files):
    L = ["مجموعه‌ی «شکاف سرخ» — داستان‌بورد برش‌خورده و ارتقایافته (۴×)",
         "=" * 58, "",
         "تصاویر با برش دقیق از پنج شیت داستان‌بورد به دست آمده‌اند و با",
         "Real-ESRGAN (نسخه‌ی anime) چهار برابر بزرگ‌نمایی شده‌اند.",
         "", f"بسته: {label} ({px})", "قالب: AVIF", f"تعداد: {len(files)} تصویر", "",
         "فهرست به ترتیب روایت:", ""]
    for m in sorted(CELLS.values(), key=lambda m: m["order"]):
        L.append(f"{m['order']}. {m['title']}  —  {m['title_en']}")
        L.append(f"   {m['chapter']} | شیت: {m['sheet_title']}")
        L.append(f"   فایل: {m['order']:02d}-{m['slug']}.avif")
        L.append("")
    L += ["", "شیت‌های منبع:",
          "  A: a_cinematic_anime_style_storyboard_collage_in_a_g.png (۳×۳)",
          "  B: six_frames_1672x941.png (۳×۲)",
          "  C: 6_frames_1672x941_each.png (۳×۲)",
          "  D: file_000000001a1482109c2fa8cf6b36834b.png (۲×۳)",
          "  E: 12_frames_1672x941_each.png (۳×۴)", ""]
    return "\n".join(L)


def build(kind):
    os.makedirs(DL, exist_ok=True)
    src = os.path.join(ROOT, "build", "master" if kind == "full" else "web")
    label = "رزولوشن کامل" if kind == "full" else "نسخه‌ی وب"
    px = "تا ۶۶۸۸ پیکسل" if kind == "full" else "۱۸۰۰ پیکسل عرض"
    zpath = os.path.join(DL, f"story-images-{'full' if kind == 'full' else 'web'}-avif.zip")

    recs = []
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_STORED) as z:  # AVIF از قبل فشرده است
        for key, m in sorted(CELLS.items(), key=lambda kv: kv[1]["order"]):
            name = f"{m['order']:02d}-{m['slug']}"
            f = os.path.join(src, name + ".avif")
            if not os.path.exists(f):
                continue
            z.write(f, name + ".avif")
            recs.append(dict(order=m["order"], file=name + ".avif", title=m["title"],
                             title_en=m["title_en"], chapter=m["chapter"],
                             description=m["desc"], tags=m["tags"],
                             sheet=m["sheet_title"], cell=key))
        z.writestr("README.txt", readme(label, px, [r["file"] for r in recs]))
        z.writestr("metadata.json", json.dumps(recs, ensure_ascii=False, indent=1))
    print(f"{zpath}  {os.path.getsize(zpath)/1e6:.1f} MB  ({len(recs)} images)")


if __name__ == "__main__":
    for k in (sys.argv[1:] or ["web", "full"]):
        build(k)
