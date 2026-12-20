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
  const yanit = { proje_ekrani: projeVerisi, is_planlari: { planlar: [] }, acilis: { ...liste, projeler: [proje, diger], asistanlar: [{ ad: 'a', baslik: 'Asistan', kurulu: true, modlar: ['sor'] }],
    modlar: [{ ad: 'sor', baslik: 'Sor' }], ayar: { mod: 'sor' } }, sohbet, liste,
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
  await p.locator('.son-projeler .satir').first().click();
  await p.locator('#proje').click();
  await p.getByRole('searchbox', { name: 'Proje ara' }).fill('ikinci');
  assert.equal(await p.locator('#proje-menu > button:visible').count(), 1);
  await p.keyboard.press('Escape');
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
  assert.deepEqual(hatalar, []);
});
