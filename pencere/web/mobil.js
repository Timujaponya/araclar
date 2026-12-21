'use strict';
const el = id => document.getElementById(id);
let oturum = sessionStorage.getItem('mobil') || '';
let no = null, canli = false, mesgul = false, sira = 0, onceki = '', zaman, olayNo;
const taslaklar = new Map();

function oge(tur, metin, sinif = '') {
  const e = document.createElement(tur);
  e.textContent = metin;
  e.className = sinif;
  return e;
}
function dugme(ad, is, sinif = 'dugme') {
  const b = oge('button', ad, sinif);
  b.type = 'button';
  b.onclick = () => calistir(is);
  return b;
}
function uyar(metin) {
  el('uyari').textContent = metin;
  el('uyari').hidden = !metin;
}
function cik() {
  sessionStorage.removeItem('mobil');
  oturum = '';
  taslaklar.clear();
  gorunum(null);
}
async function iste(ad, veri = {}) {
  const anahtar = oturum;
  const yanit = await fetch('/' + ad, {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Oturum': oturum },
    body: JSON.stringify(veri), signal: AbortSignal.timeout(15000)
  });
  if (yanit.status === 403 && oturum && anahtar === oturum) {
    cik();
  }
  const bilgi = await yanit.json();
  if (!yanit.ok) throw new Error(bilgi.hata || 'İşlem tamamlanamadı.');
  return bilgi;
}
function gorunum(secim) {
  clearTimeout(zaman);
  sira++;
  no = secim;
  olayNo = undefined;
  onceki = '';
  canli = false;
  el('esles').hidden = !!oturum;
  el('ayril').hidden = el('icerik').hidden = !oturum;
  el('geri').hidden = el('yazma').hidden = no === null;
  el('icerik').replaceChildren();
  el('mesaj').value = taslaklar.get(no)?.metin || '';
  el('hal').textContent = 'Sor modu';
  el('yolla').textContent = 'Gönder';
  el('yolla').classList.remove('dur');
  el('hal').classList.remove('onay-hal');
  document.querySelector('h1').textContent = no === 0 ? 'Yeni sohbet' : 'Araçlar';
}
async function calistir(is) {
  if (mesgul) return;
  mesgul = true;
  sira++;
  clearTimeout(zaman);
  uyar('');
  el('yolla').disabled = true;
  olayNo = undefined;
  try { await is(); }
  catch (e) { uyar(e.message); }
  finally {
    mesgul = false;
    el('yolla').disabled = false;
    if (oturum && no !== 0) yenile();
  }
}

