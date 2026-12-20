'use strict';
// Telefondan kontrol: sohbetleri izle, onay ver, mesaj gönder. Bütün metinler textContent ile yazılır.
const el = id => document.getElementById(id);
const d = { ekran: 'ana', no: null, ozet: null, sohbet: null, zamanlayici: null };
const ANAHTAR = 'araclar-telefon';
const HAL = { bekliyor: 'Onay bekliyor', 'çalışıyor': 'Çalışıyor', 'yanıtladı': 'Yanıtladı', plan: 'Plan hazır', bitti: 'Bitti',
  yarım: 'Yarım kaldı', durduruldu: 'Durduruldu', mesaj: 'Sıra sende' };

function h(ad, ozellik = {}, ...cocuklar) {
  const e = document.createElement(ad);
  for (const [k, v] of Object.entries(ozellik)) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'class') e.className = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  for (const c of cocuklar.flat()) if (c != null && c !== false) e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return e;
}
const doldur = (...parcalar) => el('icerik').replaceChildren(...parcalar.flat(3).filter(x => x != null && x !== false));
function uyar(metin) { el('uyari').textContent = metin || ''; el('uyari').hidden = !metin; }

async function iste(yol, govde) {
  const y = await fetch(yol, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Telefon': localStorage.getItem(ANAHTAR) || '' },
    body: JSON.stringify(govde) });
  const v = await y.json().catch(() => ({}));
  if (y.status === 401) { localStorage.removeItem(ANAHTAR); eslesmeCiz(v.hata); throw new Error(v.hata); }
  if (!y.ok) throw new Error(v.hata || 'Bilgisayara ulaşılamadı.');
  return v.veri ?? v;
}
const islem = (ad, veri = {}) => iste('/islem', { islem: ad, veri });
const dene = is => async e => {
  const b = e?.currentTarget; if (b) b.disabled = true;
  try { uyar(''); await is(e); } catch (hata) { uyar(hata.message); } finally { if (b) b.disabled = false; }
};

// --- eşleşme ---
function eslesmeCiz(hata) {
  durdur();
  el('geri').hidden = true; el('baslik').textContent = 'Telefonu bağla'; el('alt').textContent = '';
  uyar(hata || '');
  const kod = h('input', { inputmode: 'numeric', autocomplete: 'one-time-code', maxlength: '6', class: 'kod', 'aria-label': '6 haneli kod' });
  const ad = h('input', { type: 'text', maxlength: '40', placeholder: 'Telefonun adı (isteğe bağlı)', 'aria-label': 'Telefonun adı' });
  el('icerik').replaceChildren(h('div', { class: 'kart' },
    h('p', {}, 'Bilgisayarda Araçlar penceresini aç: Ayarlar › Telefondan kontrol. Orada görünen 6 haneli kodu yaz.'),
    h('form', { onsubmit: dene(async e => {
      e.preventDefault();
      const v = await iste('/eslestir', { kod: kod.value, ad: ad.value || 'Telefon' });
      localStorage.setItem(ANAHTAR, v.anahtar);
      anaAc();
    }) }, h('h2', {}, 'Kod'), kod, ad, h('button', { type: 'submit', class: 'dugme ana' }, 'Bağlan'))));
  kod.focus();
}

// --- yenileme ---
function durdur() { clearTimeout(d.zamanlayici); d.zamanlayici = null; }
async function yenile() {
  durdur();
  if (document.hidden || !localStorage.getItem(ANAHTAR)) return;
  try {
    if (d.ekran === 'sohbet') { d.sohbet = await islem('sohbet', { no: d.no }); d.ozet = await islem('ozet'); }
    else d.ozet = await islem('ozet');
    // Değişmeyen ekranı yeniden çizme; yazarken ve ayrıntı açıkken de dokunma.
    const imza = d.ekran + JSON.stringify(d.ekran === 'sohbet' ? [d.sohbet.turlar.slice(-3), d.ozet.bekleyen] : d.ozet);
    const mesgul = document.activeElement?.matches?.('textarea, input, select') || document.querySelector('details[open]');
    if (d.imza == null || (imza !== d.imza && !mesgul)) { d.imza = imza; d.ekran === 'sohbet' ? sohbetCiz() : anaCiz(); }
    uyar('');
  } catch (hata) {
    if (!localStorage.getItem(ANAHTAR)) return;
    uyar(hata.message === 'Failed to fetch' || hata.name === 'TypeError' ? 'Bilgisayara ulaşılamıyor. Araçlar penceresi açık ve telefon aynı ağda mı?' : hata.message);
  }
  d.zamanlayici = setTimeout(yenile, 3000);
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) yenile(); });

