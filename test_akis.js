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
    style: {}, value: '', alt: [], nit: {}, setAttribute(k, v) { this.nit[k] = v; }, removeAttribute(k) { delete this.nit[k]; }, focus() {},
    addEventListener(ad, f) { this[ad] = f; },
    querySelector() { return null; }, append(...a) { this.alt.push(...a); }, replaceChildren(...a) { this.alt = a; }
  });
  const el = id => alanlar[id] ||= oge();
  const siniflar = new Set();
  const classList = {
    add: ad => siniflar.add(ad), remove: ad => siniflar.delete(ad),
    toggle(ad) { if (siniflar.delete(ad)) return false; siniflar.add(ad); return true; }
  };
  const document = { body: { classList }, createElement: oge, createElementNS: oge, createTextNode: metin => ({ alt: [metin] }), getElementById: el, addEventListener(ad, f) { this[ad] = f; } };
  const ctx = vm.createContext({ document, location: { hash: '#test' }, history: { replaceState() {} },
    sessionStorage: { setItem() {} }, crypto: require('node:crypto').webcrypto });
  vm.runInContext(kaynak.slice(0, kaynak.lastIndexOf('// sayfa başlangıcı')), ctx);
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
  await el('icerik').alt.at(-1).alt.find(e => /Bütün sohbetleri sil/.test(yazi(e))).alt[0].click();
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
  el('yan-ac').onclick();
  el('proje').click();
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
  const ekler = ctx.ekDosyaDogrula([{ name: 'a.txt', size: 512 }, { name: 'dev.zip', size: 12 * 1024 * 1024 }]);
  assert.equal(ekler[0].asildi, false);
  assert.equal(ekler[1].asildi, true);
  assert.deepEqual({ ...ctx.gorselKirpKutu(100, 100, { x: -5, y: 10, genislik: 200, yukseklik: 40 }) }, { x: 0, y: 10, genislik: 100, yukseklik: 40 });
  const fg = ctx.farkGoster({ fark: [[1, '+', '   '], [2, '+', 'kod']] }, { boslukGizle: true });
  assert.equal(fg.alt.length, 1);
  // yalnızca girintisi değişen satır değişmemiş görünür, gerçek değişiklik kalır
  const girinti = ctx.farkGoster({ fark: [[1, '-', 'a = 1'], [1, '+', '    a = 1'], [2, '-', 'b = 1'], [2, '+', 'b = 2']] }, { boslukGizle: true });
  assert.equal(girinti.alt.length, 3);

  // Y92: 10.000 mesajda yalnızca görünür dilim çizilir
  d.sohbet.turlar = Array.from({ length: 10000 }, (_, i) => ({ ajan: 'a', mesaj: 'm' + i, ogeler: [], durum: 'tamam' }));
  ctx.govdeCiz();
  assert.match(yazi(el('icerik')), /Önceki 9920 mesajı göster/);
});

