// node --test test_akis.js
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

test('Yeniden bağlanınca eski olaylar ve geç gelen sohbet yanıtı metni bozmaz', async () => {
  const kaynak = fs.readFileSync(path.join(__dirname, 'pencere/web/pencere.js'), 'utf8');
  const oge = { tur: 'metin', metin: 'Merhaba 👋' };
  const d = { no: 7, sohbet: { olayNo: 10 } };
  const ortam = vm.createContext({
    d, canli: () => ({ ogeler: [oge] }), canliCiz() {},
    iste: async () => ({ olayNo: 10 })
  });
  vm.runInContext(kaynak.slice(kaynak.indexOf('async function tazele()'), kaynak.indexOf('async function gonder(')) +
    kaynak.slice(kaynak.indexOf('async function olay('), kaynak.indexOf('async function dinle(')), ortam);
  const parca = { tur: 'metin', sohbet: 7, sira: 0, olayNo: 11, bas: 9, metin: ' dünya' };
  await ortam.olay({ ...parca, olayNo: 9, metin: 'eski' });
  await ortam.olay(parca);
  await ortam.olay(parca);
  await ortam.tazele();
  assert.equal(d.sohbet.olayNo, 11);
  assert.equal(oge.metin, 'Merhaba 👋 dünya');
});

// Sayfayı başlatmadan gerçek olay işleyicilerini küçük bir DOM ile çalıştır.
function sayfa() {
  const kaynak = fs.readFileSync(path.join(__dirname, 'pencere/web/pencere.js'), 'utf8');
  const alanlar = {};
  const oge = () => ({
    style: {}, value: '', alt: [], setAttribute() {}, removeAttribute() {}, focus() {},
    addEventListener(ad, f) { this[ad] = f; },
    querySelector() { return null; }, append(...a) { this.alt.push(...a); }, replaceChildren(...a) { this.alt = a; }
  });
  const el = id => alanlar[id] ||= oge();
  const siniflar = new Set();
  const classList = {
    add: ad => siniflar.add(ad), remove: ad => siniflar.delete(ad),
    toggle(ad) { if (siniflar.delete(ad)) return false; siniflar.add(ad); return true; }
  };
  const document = { body: { classList }, createElement: oge, createElementNS: oge, getElementById: el, addEventListener(ad, f) { this[ad] = f; } };
  const ctx = vm.createContext({ document, location: { hash: '#test' }, history: { replaceState() {} },
    sessionStorage: { setItem() {} }, crypto: require('node:crypto').webcrypto });
  vm.runInContext(kaynak.slice(0, kaynak.lastIndexOf('(async () => {\n  try {')), ctx);
  const d = vm.runInContext('d', ctx);
  d.asistanlar = ['a', 'b', 'c'].map(ad => ({ ad, baslik: ad, kurulu: true }));
  Object.assign(d, { ajan: 'b', modlar: [], yol: 'proje', no: 1, ayar: { asistan: {} },
    sohbet: { turlar: [{ ajan: 'a', mesaj: 'ilk', ogeler: [], durum: 'Hata · a kotası doldu' }] } });
  return { ctx, el, d };
}

const yazi = e => typeof e === 'string' ? e : (e?.alt || []).map(yazi).join(' ');

test('Kota, kurtarma, görüntü uyarısı ve devir geçmişi', () => {
  const { ctx, el, d } = sayfa();
  d.kotalar.c = [{ kullanilan: 100 }];
  d.sohbet.turlar[0].kurtarma = 'yerel yanıt';
  ctx.govdeCiz();
  assert.match(yazi(el('icerik')), /b ile devam et/);
  assert.doesNotMatch(yazi(el('icerik')), /c ile devam et/);
  assert.match(yazi(el('icerik')), /Kaydedilemeyen yanıtı kopyala/);
  d.sohbet.turlar[0].ogeler.push({ tur: 'resim' });
  ctx.yazmaCiz();
  assert.match(el('bilgi').textContent, /1 ekran görüntüsü/);
  d.sohbet.turlar[0].ogeler = [];
  d.sohbet.turlar.push({ ajan: 'b', mesaj: 'devral', ogeler: [], durum: 'tamam' });
  ctx.govdeCiz();
  assert.match(yazi(el('icerik')), /a → b/);
});

test('Toplu silme yalnızca boşta olan sohbetleri sayar', async () => {
  const { ctx, el, d } = sayfa();
  d.sohbetler = [{ no: 1, yol: 'p' }, { no: 2, yol: 'p' }, { no: 3, yol: 'q', calisan: 'b' }];
  ctx.iste = async () => d;
  let soru;
  ctx.confirm = s => { soru = s; return false; };
  ctx.ayarlarCiz();
  await el('icerik').alt.at(-1).alt.at(-1).alt[0].click();
  assert.match(soru, /1 projeden 2 sohbet/);
});

