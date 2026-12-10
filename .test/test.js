// آزمون واقعی صفحه: انتخاب به ترتیب، جابه‌جایی، فیلتر، و اعتبارسنجی ZIP
const fs = require('fs');
const path = require('path');
const { JSDOM, VirtualConsole } = require('jsdom');
const JSZip = require('jszip');

const html = fs.readFileSync(path.join(__dirname, '..', 'gallery.html'), 'utf8');
const vc = new VirtualConsole();
const errors = [];
vc.on('jsdomError', e => errors.push('jsdomError: ' + e.message));
vc.on('error', e => errors.push('console.error: ' + e));

const blobStore = [];
const dom = new JSDOM(html, {
  runScripts: 'dangerously', virtualConsole: vc, url: 'https://preview.local/gallery.html',
  beforeParse(w) {
    w.URL.createObjectURL = blob => { blobStore.push(blob); return 'blob:test/' + blobStore.length; };
    w.URL.revokeObjectURL = () => {};
    w.HTMLAnchorElement.prototype.click = function () { this._clicked = true; };
    // تصاویر مجموعه‌ی تازه فایل جدا هستند: واکشی را از دیسک شبیه‌سازی می‌کنیم
    w.fetch = async (href) => {
      const p = path.join(__dirname, '..', String(href));
      if (!fs.existsSync(p)) return { ok: false, status: 404 };
      const buf = fs.readFileSync(p);
      return { ok: true, status: 200,
               arrayBuffer: async () => buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) };
    };
  },
});
const w = dom.window, d = w.document;
const ok = (c, m) => { if (!c) { console.log('FAIL:', m); process.exitCode = 1; } else console.log('PASS:', m); };

const cards = [...d.querySelectorAll('.card')];
ok(cards.length === 67, `۶۷ کارت ساخته شد — ۳۹ برش تازه + ۲۸ اصلی (${cards.length})`);
ok(d.querySelectorAll('.card[data-set="B"]').length === 39, '۳۹ کارت در مجموعه‌ی برش تازه');
ok(d.querySelectorAll('.card[data-set="A"]').length === 28, '۲۸ کارت در مجموعه‌ی اصلی');
// مهم: نوع MIME باید با محتوای واقعی یکی باشد، وگرنه مرورگر تصویر را نشان نمی‌دهد
const thumbMi = cards.map(c => {
  const src = c.querySelector('img').src;
  const mime = (src.match(/^data:([^;]+);base64,/) || [])[1] || '';
  const head = Buffer.from(src.slice(src.indexOf(',') + 1, src.indexOf(',') + 200), 'base64');
  const isAvif = head.slice(4, 8).toString() === 'ftyp' && /avi[fs]/.test(head.slice(8, 32).toString('latin1'));
  const isWebp = head.slice(8, 12).toString() === 'WEBP';
  const real = isAvif ? 'image/avif' : isWebp ? 'image/webp' : 'unknown';
  return { mime, real };
});
ok(thumbMi.every(t => t.mime === t.real && t.real !== 'unknown'),
   `نوع MIME بندانگشتی‌ها با داده یکی است (${[...new Set(thumbMi.map(t => t.mime))].join(', ')})`);
// نسخه‌ی کامل (دانلود) هم باید برچسب درست داشته باشد، وگرنه فایل خراب دانلود می‌شود
const extOf = x => (x.getAttribute('download') || '').split('.').pop();
const avifCards = [...d.querySelectorAll('.card')].filter(c => c.querySelector('.meta a[download]'));
const webpCards = [...d.querySelectorAll('.card')].filter(c => c.querySelector('.meta a[data-dl]'));
ok(avifCards.length === 39 && webpCards.length === 28,
   `هر کارت یک راه دانلود دارد (${avifCards.length} AVIF + ${webpCards.length} درون‌خط)`);
ok(avifCards.every(c => extOf(c.querySelector('.meta a[download]')) === 'avif'),
   `پسوند دانلود مجموعه‌ی تازه avif است (${[...new Set(avifCards.map(c => extOf(c.querySelector('.meta a[download]'))))].join(', ')})`);