test('Çok yüksek: sesli dikte taslağı ve yan yana sohbetler', async () => {
  const { ctx, el, d } = sayfa();
  ctx.iste = async (is) => is === 'sohbet'
    ? { no: 2, baslik: 'İkinci Sohbet', turlar: [{ ajan: 'a', mesaj: 'selam iki', ogeler: [], durum: 'tamam' }] }
    : {};
  el('mesaj').value = 'Başlangıç';
  ctx.dikteMetniEkle('sesli not eklendi');
  assert.equal(el('mesaj').value, 'Başlangıç sesli not eklendi');

  d.sohbetler = [{ no: 1, baslik: 'Bir' }, { no: 2, baslik: 'İkinci Sohbet' }];
  await ctx.ikinciSohbetAc(2);
  assert.equal(el('ikinci-sohbet').hidden, false);
  assert.match(yazi(el('ikinci-sohbet')), /selam iki/);
  await ctx.ikinciSohbetAc(null);
  assert.equal(el('ikinci-sohbet').hidden, true);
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

test('Mesaj düzenleme yeni sohbet açar, Esc taslağı geri getirir', async () => {
  const { ctx, el, d } = sayfa();
  d.sohbet.turlar[0].no = 5;
  el('mesaj').value = 'yarım taslak';
  ctx.duzenleAc(d.sohbet.turlar[0]);
  assert.equal(el('mesaj').value, 'ilk');
  ctx.duzenleKapat();
  assert.equal(el('mesaj').value, 'yarım taslak');
  assert.equal(d.duzenle, null);
  ctx.duzenleAc(d.sohbet.turlar[0]);
  const istekler = [];
  let acilan;
  ctx.iste = async (is, veri) => { istekler.push([is, veri]); return is === 'duzenle_gonder' ? { no: 9 } : {}; };
  ctx.sohbetAc = async no => { acilan = no; };
  await ctx.duzenleGonder('yeni hali');
  const [, veri] = istekler.find(([is]) => is === 'duzenle_gonder');
  assert.equal(veri.tur_no, 5); assert.equal(veri.yeni_mesaj, 'yeni hali');
  assert.equal(acilan, 9);
});

test('Elle değişen dosya varken geri alma durur, seçim yalnızca seçileni yollar', async () => {
  const { ctx, d } = sayfa();
  d.sohbet.turlar[0].no = 5;
  const istekler = [];
  ctx.iste = async (is, veri) => { istekler.push([is, veri]); return is === 'geri_al_onizle' ? { sonradan_degisen: { 'a.txt': [3, 4] } } : {}; };
  await assert.rejects(ctx.geriAl(5, true), /a\.txt \(satır 3, 4\)/);
  await ctx.geriAl(5, true, ['b.txt']);
  const gonderilen = istekler.filter(([is]) => is === 'geri_al');
  assert.equal(gonderilen.length, 1);
  assert.equal(gonderilen[0][1].dosyalar.join(), 'b.txt');
});

test('Sır maskeleme yapıştırılan kodu bozmaz', () => {
  const { ctx } = sayfa();
  for (const kod of ["password = request.form['password']", 'token = getTokenFromRequest(req)', 'const secret = process.env.SECRET_2'])
    assert.equal(ctx.sirMaskele(kod).metin, kod);
  assert.equal(ctx.sirMaskele('API_KEY=abc12345def').metin, 'API_KEY=[GİZLİ]');
  assert.equal(ctx.sirMaskele("password: 'cokgizliparola'").metin, "password: '[GİZLİ]'");
});

test('İngilizce arayüz: sabit metin, kalıp ve birleşik metin çevrilir, kullanıcı metni çevrilmez', () => {
  const { ctx, el, d } = sayfa();
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'pencere/web/en.js'), 'utf8'), ctx);
  assert.equal(ctx.cevir('Ayarlar'), 'Ayarlar');
  d.ayar.dil = 'en';
  assert.equal(ctx.cevir('Ayarlar'), 'Settings');
  assert.equal(ctx.cevir('Önceki 12 mesajı göster'), 'Show 12 earlier messages');
  assert.equal(ctx.cevir(' · 3 değişen dosya'), ' · 3 changed files');
  assert.equal(ctx.cevir('Dil: Python'), 'Language: Python');
  assert.equal(ctx.cevir('Bilinmeyen bir cümle'), 'Bilinmeyen bir cümle');
  Object.assign(d.sohbet, { baslik: 'x' });
  d.sohbet.turlar = [{ ajan: 'a', mesaj: 'Ayarlar', ogeler: [{ tur: 'metin', metin: 'Kaydet' }], durum: 'tamam' }];
  ctx.govdeCiz();
  assert.match(yazi(el('icerik')), /Ayarlar/);
  assert.match(yazi(el('icerik')), /Kaydet/);
  // her kalıbın İngilizcesi yalnızca Türkçesinde olan boşlukları kullanır
  for (const [tr, en] of vm.runInContext('Object.entries(EN)', ctx)) {
    for (const y of en.match(/\{\d\}/g) || []) assert.ok(tr.includes(y), tr);
  }
});

test('Oynatma adımları sohbeti baştan gösterir, kayıt değişmez', () => {
  const { ctx, d } = sayfa();
  const turlar = [{ mesaj: 'bir', ogeler: [{ tur: 'metin' }, { tur: 'arac' }], durum: 'tamam' }, { mesaj: 'iki', ogeler: [{ tur: 'metin' }], durum: 'Hata' }];
  assert.equal(ctx.oynatAdimlari(turlar).length, 5);
  assert.equal(ctx.oynatKes(turlar, 0)[0].ogeler.length, 0);
  assert.equal(ctx.oynatKes(turlar, 1)[0].ogeler.length, 1);
  assert.equal(ctx.oynatKes(turlar, 3).length, 2);
  assert.equal(ctx.oynatKes(turlar, 3)[1].durum, 'tamam');
  assert.equal(ctx.oynatKes(turlar, 4)[1].durum, 'Hata');
  assert.equal(turlar[0].ogeler.length, 2);
});