test('Kopan gönderim aynı kimlikle yeniden denenir', async () => {
  const { ctx, el } = sayfa();
  const denemeler = [];
  ctx.iste = async (is, v) => {
    if (is === 'gonder') { denemeler.push(v.istek); throw Error('kesildi'); }
  };
  el('mesaj').value = 'deneme';
  ctx.taslakSakla();
  for (let i = 0; i < 2; i++) await assert.rejects(ctx.gonder('deneme'), /kesildi/);
  assert.ok(denemeler[0]);
  assert.equal(denemeler[0], denemeler[1]);
});

test('Son kota, yenilenme zamanı ve süresi', () => {
  const { ctx } = sayfa();
  const k = { ad: 'Haftalık', kullanilan: 40, okundu: 100, yenilenme: 100 + 3660 };
  const metin = ctx.kotaMetni([k], 100000);
  assert.match(metin, /kalan %60/);
  assert.match(metin, /1 sa 1 dk sonra/);
  assert.match(metin, /Son bilgi/);
  assert.match(ctx.kotaMetni([k], 4000000), /yeni veri bekleniyor/);
});

test('Model araması ve Türkçe harfler', () => {
  const { ctx } = sayfa();
  const m = [{ ad: 'model-3.1', baslik: 'Işık' }];
  for (const soru of ['model31', '3.1', 'İŞİK', 'IŞIK', 'ışık', 'işik']) assert.equal(ctx.modelAra(m, soru).length, 1);
  assert.equal(ctx.modelAra(m, 'başka').length, 0);
});

test('Proje kısayolu, son sohbet ve farklı klasörler', () => {
  const { d, el, ctx } = sayfa();
  d.projeler = ['c:/bir/app', 'c:/iki/app'].map(yol => ({ yol, ad: 'app' }));
  d.sohbetler = [{ yol: d.projeler[0].yol, baslik: 'son çalışma' }];
  assert.equal(ctx.projeEtiketi(d.projeler[0]), 'app · bir/app');
  el('proje-menu').hidden = true;
  el('proje').click = el('proje').onclick;
  el('mobil-proje').onclick({ stopPropagation() {} });
  assert.match(yazi(el('proje-menu')), /son çalışma/);
  d.bekleyen = { projeler: [{ ...d.projeler[0], satirlar: [] }], isler: [
    { kart: 'deneme', yol: d.projeler[0].yol, baslik: 'iş', ajan: 'a' }] };
  assert.match(yazi(ctx.bekleyenCiz().at(-1)), /Devral · deneme/);
});

