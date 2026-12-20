// node --test test_ekran.js · Playwright ve Chromium veya Windows'ta Edge gerekir.
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');

test('Dar pencere, yüksek karşıtlık ve onay kartı', async t => {
  const tarayici = await chromium.launch(process.platform === 'win32' ? { channel: 'msedge' } : {});
  t.after(() => tarayici.close());
  // 1280x800 pencerenin %200 yakınlaştırmadaki CSS alanı.
  const p = await tarayici.newPage({ viewport: { width: 640, height: 400 }, forcedColors: 'active', reducedMotion: 'reduce' });
  const hatalar = [];
  p.on('pageerror', e => hatalar.push(e.message));
  const proje = { ad: 'Deneme', yol: '/deneme' };
  const izin = { tur: 'izin', izin: 'komut', karar: 'bekliyor', baslik: 'git status', klasor: '/deneme/alt' };
  const sohbet = { no: 1, yol: proje.yol, baslik: 'Deneme sohbeti', ajan: 'a', mod: 'sor', kota: [],
    turlar: [{ ajan: 'a', mesaj: 'Bak', canli: true, ogeler: [izin] }] };
  const diger = { ad: 'İkinci', yol: '/diger' };
  const ikinci = { ...sohbet, no: 2, yol: diger.yol, baslik: 'Kayıt işlemleri' };
  const liste = { sohbetler: [{ ...sohbet, hal: 'bekliyor' }, ikinci], mesgul: [] };
  const projeVerisi = { yol: proje.yol, git: true, profil: { diller: ['Python'], test_komutlari: [], derleme_komutlari: [], giris_noktalari: [] },
    ortak: [], dal_cakismasi: { cakisan: [] }, kopyalar: [], kilitler: [], talimat: [], bugun: { commitler: ['ilk'], acik_dosyalar: ['app.py'] },
    eski: [], isler: [], not: '', son_test: 'basarili', bilgi: { sabit_dosyalar: [], kararlar: [], baglantilar: [], terimler: [], test_komutu: 'pytest' } };
  const yanit = { dosya_ara: { dosyalar: ['src/app.py'] },
    araclar: { skill: [{ ad: 'incele', asistanlar: { a: 'açık' }, aciklama: 'Değişiklikleri kontrol et' }] },
    ayar_yaz: { mod: 'sor', asistan: {}, oto_onay: true }, proje_ekrani: projeVerisi, is_planlari: { planlar: [] }, acilis: { ...liste, son_kotalar: { a: [{ ad: 'Hafta', kullanilan: 25 }, { ad: 'Eski', kullanilan: 10, yenilenme: 1 }] },
    yerel_olcum: { yerel: { tamam: 2, hata: 1, saniye: 5 } }, projeler: [proje, diger], asistanlar: [{ ad: 'a', baslik: 'Asistan', harf: 'A', renk: '#2659b8', kurulu: true, modlar: ['sor', 'tam_otomatik'] },
      { ad: 'yerel', baslik: 'Yerel AI', yerel: true, kurulu: true, modlar: ['sor'] }],
    modlar: [{ ad: 'sor', baslik: 'Sor' }, { ad: 'tam_otomatik', baslik: 'Tam otomatik' }], ayar: { mod: 'sor', asistan: {} } }, sohbet, liste,
    asistan_durumu: { asistanlar: [{ ad: 'a', kurulu: true, eforlar: [] }, { ad: 'yerel', kurulu: true, eforlar: [] }] }, mobil_durum: { acik: false },
    kota_yenile: { a: 'ok' },
    is_durumu: { aktif: [{ no: 1, tur: 2, ajan: 'a', yol: proje.yol, hal: 'bekliyor', zaman: 1797790000 }],
      testler: ['/deneme'], devirler: [{ no: 1, ajan: 'a', yol: proje.yol, baslik: 'Kota doldu. Asistan devraldı.', zaman: 1797790000 }] },
    kota_yenile: { a: 'ok', yerel: 'akis' },
    kullanim: { olcumler: [{ ajan: 'a', model: 'Test Model', adet: 3, girdi: 42, cikti: 5, usd: 0.3, fiyatli: 1, tokenli: 2 }], toplam: 3, sohbet: 2, olculen: 2, sure: 8, durumlar: { tamam: 2, aktif: 1, durdu: 0, eksik: 0 },
      ajanlar: { a: 2, yerel: 1 }, gunler_ajan: { a: { '2026-12-19': 1, '2026-12-20': 1 }, yerel: { '2026-12-19': 0, '2026-12-20': 1 } }, projeler: { '/deneme': 3 }, gunler: { '2026-12-19': 1, '2026-12-20': 2 },
      kotalar: { a: [{ ad: 'Haftalık', kullanilan: 25, okundu: 1797790000 }],
        antigravity: [{ ad: 'Gemini Models · Haftalık', kullanilan: 17, okundu: 1797790000 },
          { ad: 'Claude and GPT models · Haftalık', kullanilan: 48, okundu: 1797790000 },
          { ad: 'Gemini Models · 5 saat', kullanilan: 3, okundu: 1797790000 },
          { ad: 'Claude and GPT models · 5 saat', kullanilan: 0, okundu: 1797790000 }] } },
    gorevler: { oto: false, planlar: [{ no: '1', hedef: 'Büyük iş', yol: '/deneme', ajan: 'a', sohbet: 1, asama: 'taslak', calisiyor: false, dagit: false,
      engel: '', toplam: 2, biten: 1, bekleyen: 1, oneriler: ['Test yaz'] }], gorevler: [
      { kimlik: 'g1', yol: '/deneme', baslik: 'Hatayı bul', aciklama: 'Önce test', ajan: '', calisan: '', sohbet: null, hal: '', sutun: 'yapilacak', engel: '', plan: null, bekledigi: [] },
      { kimlik: 'p1.1', yol: '/deneme', baslik: 'İkinci parça', aciklama: '', ajan: '', calisan: '', sohbet: null, hal: '', sutun: 'yapilacak', engel: '', plan: 'Büyük iş', bekledigi: [1] },
      { kimlik: 'g2', yol: '/diger', baslik: 'Onaydaki iş', aciklama: '', ajan: 'a', calisan: 'a', sohbet: 1, hal: 'bekliyor', sutun: 'suruyor', engel: '', plan: null, bekledigi: [] }] },
    gorev_basla: { no: 1 }, gorev_tasi: {}, plan_dagit: {},
    bekleyenler: { isler: [], projeler: [] }, durum_satiri: { dal: 'main', sayi: 2, test: 'pytest' } };
  await p.route('**/*', route => {
    const yol = new URL(route.request().url()).pathname;
    if (yol === '/islem') {
      const { islem, veri } = route.request().postDataJSON();
      if (islem === 'ortak_not_yaz') return route.fulfill({ json: { veri: { metin: veri.metin } } });
      return route.fulfill({ json: { veri: islem === 'sohbet' && veri.no === 2 ? ikinci : yanit[islem] } });
    }
    if (yol === '/olaylar') return route.fulfill({ body: '\n' });
    const ad = yol === '/' ? 'index.html' : yol.slice(1);
    if (!['index.html', 'pencere.css', 'pencere.js', 'en.js'].includes(ad)) return route.abort();
    return route.fulfill({ path: path.join(__dirname, 'pencere/web', ad) });
  });
  await p.setViewportSize({ width: 1280, height: 800 });
  await p.emulateMedia({ forcedColors: 'none' });
  await p.goto('http://127.0.0.1/#test');
  p.setDefaultTimeout(4000);
  await p.locator('.panel-grid').waitFor();
  assert.equal(await p.locator('#marka strong').textContent(), 'Araçlar');
  assert.equal(await p.locator('.panel-ust svg.arazi[aria-hidden=true]').count(), 1);
  assert.equal(await p.locator('.panel-kota progress').count(), 1);
  assert.equal(await p.locator('.panel-kota progress').getAttribute('value'), '75');
  assert.match(await p.locator('.panel-olcum').textContent(), /2,5/);
  await p.setViewportSize({ width: 360, height: 640 });
  assert.ok(await p.locator('#govde').evaluate(e => e.scrollWidth <= e.clientWidth));
  await p.locator('#panel-yenile').click();
  await p.getByText(/Sohbet sırasında güncellenir/).waitFor();
  await p.locator('.panel-is').first().click();
  await p.locator('.kart-alt .ana').waitFor();
  await p.setViewportSize({ width: 1280, height: 800 });
  await p.locator('#marka').click();
  await p.locator('.son-projeler .satir').first().click();
  await p.locator('.sohbet-karsila .arazi').waitFor();
  const durum = p.locator('#sohbetler .sohbet .bekliyor').first();
  assert.ok(await durum.evaluate(e => {
    const stil = getComputedStyle(e);
    return stil.color === getComputedStyle(document.querySelector('#sohbetler h2')).color &&
      stil.fontWeight === '400' && getComputedStyle(e, '::before').content !== 'none';
  }));
  await p.locator('#proje').click();
  await p.getByRole('searchbox', { name: 'Proje ara' }).fill('ikinci');
  assert.equal(await p.locator('#proje-menu > button:visible').count(), 1);
  await p.keyboard.press('Escape');
  await p.locator('#proje').click();
  await p.getByText('Proje seçimini kaldır', { exact: true }).click();
  assert.equal(await p.evaluate(() => localStorage.getItem('proje')), null);
  await p.locator('.son-projeler .satir').first().click();
  await p.locator('#mesaj').fill('İncele');
  await p.locator('#dosya-kisayol').click();
  await p.locator('#skill-menu button').first().click();
  assert.equal(await p.locator('#mesaj').inputValue(), 'İncele @src/app.py ');
  await p.locator('#skill-kisayol').click();
  await p.locator('#skill-menu button').first().click();
  assert.match(await p.locator('#bilgi').innerText(), /incele/);
  assert.equal(await p.locator('#mesaj').inputValue(), 'İncele @src/app.py ');
  await p.keyboard.press('Escape');
  await p.locator('#mesaj').fill('');
  await p.locator('#ajan').click();
  assert.equal(await p.locator('#ajan-menu').getByText('Yerel AI').count(), 0);
  await p.keyboard.press('Escape');
  await p.locator('#mod').click();
  await p.locator('#mod-menu').getByText('Tam otomatik').click();
  await p.locator('#mod').getByText('Tam otomatik').waitFor();
  await p.locator('#gorevler').click();
  const sutun = ad => p.locator(`.sutun[data-sutun=${ad}]`), gorev = ad => p.locator('.gorev', { hasText: ad });
  await gorev('Hatayı bul').waitFor();
  assert.equal(await sutun('yapilacak').locator('.gorev').count(), 2);
  const basla = p.waitForRequest(r => r.url().endsWith('/islem') && r.postDataJSON().islem === 'gorev_basla');
  await gorev('Hatayı bul').dragTo(sutun('suruyor'));
  assert.equal((await basla).postDataJSON().veri.kimlik, 'g1');
  assert.deepEqual(await gorev('İkinci parça').locator('option').evaluateAll(o => o.map(x => x.value)), ['', 'bitti']);
  const tasi = p.waitForRequest(r => r.url().endsWith('/islem') && r.postDataJSON().islem === 'gorev_tasi');
  await gorev('Hatayı bul').locator('select').selectOption('bitti');
  assert.equal((await tasi).postDataJSON().veri.sutun, 'bitti');
  p.once('dialog', x => x.accept());
  const dagit = p.waitForRequest(r => r.url().endsWith('/islem') && r.postDataJSON().islem === 'plan_dagit');
  await p.locator('.plan-serit').getByRole('button', { name: 'Dağıt', exact: true }).click();
  assert.equal((await dagit).postDataJSON().veri.plan, '1');
  await p.getByText('Organizatör 1 yeni parça öneriyor').waitFor();
  await p.locator('#gorev-proje').selectOption('/diger');
  assert.equal(await p.locator('.gorev').count(), 1);
  await p.setViewportSize({ width: 360, height: 640 });
  assert.ok(await p.locator('#govde').evaluate(e => e.scrollWidth <= e.clientWidth));
  await p.setViewportSize({ width: 1280, height: 800 });
  await p.locator('#kullanim').click();
  await p.getByText('Kalan %75').waitFor();
  assert.equal(await p.locator('.kota-hesap h3').count(), 2);
  assert.deepEqual(await p.locator('.kota-aile h4').allTextContents(), ['Gemini Models', 'Claude and GPT models']);
  assert.deepEqual(await p.locator('.kota-hesap').last().locator('.pay > span').allTextContents(), ['5 saat', 'Haftalık', '5 saat', 'Haftalık']);
  assert.equal(await p.locator('.kota-hesap').last().getByText(/Son ölçüm/).count(), 1);
  const kotaIstegi = p.waitForRequest(r => r.url().endsWith('/islem') && r.postDataJSON().islem === 'kota_yenile');
  await p.locator('#rapor-yenile').click();
  await kotaIstegi;
  await p.getByText(/Sohbet sırasında güncellenir/).waitFor();
  await p.getByText('Token ve maliyet', { exact: true }).waitFor();
  assert.match(await p.locator('.maliyet-satir').innerText(), /47 token/);
  assert.match(await p.locator('.maliyet-satir').innerText(), /1\/3/);
  assert.equal(await p.locator('.gunler').first().locator('span').count(), 2);
  assert.equal(await p.locator('.ajan-grafik .gunler').count(), 2);
  const istek = p.waitForRequest(r => r.url().endsWith('/islem') && r.postDataJSON().veri?.gun === 7);
  await p.locator('#filtre-gun').selectOption('7');
  await istek;
  await p.getByText('Günlük istekler', { exact: true }).waitFor();
  await p.setViewportSize({ width: 390, height: 700 });
  assert.ok(await p.locator('#govde').evaluate(e => e.scrollWidth <= e.clientWidth));
  await p.setViewportSize({ width: 1280, height: 800 });
  await p.getByRole('button', { name: 'Canlı işler', exact: true }).click();
  await p.getByText('Onayı incele', { exact: true }).waitFor();
  assert.equal(await p.locator('.is-sayac strong').allTextContents().then(a => a.join()), '1,0,1');
  await p.setViewportSize({ width: 360, height: 640 });
  assert.ok(await p.locator('#govde').evaluate(e => e.scrollWidth <= e.clientWidth));
  await p.locator('#is-test').click();
  assert.equal(await p.locator('.is-baglantisi').count(), 0);
  await p.locator('#is-bekliyor').click();
  await p.locator('#is-ara').pressSequentially('yok');
  await p.getByText('Bu filtreyle eşleşen iş yok.').waitFor();
  await p.locator('#is-ara').fill('#1 deneme');
  await p.locator('#canli-yenile').click();
  await p.getByText('Onayı incele', { exact: true }).click();
  await p.locator('.kart-alt .ana').waitFor();
  await p.setViewportSize({ width: 1280, height: 800 });
  await p.locator('#yazma-hal').getByText('Onay bekliyor').waitFor();
  await p.locator('#ayarlar').click();
  const secim = p.locator('.model-satir select').first();
  await secim.waitFor();
  if (await p.evaluate(() => CSS.supports('appearance: base-select'))) {
    assert.equal(await secim.evaluate(e => getComputedStyle(e).appearance), 'base-select');
    await secim.click();
    assert.ok(await secim.evaluate(e => e.matches(':open')));
    await p.keyboard.press('Escape');
  }
  await p.locator('.ayar-gezin').getByText('Otomatik onay').click();
  const anahtar = p.getByRole('checkbox', { name: 'Sıradan adımları sormadan geçir' });
  assert.equal(await anahtar.evaluate(e => getComputedStyle(e).width), '36px');
  await p.locator('.ayar-gezin').getByText('Yerel AI').click();
  assert.equal(await p.getByRole('checkbox', { name: 'Yerel AI doğrudan görev de alabilsin' }).isChecked(), false);
  await p.locator('#ayar-ara').fill('otomatik onay');
  const oto = p.waitForRequest(r => r.url().endsWith('/islem') && r.postDataJSON().islem === 'ayar_yaz');
  await p.getByRole('checkbox', { name: 'Sıradan adımları sormadan geçir' }).click();
  assert.deepEqual((await oto).postDataJSON().veri, { oto_onay: true });
  await p.locator('#ayar-ara').fill('gorunum');
  await p.getByRole('heading', { name: 'Görünüm' }).waitFor();
  assert.equal(await p.locator('#icerik > section:visible').count(), 1);
  await p.locator('#ayar-ara').fill('zzzzz');
  await p.getByText('Eşleşme yok', { exact: true }).first().waitFor();
  await p.setViewportSize({ width: 360, height: 680 });
  await p.locator('.ayar-gezin').getByText('Mobil erişim').click();
  await p.getByRole('heading', { name: 'Mobil erişim' }).waitFor();
  assert.ok(await p.locator('#govde').evaluate(e => e.scrollWidth <= e.clientWidth));
  await p.setViewportSize({ width: 1280, height: 800 });
  await p.locator('#proje-ekrani').click();
  await p.getByText('Geçti', { exact: true }).waitFor();
  assert.equal(await p.locator('.metrikler > div').count(), 4);
  await p.locator('textarea[aria-label="Ortak not"]').fill('Test notu');
  await p.getByText('Kaydedildi', { exact: true }).waitFor();
  await p.locator('.git-satirlari summary').click();
  await p.getByRole('button', { name: 'Sırları tara' }).waitFor();
  await p.setViewportSize({ width: 360, height: 640 });
  assert.equal(await p.locator('#govde').evaluate(e => e.scrollWidth <= e.clientWidth), true);
  await p.setViewportSize({ width: 1280, height: 800 });
  await p.locator('.sohbet').click();
  await p.locator('#islemler').click();
  await p.locator('#sil').waitFor();
  await p.keyboard.press('Escape');
  await p.locator('#sil').waitFor({ state: 'hidden' });
  await p.locator('#devret').click();
  await p.locator('#ajan-menu').waitFor();
  await p.keyboard.press('Escape');
  await p.setViewportSize({ width: 640, height: 400 });
  await p.emulateMedia({ forcedColors: 'active' });
  await p.locator('#yan-ac').click();
  await p.locator('.sohbet').click();
  await p.locator('#alt').getByText(/main/).waitFor();
  assert.match(await p.locator('#alt').textContent(), /2 değişen dosya.*pytest/);
  assert.match(await p.locator('.konum').textContent(), /deneme\/alt/);
  for (const ad of ['Çalıştır', 'Vazgeç']) {
    const b = p.getByRole('button', { name: ad, exact: true });
    await b.focus();
    assert.equal(await b.evaluate(e => e === document.activeElement && matchMedia('(forced-colors: active)').matches), true);
  }
  assert.equal(await p.locator('.kart-alt .ana').evaluate(e => getComputedStyle(e).borderStyle), 'double');
  for (const [width, height] of [[640, 400], [420, 350], [360, 640]]) {
    await p.setViewportSize({ width, height });
    await p.locator('#mesaj').fill('uzun taslak '.repeat(80));
    const gonder = await p.locator('#gonder').boundingBox();
    assert.ok(gonder.x + gonder.width <= width);
    const r = await p.locator('#mesaj').boundingBox();
    assert.ok(r.y >= 0 && r.y + r.height <= height && r.x + r.width <= width, JSON.stringify(r));
  }
  await p.keyboard.press('Control+k');
  const ara = p.locator('#arama');
  await ara.fill('bulunmayacak');
  await ara.press('Enter');
  await p.locator('#bulunamadi').waitFor();
  await ara.press('Escape');
  await p.locator('#komutlar').waitFor({ state: 'hidden' });
  assert.equal(await p.locator('#mesaj').inputValue(), 'uzun taslak '.repeat(80));
  assert.equal(await p.locator('#mesaj').evaluate(e => document.activeElement === e), true);
  await p.locator('#yan-ac').click();
  await p.locator('#ara').click();
  await ara.press('ArrowDown');
  assert.equal(await ara.getAttribute('aria-activedescendant'), 'sonuc-1');
  await ara.fill('proje ikinci');
  await ara.press('Enter');
  await p.locator('#alt').getByText('/diger').waitFor();
  await p.keyboard.press('Control+k');
  await ara.fill('kayit islem');
  await ara.press('Enter');
  await p.getByRole('heading', { name: 'Kayıt işlemleri' }).waitFor();
  await p.keyboard.press('Control+k');
  await ara.fill('mod değiştir');
  await ara.press('Enter');
  await p.locator('#mod-menu').waitFor();
  await p.goto('about:blank');
  await p.goto('http://127.0.0.1/#test~canli');
  await p.locator('#is-ara').waitFor();
  assert.equal(await p.evaluate(() => sessionStorage.getItem('anahtar')), 'test');
  await p.goto('about:blank');
  await p.goto('http://127.0.0.1/#test~2');
  await p.getByRole('heading', { name: 'Kayıt işlemleri' }).waitFor();
  await p.keyboard.press('Control+k');
  await ara.fill('bekleyen onaylar');
  await ara.press('Enter');
  await p.locator('#is-bekliyor[aria-pressed=true]').waitFor();
  await p.locator('.rapor').getByText('Temizle', { exact: true }).click();
  await p.locator('#is-bekliyor[aria-pressed=false]').waitFor();
  assert.deepEqual(hatalar, []);
});