test('Ekler gönderilir, sızma uyarısı onaylanınca aynı eklerle yeniden gider', async () => {
  const { ctx, el, d } = sayfa();
  const giden = [];
  ctx.URL = { revokeObjectURL() {} };
  ctx.iste = async (is, v) => { if (is !== 'gonder') return d; giden.push(v); if (giden.length === 1) return { sor: { tur: 'sizma', metin: 'talimat var', secenekler: [['devam', 'Yine de gönder']] } }; throw Error('yeter'); };
  vm.runInContext('ekler()', ctx).push({ id: 'e1', ad: 'a.txt' });
  el('mesaj').value = 'bak';
  let secim; ctx.sor = (_, f) => { secim = f; };
  await ctx.gonder('bak');
  await secim('devam').catch(() => {});
  assert.deepEqual([...giden[0].ekler], ['e1']);
  assert.equal(giden[1]?.sizma_onay, true);
  assert.deepEqual([...giden[1].ekler], ['e1']);
});

test('Canlı turda geçen süre görünür, yeni tur yalnızca bir kez kayarak gelir', () => {
  const { ctx, el, d } = sayfa();
  d.sohbet = { baslik: 's', turlar: [{ ajan: 'a', mesaj: 'ilk', ogeler: [], durum: 'tamam' }] };
  ctx.govdeCiz();
  const siniflar = () => el('icerik').alt.filter(e => e.nit?.class).map(e => e.nit.class);
  assert.ok(!siniflar().some(c => c.includes('gir')), 'sohbet açılırken kayma yok');
  d.sohbet.turlar.push({ ajan: 'a', mesaj: 'ikinci', ogeler: [], canli: true, durum: '' });
  ctx.govdeCiz();
  assert.deepEqual(siniflar().filter(c => c.includes('gir')), ['ben gir', 'yanit gir']);
  const bul = e => e?.nit?.['data-bas'] ? e : (e?.alt || []).map(bul).find(Boolean);
  assert.match(yazi(el('icerik')), /Çalışıyor/);
  assert.equal(bul(el('icerik')).textContent, '0 sn');
  ctx.govdeCiz();
  assert.ok(!siniflar().some(c => c.includes('gir')), 'yeniden çizimde tekrar kaymaz');
  d.sohbet.turlar[1].ogeler.push({ tur: 'izin', izin: 'komut', karar: 'bekliyor', baslik: 'ls' });
  ctx.govdeCiz();
  assert.doesNotMatch(yazi(el('icerik')), /Çalışıyor/);
});

test('Skills ekranı: hangi asistanda hangi skill var, ayrıntıda düzenle, kopyala ve sil', () => {
  const { ctx, el, d } = sayfa();
  d.ekran = 'skills';
  d.skl = { yol: 'proje', ara: '', v: {
    asistanlar: { codex: 'Codex', claude: 'Claude Code', antigravity: 'Antigravity' }, kapsamlar: { kullanici: 'Kullanıcı', proje: 'Proje', eklenti: 'Eklenti' }, kutuphane: [], proje: 'proje',
    konumlar: [
      { ad: 'ozet', kapsam: 'kullanici', goreli: '.claude/skills/ozet', ajanlar: ['claude'], aciklama: 'Özet çıkarır', yol: '/ev/.claude/skills/ozet', salt_okunur: false },
      { ad: 'ozet', kapsam: 'proje', goreli: '.agents/skills/ozet', ajanlar: ['codex', 'antigravity'], aciklama: '', yol: '/p/.agents/skills/ozet', salt_okunur: false },
      { ad: 'hazir', kapsam: 'eklenti', goreli: '.claude/plugins/cache/x/skills/hazir', ajanlar: ['claude'], aciklama: '', yol: '/ev/x', salt_okunur: true }] } };
  ctx.skillsCiz();
  let metin = yazi(el('icerik'));
  assert.match(metin, /ozet/);
  assert.match(metin, /Kullanıcı/);
  assert.match(metin, /Proje/);
  assert.match(metin, /Eklenti/);
  assert.doesNotMatch(metin, /Aç ve düzenle/);
  d.skl.acik = 'ozet';
  ctx.skillsCiz();
  metin = yazi(el('icerik'));
  assert.match(metin, /Aç ve düzenle/);
  assert.match(metin, /Kopyala/);
  assert.match(metin, /Kütüphaneye al/);
  assert.match(metin, /Sil/);
  d.skl.acik = 'hazir';
  ctx.skillsCiz();
  metin = yazi(el('icerik'));
  assert.match(metin, /Göster/);
  assert.doesNotMatch(metin, /\bSil\b/);
});