// --- onay kartı ---
function onayKarti(b, sohbetAdi) {
  const o = b.oge, tur = { komut: 'Komut çalışsın mı?', dosya: 'Dosya değişsin mi?', arac: 'Araç kullanılsın mı?' }[o.izin] || 'İzin isteniyor';
  const fark = o.izin === 'dosya' ? (o.fark || []).slice(0, 40).map(s => (s[1] || ' ') + ' ' + (s[2] ?? '')).join('\n') : o.izin === 'komut' ? '' : (o.ayrinti || '').slice(0, 1500);
  const yanit = kabul => dene(async () => { await islem('yanitla', { no: b.sohbet, izin: o.no, kabul }); d.imza = null; document.activeElement?.blur(); await yenile(); });
  return h('div', { class: 'kart onay' },
    sohbetAdi ? h('p', { class: 'soluk' }, b.sohbet_baslik || 'Sohbet') : null,
    h('strong', {}, tur),
    h('pre', {}, o.izin === 'dosya' ? `${o.baslik}${o.eklenen + o.silinen ? ` · +${o.eklenen} −${o.silinen}` : ''}` : o.baslik),
    o.etki ? h('p', { class: 'soluk' }, `${o.etki.rozet}: ${o.etki.aciklama}`) : null,
    o.engel ? h('p', { class: 'engel' }, 'Otomatik onay bunu sana bıraktı: ' + o.engel) : null,
    o.disarida ? h('p', { class: 'engel' }, 'Proje klasörünün dışında.') : null,
    fark ? h('details', {}, h('summary', { class: 'soluk' }, 'Ayrıntıyı göster'), h('pre', {}, fark)) : null,
    h('div', { class: 'dugmeler' },
      h('button', { type: 'button', class: 'dugme ana', onclick: yanit(true) }, 'İzin ver'),
      h('button', { type: 'button', class: 'dugme', onclick: yanit(false) }, 'Reddet')));
}

// --- ana ekran ---
function anaAc() { d.imza = null; d.ekran = 'ana'; d.no = null; d.sohbet = null; el('icerik').replaceChildren(); yenile(); }
function anaCiz() {
  const o = d.ozet, calisan = o.sohbetler.filter(s => s.hal === 'çalışıyor').length;
  el('geri').hidden = true; el('baslik').textContent = 'Araçlar';
  el('alt').textContent = o.bekleyen.length ? `${o.bekleyen.length} onay bekliyor` : calisan ? `${calisan} sohbet çalışıyor` : 'Hazır';
  document.title = (o.bekleyen.length ? `(${o.bekleyen.length}) ` : '') + 'Araçlar';
  const acik = document.activeElement, taslak = el('yeni-mesaj')?.value, proje = el('yeni-proje')?.value;
  doldur(
    otoAnahtar(),
    o.bekleyen.length ? h('h2', {}, 'Onay bekleyenler') : null,
    o.bekleyen.map(b => onayKarti(b, true)),
    h('h2', {}, 'Sohbetler'),
    o.sohbetler.length ? o.sohbetler.map(s => h('button', { type: 'button', class: 'satir', onclick: () => sohbetAc(s.no) },
      h('span', {}, h('strong', {}, s.baslik || 'Adsız sohbet'), h('span', { class: 'soluk' }, projeAdi(s.yol))),
      h('span', { class: 'hal ' + (s.hal === 'çalışıyor' ? 'calisiyor' : s.hal === 'bekliyor' ? 'bekliyor' : '') }, HAL[s.hal] || s.hal)))
      : h('p', { class: 'soluk' }, 'Henüz sohbet yok. İlk sohbeti bilgisayardan başlat.'),
    o.projeler.length ? yeniSohbet(taslak, proje) : null);
  if (acik?.id && el(acik.id)) el(acik.id).focus();
}
function otoAnahtar() {
  const kutu = h('input', { type: 'checkbox', role: 'switch', checked: d.ozet.oto_onay, 'aria-label': 'Otomatik onay',
    onchange: dene(async e => { d.ozet = await islem('oto_onay', { acik: e.target.checked }); e.target.blur(); d.imza = null; await yenile(); }) });
  return h('div', { class: 'kart' }, h('label', { class: 'anahtar' },
    h('span', {}, h('strong', {}, 'Otomatik onay: ' + (d.ozet.oto_onay ? 'Açık' : 'Kapalı')),
      h('span', { class: 'soluk' }, d.ozet.oto_onay ? 'Sıradan adımlar sormadan geçer. Silme, proje dışı ve push gibi adımlar burada beklenir.' : 'Her değişiklik ve komut için onayın beklenir.')),
    kutu));
}
const projeAdi = yol => (yol || '').split(/[\\/]/).filter(Boolean).pop() || '';
function yeniSohbet(taslak, proje) {
  const sec = h('select', { id: 'yeni-proje', 'aria-label': 'Proje' }, d.ozet.projeler.map(y => h('option', { value: y, selected: y === proje }, projeAdi(y))));
  const metin = h('textarea', { id: 'yeni-mesaj', placeholder: 'Asistandan ne istiyorsun?', 'aria-label': 'Yeni sohbet mesajı' });
  metin.value = taslak || '';
  return [h('h2', {}, 'Yeni sohbet'), h('form', { class: 'kart', onsubmit: dene(async e => {
    e.preventDefault();
    const v = await islem('yeni', { yol: sec.value, mesaj: metin.value });
    metin.value = ''; sohbetAc(v.no);
  }) }, sec, metin, h('p', { class: 'soluk' }, 'Projedeki son sohbetin asistanı, varsayılan modda başlar.'),
    h('button', { type: 'submit', class: 'dugme ana' }, 'Başlat'))];
}

