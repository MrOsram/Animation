# -*- coding: utf-8 -*-
"""ساخت گالری تک‌فایلی و خودبسنده از تصاویر استخراج‌شده."""
import base64, hashlib, io, json, os, sys

sys.path.insert(0, os.path.dirname(__file__))
from meta import ITEMS, CHAPTERS_ORDER
from meta2 import CELLS, SHEETS
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX = os.path.join(ROOT, "extracted")
OUTDIR = os.path.join(ROOT, "build", "out")
OUT = os.path.join(ROOT, "gallery.html")
INDEX = os.path.join(ROOT, "index.html")
THUMB_W, FULL_W, FULL_Q, THUMB_Q = 900, 2000, 86, 72

# --- نقشه‌ی تکراری‌ها ---------------------------------------------------------
by_hash = {}
for dp, _, fs in os.walk(EX):
    for f in fs:
        p = os.path.join(dp, f)
        rel = os.path.relpath(p, EX)
        by_hash.setdefault(hashlib.md5(open(p, "rb").read()).hexdigest(), []).append(rel)

def enc(im, w, q):
    if im.width > w:
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    b = io.BytesIO()
    im.convert("RGB").save(b, "WEBP", quality=q, method=6)
    return base64.b64encode(b.getvalue()).decode()

items = []
total_raw = 0
for it in ITEMS:
    src = os.path.join(EX, it["file"])
    if not os.path.exists(src):
        raise SystemExit("missing: " + it["file"])
    h = hashlib.md5(open(src, "rb").read()).hexdigest()
    related = sorted(p for p in by_hash[h] if p != it["file"])
    im = Image.open(src)
    thumb, full = enc(im, THUMB_W, THUMB_Q), enc(im, FULL_W, FULL_Q)
    total_raw += os.path.getsize(src)
    items.append(dict(
        it, w=im.width, h=im.height, bytes=os.path.getsize(src),
        kb=round(os.path.getsize(src) / 1024), thumb=thumb, full=full,
        related=related, dup_count=len(related) + 1,
        gw=im.width, gh=im.height,
    ))

# --- مجموعه‌ی دوم: تصاویر برش‌خورده و ارتقایافته ---------------------------------
def build_stage2():
    """کارت‌های تصاویر تازه: برش دقیق + Real-ESRGAN ۴× ."""
    import cv2  # فقط برای خواندن ابعاد
    out = []
    CR = os.path.join(OUTDIR, "cut-report.json")
    report = {}
    if os.path.exists(CR):
        for r in json.load(open(CR, encoding="utf-8")):
            report[r["name"]] = r
    for key, meta in CELLS.items():
        name = f"{meta['order']:02d}-{meta['slug']}"
        png = os.path.join(OUTDIR, name + ".png")
        if not os.path.exists(png):
            continue
        im = Image.open(png).convert("RGB")
        webp = os.path.join(OUTDIR, name + ".webp")
        if os.path.exists(webp):
            # از WEBP آماده (۱۹۲۰ پیکسل) استفاده می‌کنیم: سریع و سبک
            small = Image.open(webp).convert("RGB")
            full = base64.b64encode(open(webp, "rb").read()).decode()
            thumb = enc(small, THUMB_W, THUMB_Q)
            gw, gh = small.width, small.height
        else:
            thumb, full = enc(im, THUMB_W, THUMB_Q), enc(im, FULL_W, FULL_Q)
            gw, gh = im.width, im.height
        out.append(dict(
            file="", slug=meta["slug"], order=meta["order"],
            chapter=meta["chapter"], title=meta["title"], title_en=meta["title_en"],
            desc=meta["desc"], tags=meta["tags"],
            w=im.width, h=im.height, gw=gw, gh=gh, bytes=os.path.getsize(png),
            kb=round(os.path.getsize(png) / 1024),
            thumb=thumb, full=full, related=[], dup_count=1,
            set="B", set_title="برش تازه + ارتقای ۴×",
            source=f"build/out/{name}.png",
            sheet_title=SHEETS[meta["sheet"]]["title"],
            sheet_cell=key,
            raw=list(report.get(name, {}).get("raw", [])),
            upscale=4,
            gallery_file=f"build/out/{name}.webp",
        ))
    # نرمال‌سازی اندازه‌ها در دسته‌ی دوم
    for i, it in enumerate(out, 1):
        it["order"] = i
    return out

stage2 = build_stage2()
for it in items:
    it.setdefault("set", "A")
    it.setdefault("set_title", "مجموعه‌ی اصلی (۵۵ فایل از شش آرشیو)")
    it["sheet_title"] = ""
    it["upscale"] = 1
    it["gallery_file"] = ""
items_all = stage2 + items

# --- بررسی پوشش: هر تصویر یکتا باید دقیقاً یک کارت داشته باشد -----------------
covered = {i["file"] for i in items}
assert len(covered) == len(items), "کارت تکراری برای یک فایل"
assert len(items) == len(by_hash), f"{len(by_hash)} تصویر یکتا اما {len(items)} کارت"
known = {f for g in by_hash.values() for f in g}
canonical = {i["file"]: i for i in items}
for i in items:
    for r in i["related"]:
        assert r in known, "فایل مرتبط ناشناخته: " + r
        assert r not in canonical, "فایل مرتبط همان کارت است: " + r

items = items_all
data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
chapters = []
for c in [x.get("chapter") for x in items]:
    if c and c not in chapters:
        chapters.append(c)

tpl = open(os.path.join(ROOT, "build", "template.html"), encoding="utf-8").read()
html = (tpl.replace("/*__DATA__*/", data)
           .replace("/*__CHAPTERS__*/", json.dumps(chapters, ensure_ascii=False)))
open(OUT, "w", encoding="utf-8").write(html)

# index.html = نقطه‌ی ورود GitHub Pages (همان فایل، بدون تغییر محتوا)
INDEX_HEAD = ('<!-- GitHub Pages entry point — '
              'generated copy of gallery.html by build/build.py -->\n')
open(INDEX, "w", encoding="utf-8").write(INDEX_HEAD + html)

print(f"{len(items)} items ({len(stage2)} new + {len(items)-len(stage2)} original) -> {OUT}  {os.path.getsize(OUT)/1024/1024:.2f} MB")
print(f"index -> {INDEX}  {os.path.getsize(INDEX)/1024/1024:.2f} MB")