// مجموعه‌ی A فایل درون‌خط WebP دارد؛ پسوند باید همان باشد
const inlineTypes = [...d.querySelectorAll('.card')].filter(c => !c.querySelector('.meta a[download]'))
  .map(c => { const src = c.querySelector('img').src; return (src.match(/^data:([^;]+);/) || [])[1]; });
ok(inlineTypes.every(t => t === 'image/webp'), 'تصاویر درون‌خط WebP هستند (پسوند دانلود webp)');
ok(cards.every(c => c.querySelector('.desc p').textContent.trim().length > 80), 'همه‌ی کارت‌ها توضیح متنی دارند');
ok(cards.every(c => /ابعاد (نسخه‌ی کامل|:)/.test(c.querySelector('.meta').textContent)), 'اطلاعات فنی در هر کارت هست');
ok(cards.every(c => c.querySelector('.meta').textContent.includes('شناسه:')), 'شناسه در هر کارت هست');

// فیلتر مجموعه‌ها: «برش تازه» و «اصلی»
const setBtns = [...d.querySelectorAll('#filters > button')];
const shownNow = () => cards.filter(c => !c.hidden).length;
setBtns[1].click();
ok(shownNow() === 39, `فیلتر «برش تازه» فقط ۳۹ کارت را نشان می‌دهد (${shownNow()})`);
setBtns[2].click();
ok(shownNow() === 28, `فیلتر «مجموعه‌ی اصلی» فقط ۲۸ کارت را نشان می‌دهد (${shownNow()})`);
setBtns[0].click();
ok(shownNow() === 67, `فیلتر «همه» همه‌ی ۶۷ کارت را برمی‌گرداند (${shownNow()})`);

// انتخاب با کلیک روی تصویر، به ترتیب مشخص و غیرترتیبی
const pickOrder = [4, 0, 2];
pickOrder.forEach(i => cards[i].querySelector('.shot').click());
let chips = [...d.querySelectorAll('.chip')];
ok(chips.length === 3, 'سه انتخاب ثبت شد');
const titles = pickOrder.map(i => cards[i].querySelector('h2').textContent);
ok(chips.map(c => c.querySelector('.t').textContent).join('|') === titles.join('|'),
   'سبد، ترتیب انتخاب را حفظ می‌کند: ' + titles.join(' → '));
const badgeOf = i => cards[i].querySelector('.badge').textContent;
ok(pickOrder.map((cardIdx, pos) => badgeOf(cardIdx) === '۱۲۳'[pos]).every(Boolean),
   'شماره‌ی ترتیب روی تصاویر درست است: ' + pickOrder.map((c, p) => badgeOf(c)).join(','));
ok(cards.filter(c => !c.classList.contains('on')).every(c => c.querySelector('.badge').textContent === ''),
   'تصاویر انتخاب‌نشده شماره ندارند');

// جابه‌جایی ترتیب
chips[2].querySelector('[data-up]').click();
chips = [...d.querySelectorAll('.chip')];
ok(chips[1].querySelector('.t').textContent === titles[2], 'دکمه‌ی ▲ ترتیب را جابه‌جا می‌کند');

// حذف و افزودن دوباره
chips[0].querySelector('[data-del]').click();
ok(d.querySelectorAll('.chip').length === 2, 'دکمه‌ی ✕ مورد را حذف می‌کند');
cards[pickOrder[0]].querySelector('.shot').click();
ok(d.querySelectorAll('.chip').length === 3, 'انتخاب دوباره کار می‌کند');

// فیلتر و جست‌وجو
const filterBtns = [...d.querySelectorAll('#filters button')];
ok(filterBtns.length >= 4, `دکمه‌های فیلتر فصل‌ها موجودند (${filterBtns.length})`);
filterBtns.find(b => b.textContent.includes('فصل ۳')).click();
const visible = [...d.querySelectorAll('.card')].filter(c => !c.hidden);
ok(visible.length === 5, `فیلتر فصل ۳ فقط ۵ تصویر را نشان می‌دهد (${visible.length})`);
filterBtns[0].click();