test('Odak, başlangıç örnekleri ve okuma konumu', () => {
  const { ctx, el, d } = sayfa();
  el('odak').onclick();
  assert.equal(el('odak').textContent, 'Listeyi göster');
  el('odak').onclick();
  assert.equal(el('odak').textContent, 'Odak');
  d.no = null; d.sohbet = null; d.projeler = [{ yol: d.yol, ad: 'örnek' }];
  ctx.govdeCiz();
  assert.match(yazi(el('icerik')), /Projenin yapısını/);
  Object.assign(el('govde'), { scrollTop: 480, scrollHeight: 1000, clientHeight: 500 });
  assert.equal(vm.runInContext('altta()', ctx), false);
  const css = fs.readFileSync(path.join(__dirname, 'pencere/web/pencere.css'), 'utf8');
  assert.match(css, /prefers-reduced-motion: no-preference\)\s*\{\s*\.calisiyor \{ animation:/);
});

test('Markdown kod ve farkları korur, uzun yanıt için özet isteği sunulur', () => {
  const { ctx, el, d } = sayfa();
  const t = d.sohbet.turlar[0];
  t.durum = 'tamam'; d.ajan = t.ajan;
  t.ogeler = [{ tur: 'metin', metin: 'örnek '.repeat(150) }];
  ctx.govdeCiz();
  assert.match(yazi(el('icerik')), /Kısaca/);
  const o = { tur: 'izin', izin: 'dosya', disarida: true, karar: 'bekliyor', baslik: '../a', fark: [[1, '+', 'yeni']] };
  assert.match(yazi(ctx.izinKarti(o)), /Proje dışında/);
  t.ogeler.push(o, { tur: 'metin', metin: '~~~js\\n1\\n~~~' });
  const md = ctx.sohbetMetni(d.sohbet);
  assert.match(md, /~~~diff\n\+yeni/);
  assert.match(md, /~~~js/);
});

test('Alıntı taslağı korur ve her satırı işaretler', () => {
  const { ctx, el } = sayfa();
  ctx.iste = async () => ({});
  ctx.window = { getSelection: () => ({
    anchorNode: { parentElement: { closest: () => ({ contains: () => true }) } },
    toString: () => 'bir\niki'
  }) };
  el('mesaj').value = 'taslak';
  ctx.document.selectionchange();
  assert.equal(el('alinti').hidden, false);
  el('alinti').onclick();
  assert.equal(el('mesaj').value, 'taslak\n\n> bir\n> iki\n\n');
});

test('Model listesini yenilerken sohbet değişmez', async () => {
  const { ctx, el, d } = sayfa();
  d.ekran = 'ayarlar';
  d.durumlar = d.asistanlar.map(a => ({ ad: a.ad, kurulu: true, eforlar: [] }));
  let n = 0;
  ctx.iste = async () => ({ modeller: [{ ad: 'x', baslik: 'Seçenek ' + ++n }] });
  ctx.ayarlarCiz();
  const bul = (e, metin) => e?.click && yazi(e) === metin ? e : e?.alt?.map(x => bul(x, metin)).find(Boolean);
  for (const ad of ['Modelleri göster', 'Modelleri yenile']) {
    const b = bul(el('icerik'), ad);
    await b.click({ target: b });
  }
  assert.match(yazi(el('icerik')), /Seçenek 2/);
  assert.equal(d.no, 1);
});

test('Düşük kota eşiği ve eşik sonrası davranış', async () => {
  const { ctx, el, d } = sayfa();
  d.ayar.kota = { b: { esik: 30, davranis: 'oner' } };
  d.kotalar.b = [{ ad: 'Günlük', kullanilan: 75 }];
  ctx.yazmaCiz();
  assert.match(el('bilgi').textContent, /Düşük kota \(eşik %30 · Göndermeden önce sorulur\)/);
  d.ayar.kota.b.esik = 0;
  ctx.yazmaCiz();
  assert.doesNotMatch(el('bilgi').textContent, /Düşük kota/);

  const gidenler = [];
  ctx.iste = async (is, v) => {
    if (is === 'gonder') {
      gidenler.push(v);
      if (!v.kota_onay) return { sor: { tur: 'kota', metin: 'Kota düşük', secenekler: [['devam', 'Yine de gönder']] } };
      return { no: 1 };
    }
    return is === 'sohbet' ? { ...d.sohbet, no: 1, ajan: 'b', mod: 'sor', yol: 'proje', olayNo: 1, kota: [] } : { sohbetler: [] };
  };
  el('soru').querySelector = () => ({ focus() {} });
  await ctx.gonder('devam et');
  assert.equal(el('soru').hidden, false);
  const dugme = el('soru').alt[1].alt[0];
  await dugme.click();
  assert.equal(gidenler.length, 2);
  assert.equal(gidenler[1].kota_onay, true);
});

test('Tur bilgisi, atlama çubuğu, son hata ekleme ve görünüm tercihleri', () => {
  const { ctx, el, d } = sayfa();
  const attrs = {};
  ctx.document.documentElement = { setAttribute(k, v) { attrs[k] = v; } };
  d.ayar.gorunum = { yazi: 'buyuk', satir: 'rahat', karsitlik: true };
  ctx.gorunumUygula();
  assert.deepEqual(attrs, { 'data-yazi': 'buyuk', 'data-satir': 'rahat', 'data-karsitlik': '1' });

  d.sohbet.turlar = [
    { ajan: 'a', mesaj: 'ilk', model: 'm1', sure: 2.4, durum: 'Hata · derleme hatası', ogeler: [{ tur: 'izin', izin: 'komut', karar: 'evet', baslik: 'test' }, { tur: 'degisen', sayi: 1, dosyalar: ['a.py'] }] }
  ];
  d.satir = { no: 1, test_ozeti: { basarili: { komut: 'pytest', sure: 1.2 }, basarisiz: { komut: 'pytest x', sure: 0.5, cikti: 'FAIL: x', zaman: 9 } }, son_hata: { komut: 'pytest x', sure: 0.5, cikti: 'FAIL: x', zaman: 9 } };
  ctx.govdeCiz();
  const metin = yazi(el('icerik'));
  assert.match(metin, /Onaylar \(1\)/);
  assert.match(metin, /Hatalar \(1\)/);
  assert.match(metin, /Farklar \(1\)/);
  assert.match(metin, /Tur #1 · m1 · 2\.4 sn/);
  assert.match(el('alt').textContent, /✓ pytest \(1\.2 sn\)/);
  assert.equal(el('hata-ozeti').hidden, false);
  el('hata-ozeti').alt[2].alt[0].click();
  assert.match(el('mesaj').value, /FAIL: x/);
});

test('Sır maskeleme, komut rozeti, ikili dosya ve silme grupları', () => {
  const { ctx } = sayfa();
  const m = ctx.sirMaskele('Authorization: Bearer secret_token_value_123456');
  assert.equal(m.sayi, 1);
  assert.match(m.metin, /\[GİZLİ-TOKEN\]/);
  const komutKart = ctx.izinKarti({ izin: 'komut', karar: 'bekliyor', baslik: 'rm -rf x', etki: { rozet: 'Yıkıcı', aciklama: 'Siler', risk: 'yuksek' } });
  assert.match(yazi(komutKart), /\[Yıkıcı\] Siler/);
  const ikiliKart = ctx.izinKarti({ izin: 'dosya', karar: 'bekliyor', baslik: 'a.png', ikili: { ikili: true, boyut_metin: '2.0 KB', tur: 'image/png' } });
  assert.match(yazi(ikiliKart), /İkili dosya · 2\.0 KB · image\/png/);
  const deg = ctx.degisenKarti({ sayi: 2, dosyalar: ['src/a.js', 'src/b.js'], silinen_gruplar: [{ klasor: 'src', sayi: 2, dosyalar: ['a.js', 'b.js'] }] }, { no: 1, ajan: 'a' }, false);
  assert.match(yazi(deg), /Silinenler: src\/ \(2\): a\.js, b\.js/);
});

test('Model kota gruplama ve kaldırılan model uyarısı', () => {
  const { ctx } = sayfa();
  const gruplar = ctx.modelKotaGrupla([{ ad: 'claude-opus-4', baslik: 'Opus' }, { ad: 'gemini-2.5', baslik: 'Gemini' }]);
  assert.equal(gruplar.length, 2);
  assert.equal(gruplar[0].grup, 'Opus kotası');
});

test('Yüksek Batch 2: çeviri, ek dosya sınırı, görsel kırpma, boşluksuz fark ve 10k mesaj dilimi', () => {
  const { ctx, el, d } = sayfa();
  d.ayar.dil = 'en';
  assert.equal(ctx.t('ayarlar'), 'Settings');
  const ekler = ctx.ekDosyaDogrula([{ name: 'a.txt', size: 512 }, { name: 'dev.zip', size: 12 * 1024 * 1024 }]);
  assert.equal(ekler[0].asildi, false);
  assert.equal(ekler[1].asildi, true);
  assert.deepEqual({ ...ctx.gorselKirpKutu(100, 100, { x: -5, y: 10, genislik: 200, yukseklik: 40 }) }, { x: 0, y: 10, genislik: 100, yukseklik: 40 });
  const fg = ctx.farkGoster({ fark: [[1, '+', '   '], [2, '+', 'kod']] }, { boslukGizle: true });
  assert.equal(fg.alt.length, 1);

  // Y92: 10.000 mesajda yalnızca görünür dilim çizilir
  d.sohbet.turlar = Array.from({ length: 10000 }, (_, i) => ({ ajan: 'a', mesaj: 'm' + i, ogeler: [], durum: 'tamam' }));
  ctx.govdeCiz();
  assert.match(yazi(el('icerik')), /Önceki 9920 mesajı göster/);
});

test('Tema geçişi ve kod bloğu kopyalama düğmesi', () => {
  const { ctx, el } = sayfa();
  const attrs = {}, store = {};
  ctx.localStorage = { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = String(v); } };
  ctx.document.documentElement = {
    setAttribute(k, v) { attrs[k] = v; },
    removeAttribute(k) { delete attrs[k]; }
  };
  let sonEtiket = '';
  el('tema').setAttribute = (k, v) => { if (k === 'aria-label') sonEtiket = v; };
  ctx.temaUygula('koyu');
  assert.equal(attrs['data-tema'], 'koyu');
  assert.equal(sonEtiket, 'Tema: Koyu');
  ctx.temaUygula('acik');
  assert.equal(attrs['data-tema'], 'acik');
  assert.equal(sonEtiket, 'Tema: Açık');
  ctx.temaUygula('sistem');
  assert.equal('data-tema' in attrs, false);
  assert.equal(sonEtiket, 'Tema: Sistem');
  const kodBlok = ctx.bicimle('```js\nconsole.log(1);\n```');
  assert.match(yazi(kodBlok), /Kopyala/);
  assert.match(yazi(kodBlok), /console\.log\(1\)/);
});
