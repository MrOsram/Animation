# -*- coding: utf-8 -*-
"""ساخت گالری تک‌فایلی و خودبسنده از تصاویر استخراج‌شده."""
import base64, hashlib, io, json, os, sys

sys.path.insert(0, os.path.dirname(__file__))
from meta import ITEMS, CHAPTERS_ORDER
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX = os.path.join(ROOT, "extracted")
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
    ))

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

data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
chapters = [c for c in CHAPTERS_ORDER if any(i["chapter"] == c for i in items)]

tpl = open(os.path.join(ROOT, "build", "template.html"), encoding="utf-8").read()
html = (tpl.replace("/*__DATA__*/", data)
           .replace("/*__CHAPTERS__*/", json.dumps(chapters, ensure_ascii=False)))
open(OUT, "w", encoding="utf-8").write(html)

# index.html = نقطه‌ی ورود GitHub Pages (همان فایل، بدون تغییر محتوا)
INDEX_HEAD = ('<!-- GitHub Pages entry point — '
              'generated copy of gallery.html by build/build.py -->\n')
open(INDEX, "w", encoding="utf-8").write(INDEX_HEAD + html)

print(f"{len(items)} items -> {OUT}  {os.path.getsize(OUT)/1024/1024:.2f} MB")
print(f"index -> {INDEX}  {os.path.getsize(INDEX)/1024/1024:.2f} MB")