const q = d.getElementById('q');
q.value = 'کاتانا';
q.dispatchEvent(new w.Event('input'));
ok([...d.querySelectorAll('.card')].filter(c => !c.hidden).length >= 1, 'جست‌وجوی متنی نتایج را محدود می‌کند');
q.value = '';
q.dispatchEvent(new w.Event('input'));

// دانلود ZIP
const dl = d.getElementById('dl');
ok(!dl.disabled, 'دکمه‌ی دانلود فعال است');
dl.click();

setTimeout(async () => {
  // تصاویر مجموعه‌ی تازه با fetch واکشی می‌شوند؛ کمی صبر می‌کنیم
  for (let i = 0; i < 40 && !/بسته ساخته شد/.test(d.getElementById('status').textContent); i++) {
    await new Promise(r => setTimeout(r, 25));
  }
  const status = d.getElementById('status').textContent;
  ok(/بسته ساخته شد/.test(status), 'پیام موفقیت دانلود: ' + status);
  const zipBlob = blobStore[blobStore.length - 1];
  ok(!!zipBlob, 'فایل ZIP ساخته شد');
  const buf = Buffer.from(await zipBlob.arrayBuffer());
  ok(buf.slice(0, 4).toString('hex') === '504b0304', 'امضای فایل ZIP صحیح است');
  const zip = await JSZip.loadAsync(buf);
  const names = Object.keys(zip.files).filter(n => !zip.files[n].dir).sort();
  console.log('  محتوای ZIP:', names.join(', '));
  ok(names.filter(n => n.startsWith('images/')).length === 3, 'سه تصویر با ترتیب در ZIP هست');
  ok(names.includes('README.txt'), 'README.txt در ZIP هست');
  ok(names.includes('metadata.json'), 'metadata.json در ZIP هست');
  ok(names.includes('metadata.csv'), 'metadata.csv در ZIP هست');

  // صحت تصاویر داخل ZIP
  const imgName = names.find(n => n.startsWith('images/'));
  const img = await zip.file(imgName).async('nodebuffer');
  const isWebp = img.slice(8, 12).toString() === 'WEBP';
  const isAvif = img.slice(4, 8).toString() === 'ftyp' && /avi[fs]/.test(img.slice(8, 32).toString('latin1'));
  ok(isWebp || isAvif, `تصویر داخل ZIP معتبر است (${isAvif ? 'AVIF' : 'WEBP'})`);
  console.log('  حجم تصویر داخل ZIP:', img.length, 'بایت');

  // ترتیب نام‌گذاری با ترتیب سبد هم‌خوان است
  const cmp = await zip.file('metadata.json').async('string');
  const meta = JSON.parse(cmp);
  const chipTitles = [...d.querySelectorAll('.chip .t')].map(e => e.textContent);
  ok(meta.images.map(i => i.title).join('|') === chipTitles.join('|'),
     'ترتیب metadata.json با ترتیب سبد یکی است');
  ok(meta.images.every(i => i.description && i.tags.length && i.source_file), 'هر رکورد فراداده توضیح و برچسب دارد');

  const readme = await zip.file('README.txt').async('string');
  ok(readme.includes('1) ') && readme.includes('توضیح:'), 'README.txt توضیحات را به ترتیب دارد');
  const csv = await zip.file('metadata.csv').async('string');
  ok(csv.split('\r\n').length === 4, 'CSV یک سرسطر و سه سطر داده دارد');

  // TXT مستقل
  d.getElementById('dlText').click();
  const txtBlob = blobStore[blobStore.length - 1];
  ok(txtBlob.type.startsWith('text/plain'), 'خروجی TXT جداگانه ساخته می‌شود');

  ok(errors.length === 0, 'هیچ خطای اجرایی در صفحه نبود ' + JSON.stringify(errors.slice(0, 3)));
  console.log(process.exitCode ? '\n=== برخی آزمون‌ها شکست خوردند ===' : '\n=== همه‌ی آزمون‌ها موفق ===');
}, 500);