test('Telefon eşleştirme, bekleyen onay ve yeni istek', async t => {
  const tarayici = await chromium.launch(process.platform === 'win32' ? { channel: 'msedge' } : {});
  t.after(() => tarayici.close());
  const p = await tarayici.newPage({ viewport: { width: 360, height: 680 }, hasTouch: true, isMobile: true });
  p.setDefaultTimeout(5000);
  const hatalar = [];
  p.on('pageerror', e => hatalar.push(e.message));
  const izin = { tur: 'izin', no: '1', karar: 'bekliyor', baslik: 'app.py', fark: [[1, '+', 'örnek']] };
  const sohbet = { no: 4, baslik: 'Telefon testi', ajan: 'Sahte',
    turlar: [{ mesaj: 'İncele', ajan: 'Sahte', canli: true, ogeler: [izin] }] };
  const istekler = [];
  await p.route('https://mobil.test/**', route => {
    const istek = route.request();
    const ad = new URL(istek.url()).pathname.slice(1);
    if (istek.method() === 'GET') {
      if (!['', 'mobil.js', 'pencere.css'].includes(ad)) return route.abort();
      return route.fulfill({ path: path.join(__dirname, 'pencere/web', ad || 'mobil.html') });
    }
    const veri = istek.postDataJSON();
    if (ad === 'esles') return route.fulfill({ json: { oturum: 'telefon' } });
    if (istek.headers()['x-oturum'] !== 'telefon') return route.fulfill({ status: 403, json: {} });
    if (ad === 'yanitla') izin.karar = veri.kabul ? 'kabul' : 'ret';
    if (ad === 'durdur') sohbet.turlar[0].canli = false;
    if (ad === 'gonder') istekler.push(veri);
    const yanit = { liste: [{ ...sohbet, hal: 'bekliyor', proje: 'Test' }], sohbet, gonder: { no: 4 },
      secenekler: { projeler: [{ ad: 'Test', yol: '/test' }], asistanlar: [{ ad: 'a', baslik: 'Sahte' }] } };
    return route.fulfill({ json: yanit[ad] || {} });
  });
  await p.goto('https://mobil.test/');
  await p.locator('header .amblem').waitFor();
  await p.locator('#kod').evaluate(e => {
    const clipboardData = new DataTransfer();
    clipboardData.setData('text/plain', '0123 4567');
    e.dispatchEvent(new ClipboardEvent('paste', { clipboardData, cancelable: true }));
  });
  assert.equal(await p.locator('#kod').inputValue(), '01234567');
  const bas = name => p.getByRole('button', { name }).click();
  await bas('Bağlan');
  await bas('Telefon testi');
  await p.locator('.izin-uyari').waitFor();
  await p.locator('header .amblem').waitFor({ state: 'hidden' });
  await p.locator('#yolla.dur').waitFor();
  await bas('Onayla');
  await p.getByText('kabul', { exact: true }).waitFor();
  await bas('Durdur');
  await p.getByRole('button', { name: 'Gönder' }).waitFor();
  assert.equal(await p.locator('#yolla.dur').count(), 0);
  await bas('Liste');
  await bas('Yeni sohbet');
  await p.locator('#mesaj').fill('Durumu özetle');
  await bas('Gönder');
  await p.getByRole('heading', { name: 'Telefon testi' }).waitFor();
  assert.equal(istekler[0].yol, '/test');
  assert.equal(istekler[0].mesaj, 'Durumu özetle');
  assert.equal(await p.evaluate(() => document.body.scrollWidth <= innerWidth), true);
  await bas('Bağlantıyı kes');
  await p.locator('#kod').waitFor();
  assert.deepEqual(hatalar, []);
});