async function yeni() {
  const secim = await iste('secenekler');
  if (!secim.projeler.length || !secim.asistanlar.length) throw new Error('Bilgisayarda proje ve asistan ekle.');
  gorunum(0);
  for (const [ad, liste] of [['Proje', secim.projeler], ['Asistan', secim.asistanlar]]) {
    const sec = oge('select', '');
    sec.id = ad;
    const etiket = oge('label', ad);
    etiket.htmlFor = ad;
    for (const x of liste) sec.add(new Option(x.yol ? x.ad + ' · ' + x.yol : x.baslik, x.yol || x.ad));
    el('icerik').append(etiket, sec);
  }
}
function listeCiz(liste) {
  const kutu = el('icerik');
  const ust = oge('div', '', 'mobil-ust');
  ust.append(oge('h2', 'Sohbetler'), dugme('+ Yeni sohbet', yeni, 'dugme ana'));
  kutu.replaceChildren(ust);
  if (!liste.length) kutu.append(oge('p', 'Henüz sohbet yok.', 'soluk'));
  for (const bekleyen of [true, false]) {
    const grup = liste.filter(s => (s.hal === 'bekliyor') === bekleyen);
    if (!grup.length) continue;
    kutu.append(oge('div', (bekleyen ? 'Onay bekliyor' : 'Son sohbetler') + ' · ' + grup.length, 'ust-etiket' + (bekleyen ? ' onay-hal' : '')));
    for (const s of grup) {
      const b = dugme('', () => gorunum(s.no), 'sohbet');
      b.append(oge('span', s.baslik), oge('span', [s.proje, s.ajan, bekleyen ? 'Onay bekliyor' : s.hal].filter(Boolean).join(' · '), s.hal));
      kutu.append(b);
    }
  }
}
function izinKarti(o) {
  const kart = oge('section', '', o.karar === 'bekliyor' ? 'kart acik' : 'kart');
  if (o.karar === 'bekliyor') kart.append(oge('div', 'Onay gerekiyor', 'ust-etiket izin-uyari'));
  kart.append(oge('strong', o.baslik, 'kart-ust'));
  if (o.klasor) kart.append(oge('p', o.klasor, 'soluk'));
  if (o.disarida) kart.append(oge('p', 'Proje dışındaki dosya', 'hata'));
  if (o.cakisma) kart.append(oge('p', o.cakisma + ' da bu dosyada çalışıyor.', 'hata'));
  if (o.etki) kart.append(oge('p', o.etki.aciklama, 'soluk'));
  if (o.fark?.length) {
    const fark = oge('pre', '');
    for (const [, im, satir] of o.fark) fark.append(oge('div', im + ' ' + satir, im === '+' ? 'ekle' : im === '-' ? 'cikar' : ''));
    kart.append(fark);
  } else if (o.ayrinti) kart.append(oge('pre', o.ayrinti));
  if (o.karar === 'bekliyor') {
    const yanit = kabul => iste('yanitla', { no, izin: o.no, kabul });
    const alt = oge('div', '', 'kart-alt');
    if (o.ikili || o.kalan) alt.append(oge('p', 'Tam önizleme için bilgisayarda incele.'));
    else alt.append(dugme('Onayla', () => yanit(true), 'dugme ana'));
    alt.append(dugme('Reddet', () => yanit(false)));
    kart.append(alt);
  } else kart.append(oge('p', o.karar, 'soluk'));
  return kart;
}
function sohbetCiz(s) {
  const g = el('govde'), kutu = el('icerik');
  const kaydir = !kutu.children.length || g.scrollHeight - g.scrollTop - g.clientHeight < 48;
  document.querySelector('h1').textContent = s.baslik;
  const satirlar = [];
  canli = s.turlar.some(t => t.canli);
  let bekliyor = false;
  for (const t of s.turlar) {
    const kim = oge('div', '', 'mobil-kim');
    kim.append(oge('span', (t.ajan || '?').slice(0, 1).toLocaleUpperCase('tr'), 'proje-harf'), oge('strong', t.ajan));
    satirlar.push(oge('p', t.mesaj, 'ben'), kim);
    for (const o of t.ogeler) {
      if (o.tur === 'izin') {
        bekliyor ||= o.karar === 'bekliyor';
        satirlar.push(izinKarti(o));
      } else if (o.metin || o.baslik) satirlar.push(oge('p', o.metin || o.baslik));
    }
    if (t.durum && !t.canli) satirlar.push(oge('small', t.durum, 'soluk'));
  }
  kutu.replaceChildren(...satirlar);
  el('hal').textContent = bekliyor ? 'Onay bekliyor' : canli ? 'Çalışıyor' : s.ajan + ' · Sor modu';
  el('yolla').textContent = canli ? 'Durdur' : 'Gönder';
  el('yolla').classList.toggle('dur', canli);
  el('hal').classList.toggle('onay-hal', bekliyor);
  if (kaydir) g.scrollTop = g.scrollHeight;
}
async function yenile() {
  clearTimeout(zaman);
  if (!oturum || no === 0 || mesgul || document.hidden) return;
  const istek = ++sira;
  try {
    const bilgi = await iste(no ? 'sohbet' : 'liste', { no, olayNo });
    if (istek !== sira) return;
    if (el('uyari').textContent === kopuk) uyar('');
    if (bilgi.ayni) return;
    olayNo = bilgi.olayNo;
    const imza = JSON.stringify(bilgi);
    if (onceki !== imza) {
      if (no) sohbetCiz(bilgi); else listeCiz(bilgi);
      onceki = imza;
    }
  } catch (e) {
    if (!oturum) uyar(e.message);
    else if (istek === sira) uyar(kopuk);
  } finally {
    if (oturum && istek === sira) zaman = setTimeout(yenile, canli ? 1300 : 3500);
  }
}
const kopuk = 'Bağlantı yenileniyor… Bilgisayarda Araçlar açık olmalı.';
el('esles').onsubmit = e => {
  e.preventDefault();
  calistir(async () => {
    oturum = (await iste('esles', { kod: el('kod').value })).oturum;
    el('kod').value = '';
    sessionStorage.setItem('mobil', oturum);
    gorunum(null);
  });
};
el('mesaj').oninput = () => taslaklar.set(no, { metin: el('mesaj').value, istek: crypto.randomUUID() });
el('yazma').onsubmit = e => {
  e.preventDefault();
  calistir(async () => {
    if (canli) return iste('durdur', { no });
    const t = taslaklar.get(no);
    if (!t?.metin.trim()) throw new Error('Mesaj yaz.');
    const hedef = no ? { no } : { yol: el('Proje').value, ajan: el('Asistan').value };
    const secim = JSON.stringify(hedef);
    if (t.hedef && t.hedef !== secim) t.istek = crypto.randomUUID();
    t.hedef = secim;
    el('mesaj').readOnly = true;
    try {
      const sonuc = await iste('gonder', { ...hedef, mesaj: t.metin, istek: t.istek });
      if (sonuc.sor) throw new Error(sonuc.sor.metin + ' Bilgisayarda kontrol et.');
      taslaklar.delete(no);
      gorunum(sonuc.no);
    } finally { el('mesaj').readOnly = false; }
  });
};
el('kod').addEventListener('paste', e => {
  const kod = e.clipboardData?.getData('text').replace(/[\s-]/g, '');
  if (/^[0-9]{8}$/.test(kod)) {
    e.preventDefault();
    el('kod').value = kod;
  }
});
el('geri').onclick = () => calistir(() => gorunum(null));
el('ayril').onclick = () => calistir(async () => {
  try { await iste('ayril'); } finally { cik(); }
});
document.addEventListener('visibilitychange', yenile);
gorunum(null);
yenile();