// --- sohbet ekranı ---
function sohbetAc(no) { d.imza = null; d.ekran = 'sohbet'; d.no = no; d.sohbet = null; el('icerik').replaceChildren(h('p', { class: 'soluk' }, 'Yükleniyor…')); yenile(); }
el('geri').addEventListener('click', anaAc);
function sohbetCiz() {
  const s = d.sohbet, son = s.turlar[s.turlar.length - 1], calisiyor = !!son?.canli;
  const bekleyen = d.ozet.bekleyen.filter(b => b.sohbet === s.no);
  el('geri').hidden = false; el('baslik').textContent = s.baslik || 'Sohbet';
  el('alt').textContent = `${projeAdi(s.yol)} · ${s.ajan}` + (calisiyor ? ' · çalışıyor' : '');
  const taslak = el('sohbet-mesaj')?.value, odak = document.activeElement?.id;
  const turlar = s.turlar.slice(-3).map(t => {
    const metin = t.ogeler.filter(o => o.tur === 'metin' || o.tur === 'plan').map(o => o.metin).join('\n').trim();
    const izinler = t.ogeler.filter(o => o.tur === 'izin' && o.karar !== 'bekliyor');
    return h('div', { class: 'kart' },
      h('p', { class: 'yazan' }, 'Sen'), h('p', { class: 'mesaj' }, t.mesaj),
      h('p', { class: 'yazan' }, t.ajan + (t.canli ? ' · yazıyor' : t.durum && t.durum !== 'tamam' ? ' · ' + t.durum : '')),
      h('p', { class: 'mesaj' }, metin.length > 3000 ? '…' + metin.slice(-3000) : metin || (t.canli ? 'Çalışıyor…' : '')),
      izinler.length ? h('p', { class: 'soluk' }, `${izinler.length} adım: ` + izinler.slice(-5).map(o =>
        `${o.otomatik ? 'otomatik ' : ''}${{ kabul: 'onaylandı', ret: 'reddedildi', durduruldu: 'durduruldu' }[o.karar] || o.karar} · ${(o.baslik || '').split('\n')[0].slice(0, 60)}`).join(' · ')) : null);
  });
  const metin = h('textarea', { id: 'sohbet-mesaj', placeholder: calisiyor ? 'Asistan bitince yazabilirsin' : 'Devam mesajı', 'aria-label': 'Mesaj', disabled: calisiyor });
  metin.value = taslak || '';
  doldur(
    s.turlar.length > 3 ? h('p', { class: 'soluk' }, `Son 3 yanıt gösteriliyor (toplam ${s.turlar.length}).`) : null,
    turlar,
    bekleyen.map(b => onayKarti(b, false)),
    calisiyor ? h('div', { class: 'dugmeler' }, h('button', { type: 'button', class: 'dugme tehlike', onclick: dene(async () => { await islem('durdur', { no: s.no }); d.imza = null; await yenile(); }) }, 'Durdur'))
      : h('form', { onsubmit: dene(async e => {
        e.preventDefault();
        await islem('gonder', { no: s.no, mesaj: metin.value });
        metin.value = ''; metin.blur(); d.imza = null; await yenile();
      }) }, metin, h('button', { type: 'submit', class: 'dugme ana' }, 'Gönder')));
  if (odak && el(odak)) el(odak).focus();
}

if (localStorage.getItem(ANAHTAR)) anaAc(); else eslesmeCiz();
