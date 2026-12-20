'use strict';
// Çekirdekle yalnızca JSON iletileriyle konuşur (pencere/merkez.py). Dışarıdan gelen metin HTML olarak yorumlanmaz.
const el = id => document.getElementById(id);
const anahtar = location.hash.slice(1) || sessionStorage.getItem('anahtar') || '';
sessionStorage.setItem('anahtar', anahtar);
history.replaceState(null, '', '/');

const d = { asistanlar: [], modlar: [], projeler: [], sohbetler: [], yol: null, no: null, sohbet: null,
            ajan: null, mod: 'sor', ekran: 'sohbet', kotalar: {}, taslak: {}, araclar: null,
            ayar: {}, bekleyen: null, devir: null, skill: null, eksik: null };
const HAL = { 'çalışıyor': 'çalışıyor', bekliyor: 'onayını bekliyor', plan: 'planı hazır', mesaj: 'mesajını bekliyor', durduruldu: 'durduruldu', 'yarım': 'yarım kaldı', 'yanıtladı': 'yanıtladı', bitti: 'bitti' };
const KAPALI = 'Araçlar kapanmış. Terminalde “araclar sohbet” ile yeniden aç.';

// --- yardımcılar ---
function h(ad, ozellik, ...icerik) {
  const e = document.createElement(ad);
  for (const [k, v] of Object.entries(ozellik || {})) {
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v === true) e.setAttribute(k, '');
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...icerik.flat().filter(x => x != null && x !== false));
  return e;
}
function simge(ad) {
  const ns = 'http://www.w3.org/2000/svg', s = document.createElementNS(ns, 'svg'), u = document.createElementNS(ns, 'use');
  s.setAttribute('aria-hidden', 'true'); u.setAttribute('href', '#i-' + ad); s.append(u);
  return s;
}
const asistan = ad => d.asistanlar.find(a => a.ad === ad) || { ad, baslik: ad || '', harf: '?', renk: '#5c616b', modlar: [], kurulu: false };
const modAdi = ad => (d.modlar.find(m => m.ad === ad) || {}).baslik || ad;
const proje = () => d.projeler.find(p => p.yol === d.yol);
const canli = () => d.sohbet && d.sohbet.turlar.find(t => t.canli);
const bekleyenVar = t => t.ogeler.some(o => o.karar === 'bekliyor');
function rozet(ad) { const a = asistan(ad), e = h('span', { class: 'rozet', 'aria-hidden': 'true' }, a.harf); e.style.background = a.renk; return e; }
function uyar(metin) { el('uyari').textContent = metin || ''; el('uyari').hidden = !metin; }

async function iste(islem, veri = {}) {
  let y;
  try {
    y = await fetch('/islem', { method: 'POST', headers: { 'X-Anahtar': anahtar, 'Content-Type': 'application/json' }, body: JSON.stringify({ islem, veri }) });
  } catch { throw new Error(KAPALI); }
  if (y.status === 403) throw new Error(KAPALI);
  const j = await y.json();
  if (!y.ok) throw new Error(j.hata || 'İşlem tamamlanamadı.');
  return j.veri;
}
const dene = is => async (...a) => { try { uyar(); return await is(...a); } catch (e) { uyar(e.message); } };

// --- metin biçimi: başlık, liste, kod, kalın ve bağlantı ---
function satirIci(metin) {
  const sonuc = [], kalip = /`([^`]+)`|\*\*([^*]+)\*\*|\[([^\]]+)\]\((https?:\/\/[^\s)]+|file:\/\/[^\s)]+)\)/g;
  let son = 0, m;
  while ((m = kalip.exec(metin))) {
    if (m.index > son) sonuc.push(metin.slice(son, m.index));
    sonuc.push(m[1] ? h('code', {}, m[1]) : m[2] ? h('strong', {}, m[2]) : m[4].startsWith('file:') ? h('code', { title: decodeURI(m[4]) }, m[3]) : h('a', { href: m[4], target: '_blank', rel: 'noreferrer', title: m[4] }, m[3]));
    son = kalip.lastIndex;
  }
  if (son < metin.length) sonuc.push(metin.slice(son));
  return sonuc;
}
function bicimle(metin) {
  const kok = h('div', { class: 'metin' }), satirlar = metin.split('\n');
  let par = [], liste = null;
  const bitir = () => { if (par.length) kok.append(h('p', {}, satirIci(par.join('\n')))); par = []; };
  for (let i = 0; i < satirlar.length; i++) {
    const s = satirlar[i];
    if (/^\s*```/.test(s)) {
      bitir(); liste = null;
      const govde = [];
      while (++i < satirlar.length && !/^\s*```\s*$/.test(satirlar[i])) govde.push(satirlar[i]);
      const kod = govde.join('\n');
      const kopyala = h('button', { type: 'button', class: 'kod-kopyala', 'aria-label': 'Kodu kopyala', onclick: async e => {
        try {
          await navigator.clipboard.writeText(kod);
          const b = e.currentTarget;
          b.replaceChildren(simge('tamam'), 'Kopyalandı');
          setTimeout(() => b.replaceChildren(simge('kopyala'), t('kopyala')), 1500);
        } catch { uyar('Kopyalanamadı.'); }
      } }, simge('kopyala'), t('kopyala'));
      kok.append(h('div', { class: 'kod-kutu' }, kopyala, h('pre', { tabindex: '0' }, h('code', {}, kod))));
      continue;
    }
    const baslik = s.match(/^#{1,6}\s+(.*)/), madde = s.match(/^\s*(?:[-*]|(\d+)[.)])\s+(.*)/);
    if (baslik) { bitir(); liste = null; kok.append(h('h3', {}, satirIci(baslik[1]))); }
    else if (madde) {
      bitir();
      const tur = madde[1] ? 'OL' : 'UL';
      if (!liste || liste.tagName !== tur) kok.append(liste = h(tur, madde[1] ? { start: madde[1] } : {}));
      liste.append(h('li', {}, satirIci(madde[2])));
    } else if (!s.trim()) bitir();
    else if (liste && /^\s+/.test(s)) liste.lastChild.append(' ', ...satirIci(s.trim()));
    else { liste = null; par.push(s); }
  }
  bitir();
  return kok;
}

// --- konuşma ögeleri ---
function sohbetMetni(s) {
  const satirlar = ['# ' + s.baslik];
  for (const t of s.turlar) {
    satirlar.push('## Kullanıcı', t.mesaj, '## ' + asistan(t.ajan).baslik);
    for (const o of t.ogeler) {
      if (o.tur === 'metin' || o.tur === 'plan') satirlar.push(o.metin);
      if (o.tur === 'izin') {
        satirlar.push('### ' + o.baslik + ' (' + o.karar + ')');
        if (o.fark?.length) {
          const fark = o.fark.map(([, isaret, metin]) => isaret + metin).join('\n');
          const ayirac = '~'.repeat(Math.max(3, ...(fark.match(/~+/g) || []).map(x => x.length + 1)));
          satirlar.push(ayirac + 'diff\n' + fark + '\n' + ayirac);
          if (o.kalan) satirlar.push(o.kalan + ' satır önizlemede yok.');
        }
      }
      if (o.tur === 'degisen') satirlar.push('Değişen dosyalar · ' + o.dosyalar.join(', '));
      if (o.tur === 'resim') satirlar.push('[Yerel ekran görüntüsü dahil edilmedi]');
    }
    if (t.kurtarma) satirlar.push(t.kurtarma);
    if (t.durum !== 'tamam') satirlar.push(t.durum);
  }
  return satirlar.join('\n\n') + '\n';
}
function disaAktar() {
  const dosya = new Blob([sohbetMetni(d.sohbet)], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(dosya);
  h('a', { href: url, download: 'sohbet-' + d.no + '.md' }).click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
function farkGoster(oge, { yanYana = false, boslukGizle = false } = {}) {
  const k = h('div', { class: 'fark' + (yanYana ? ' yan-yana' : ''), tabindex: '0', role: 'group', 'aria-label': 'Değişen satırlar' });
  const satirlar = boslukGizle ? oge.fark.filter(([, im, m]) => !(im !== ' ' && !m.trim())) : oge.fark;
  for (const [no, im, metin] of satirlar) {
    k.append(h('div', { class: im === '+' ? 'ekle' : im === '-' ? 'cikar' : null }, h('span', {}, no == null ? '' : String(no)), h('span', {}, im + ' ' + metin)));
  }
  if (oge.kalan) k.append(h('div', {}, h('span', {}), h('span', {}, `… ${oge.kalan} satır daha`)));
  return k;
}
const CEVIRI = {
  tr: { yeniSohbet: 'Yeni sohbet', ayarlar: 'Ayarlar', araclar: 'Araçlar', gonder: 'Gönder', durdur: 'Durdur', kopyala: 'Kopyala' },
  en: { yeniSohbet: 'New chat', ayarlar: 'Settings', araclar: 'Tools', gonder: 'Send', durdur: 'Stop', kopyala: 'Copy' },
};
function t(anahtar) { return (CEVIRI[d.ayar?.dil || 'tr'] || CEVIRI.tr)[anahtar] || anahtar; }
const EK_SINIR_BAYT = 10 * 1024 * 1024;
function ekDosyaDogrula(dosyalar) {
  return [...(dosyalar || [])].map(f => ({
    ad: f.name, boyut: f.size, asildi: f.size > EK_SINIR_BAYT,
    etiket: `${f.name} (${(f.size / 1024).toFixed(1)} KB${f.size > EK_SINIR_BAYT ? ' · 10 MB sınırı aşıldı' : ''})`,
  }));
}
function gorselKirpKutu(en, boy, { x = 0, y = 0, genislik = en, yukseklik = boy } = {}) {
  const cx = Math.max(0, Math.min(en, Math.round(x)));
  const cy = Math.max(0, Math.min(boy, Math.round(y)));
  return { x: cx, y: cy, genislik: Math.max(1, Math.min(en - cx, Math.round(genislik))), yukseklik: Math.max(1, Math.min(boy - cy, Math.round(yukseklik))) };
}
function izinKarti(oge) {
  const dosya = oge.izin === 'dosya', komut = oge.izin === 'komut';
  const icerik = oge.ikili
    ? h('div', { class: 'metin soluk' }, `İkili dosya · ${oge.ikili.boyut_metin} · ${oge.ikili.tur}`)
    : dosya ? farkGoster(oge) : h('pre', { tabindex: '0' }, komut ? oge.baslik : oge.ayrinti);
  if (oge.karar !== 'bekliyor') {
    const ad = { kabul: dosya ? 'Onaylandı' : 'İzin verildi', ret: 'Vazgeçildi', durduruldu: 'Durduruldu' }[oge.karar];
    return h('details', { class: 'kart' }, h('summary', {}, h('strong', {}, ad), ' ', h('span', { class: 'soluk' }, oge.baslik.split('\n')[0].slice(0, 160))), icerik);
  }
  const yanitla = kabul => dene(async e => {
    const dugmeler = [...e.target.closest('.kart').querySelectorAll('button')];
    for (const b of dugmeler) b.disabled = true;
    try { await iste('yanitla', { no: d.no, izin: oge.no, kabul }); } catch (hata) { for (const b of dugmeler) b.disabled = false; throw hata; }
    el('mesaj').focus();
  });
  const ozet = dosya ? oge.baslik + (oge.eklenen + oge.silinen ? ` · ${oge.eklenen} satır eklendi, ${oge.silinen} silindi` : '') : komut ? '' : oge.baslik;
  return h('section', { class: 'kart acik', 'aria-label': 'Onay isteği', 'data-atla': 'onay' },
    h('div', { class: 'kart-ust' }, h('strong', {}, dosya ? 'Bu değişiklik uygulansın mı?' : komut ? 'Bu komut çalışsın mı?' : 'Bu araç kullanılsın mı?'),
      komut && oge.etki ? h('span', { class: oge.etki.risk === 'yuksek' ? 'hata' : 'soluk' }, `[${oge.etki.rozet}] ${oge.etki.aciklama}`) : null,
      h('span', { class: oge.disarida ? 'hata' : 'soluk' }, (oge.disarida ? 'Proje dışında: ' : '') + ozet)),
    oge.cakisma ? h('p', { class: 'metin sorun' }, `${oge.cakisma} de bu dosyada çalışıyor. Uygularsan değişiklikler çakışabilir.`) : null,
    icerik,
    komut && oge.ayrinti && !oge.ayrinti.startsWith('{') ? h('div', { class: 'metin soluk' }, oge.ayrinti) : null,
    h('div', { class: 'kart-alt' },
      komut ? h('span', { class: 'konum' }, (oge.varsayilan || !oge.klasor ? 'Proje klasörü · ' : 'Çalışma klasörü · ') + (oge.klasor || d.sohbet.yol)) : null,
      h('button', { type: 'button', class: 'dugme ana', onclick: yanitla(true) }, dosya ? 'Uygula' : komut ? 'Çalıştır' : 'İzin ver'),
      h('button', { type: 'button', class: 'dugme', onclick: yanitla(false) }, 'Vazgeç')));
}
function planKarti(oge, acik) {
  return h('section', { class: 'kart acik', 'aria-label': 'Plan' }, h('div', { class: 'kart-ust' }, h('strong', {}, 'Plan')), bicimle(oge.metin),
    acik ? h('div', { class: 'kart-alt' },
      h('button', { type: 'button', class: 'dugme ana', onclick: dene(() => gonder('Planı uygula.', { mod: 'sor' })) }, `${asistan(d.ajan).baslik} uygulasın`),
      digerleri(d.ajan).map(a => h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { await sec(a.ad, 'sor'); await gonder('Planı uygula.'); }) }, `${a.baslik} uygulasın`)),
      h('button', { type: 'button', class: 'dugme', onclick: () => el('mesaj').focus() }, 'Planı düzelt')) : null);
}
function degisenKarti(oge, tur, son) {
  const olcut = h('select', { 'aria-label': 'İnceleme ölçütü' },
    ['Genel', 'Hata riski', 'Test kapsamı', 'Performans', 'Erişilebilirlik'].map(ad => h('option', {}, ad)));
  return h('section', { class: 'kart', 'data-atla': 'fark' }, h('div', { class: 'kart-ust' },
    h('span', { class: 'durum' }, simge('tamam'), h('span', {}, h('strong', {}, oge.geri_alindi ? 'Geri alındı' : 'Değişti'), ' ', oge.sayi === 1 ? oge.dosyalar[0] : `${oge.sayi} dosya`)),
    oge.geri && !oge.geri_alindi ? h('button', { type: 'button', class: 'dugme', disabled: !!canli(), onclick: dene(() => geriAl(tur.no, son)) }, son ? 'Geri al' : 'Bu yanıttan öncesine dön') : null),
    oge.sayi > 1 ? h('div', { class: 'metin soluk' }, oge.dosyalar.join(', ') + (oge.sayi > oge.dosyalar.length ? ' …' : '')) : null,
    oge.silinen_gruplar?.length ? h('div', { class: 'metin soluk' }, 'Silinenler: ' + oge.silinen_gruplar.map(g => `${g.klasor}/ (${g.sayi}): ${g.dosyalar.join(', ')}`).join(' · ')) : null,
    son && !oge.geri_alindi && !canli() && digerleri(tur.ajan).length ? h('div', { class: 'kart-alt' }, h('span', { class: 'soluk' }, 'İkinci görüş al:'),
      olcut, digerleri(tur.ajan).map(a => h('button', { type: 'button', class: 'dugme', onclick: dene(() => incele(a.ad, olcut.value)) }, `${a.baslik} incelesin`))) : null);
}
const digerleri = ad => d.asistanlar.filter(a => a.kurulu && a.ad !== ad);
async function geriAl(tur, son) {
  if (!son && !confirm('Bu yanıttaki ve sonraki yanıtlardaki dosya değişiklikleri geri alınsın mı? Konuşma olduğu gibi kalır.')) return;
  await iste('geri_al', { no: d.no, tur });
}
const resimler = {};
function resimKarti(oge) {
  const img = h('img', { alt: 'Tarayıcının ekran görüntüsü' }), no = d.no;
  const al = async () => { resimler[oge.ad] = resimler[oge.ad] || (await iste('resim', { no, ad: oge.ad })).veri; img.src = resimler[oge.ad]; };
  al().catch(() => { img.alt = 'Ekran görüntüsü bulunamadı'; });
  return h('section', { class: 'kart', 'aria-label': 'Tarayıcı' }, h('div', { class: 'kart-ust' }, h('strong', {}, 'Tarayıcı')),
    h('button', { type: 'button', class: 'resim', 'aria-label': 'Ekran görüntüsünü büyüt veya küçült', onclick: e => e.currentTarget.classList.toggle('buyuk') }, img));
}
function ogeCiz(oge, tur, son) {
  if (oge.tur === 'metin') return bicimle(oge.metin);
  if (oge.tur === 'izin') return izinKarti(oge);
  if (oge.tur === 'resim') return resimKarti(oge);
  if (oge.tur === 'plan') return planKarti(oge, son && !tur.canli);
  return degisenKarti(oge, tur, son);
}
function sureMetni(sn) {
  if (sn == null || Number.isNaN(sn)) return '';
  if (sn < 60) return sn.toFixed(sn < 10 ? 1 : 0) + ' sn';
  return `${Math.floor(sn / 60)} dk ${Math.round(sn % 60)} sn`;
}
function turCiz(t, son, sira = 0) {
  const govde = h('div', {}, h('strong', {}, asistan(t.ajan).baslik), t.ogeler.map(o => ogeCiz(o, t, son)));
  if (t.canli) { if (!bekleyenVar(t)) govde.append(h('p', { class: 'soluk calisiyor' }, 'Çalışıyor…')); }
  else if (t.durum.startsWith('Hata')) govde.append(h('p', { class: 'hata', 'data-atla': 'hata' }, t.durum.replace('Hata · ', '')));
  else if (t.durum !== 'tamam') govde.append(h('p', { class: 'soluk' }, t.durum === 'Durduruldu' ? 'Durduruldu.' : 'Yanıt yarım kaldı. Devam etmesi için mesaj yazabilirsin.'));
  if (!t.canli) {
    const dosya = t.ogeler.find(o => o.tur === 'degisen')?.sayi || 0;
    const islem = t.ogeler.filter(o => o.tur === 'izin').length;
    const parcalar = [sira ? `Tur #${sira}` : '', t.model && t.model !== 'Varsayılan' ? t.model : '',
      t.sure != null ? sureMetni(t.sure) : '', islem ? `${islem} işlem` : '', dosya ? `${dosya} dosya` : ''].filter(Boolean);
    if (parcalar.length) govde.append(h('p', { class: 'soluk kucuk tur-bilgi' }, parcalar.join(' · ')));
  }
  if (son && !t.canli && t.durum === 'tamam' && t.ajan === d.ajan &&
      t.ogeler.reduce((n, o) => n + (o.metin?.length || 0), 0) >= 800) {
    govde.append(h('button', { type: 'button', class: 'dugme', title: 'Aynı asistandan üç satırlık özet iste',
      onclick: dene(() => gonder('Son yanıtını üç satırda özetle. Dosya değiştirme.')) }, 'Kısaca'));
  }
  if (t.kurtarma) govde.append(h('pre', { class: 'sar' }, t.kurtarma),
    h('button', { class: 'dugme', onclick: dene(async () => {
      await navigator.clipboard.writeText(t.kurtarma); uyar('Yanıt kopyalandı.');
    }) }, 'Kaydedilemeyen yanıtı kopyala'));
  if (son && !t.canli && t.durum.includes('kotası doldu')) {
    const uygun = digerleri(t.ajan).filter(a => !(d.kotalar[a.ad] || []).some(k => guncelKota(k) && k.kullanilan >= 100));
    if (uygun.length) govde.append(h('div', { class: 'alan' }, uygun.map(a =>
      h('button', { class: 'dugme', onclick: dene(async () => {
        await sec(a.ad, 'sor');
        if (!el('mesaj').value) { el('mesaj').value = 'Yarım kalan son isteği devral ve devam et.'; taslakSakla(); boyutla(); }
      }) }, a.baslik + ' ile devam et'))));
  }
  return [h('div', { class: 'ben' }, t.mesaj), h('div', { class: 'yanit' }, rozet(t.ajan), govde)];
}

// --- ekranlar ---
const arama = metin => metin.normalize('NFC').replace(/[Iİı]/g, 'i').toLowerCase();
function modelAra(modeller, metin) {
  const kisa = x => arama(x).replace(/[^\p{L}\p{N}]/gu, '');
  const soru = kisa(metin);
  return modeller.filter(m => kisa(m.ad).includes(soru) || kisa(m.baslik).includes(soru));
}
function projeEtiketi(p) {
  const ayni = d.projeler.filter(x => x.yol !== p.yol && arama(x.ad) === arama(p.ad));
  if (!ayni.length) return p.ad;
  const parcalar = yol => yol.split(/[\\/]/).filter(Boolean);
  const yol = parcalar(p.yol);
  for (let n = 1; n < yol.length; n++) {
    const son = yol.slice(-n).join('/');
    if (ayni.every(x => parcalar(x.yol).slice(-n).join('/') !== son)) return p.ad + ' · ' + son;
  }
  return p.ad + ' · ' + p.yol;
}
function kotaMetni(kotalar, simdi = Date.now()) {
  if (!kotalar?.length) return '';
  const saat = sn => new Date(sn * 1000).toLocaleString('tr-TR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  const satirlar = kotalar.map(k => {
    const kalan = k.ad + ' kalan %' + Math.max(0, 100 - k.kullanilan);
    if (!k.yenilenme) return kalan;
    const dk = Math.ceil((k.yenilenme * 1000 - simdi) / 60000);
    if (dk <= 0) return k.ad + ' yenilenme zamanı geçti, yeni veri bekleniyor';
    const sure = [Math.floor(dk / 1440) + ' gün', Math.floor(dk / 60) % 24 + ' sa', dk % 60 + ' dk']
      .filter(x => !x.startsWith('0 ')).join(' ');
    return kalan + ' · ' + saat(k.yenilenme) + ' (' + sure + ' sonra)';
  });
  if (kotalar[0].okundu) satirlar.push('Son bilgi ' + saat(kotalar[0].okundu));
  return satirlar.join(' · ');
}
const guncelKota = k => !k.yenilenme || k.yenilenme * 1000 > Date.now();
function kotaKurali(ajan) {
  const k = d.ayar?.kota?.[ajan] || {};
  return { esik: Number.isInteger(k.esik) ? k.esik : 20, davranis: k.davranis || 'uyar' };
}
function dusukKota(ajan) {
  const { esik } = kotaKurali(ajan);
  if (esik <= 0) return false;
  return (d.kotalar[ajan] || []).some(k => guncelKota(k) && Math.max(0, 100 - k.kullanilan) <= esik);
}
const altta = () => { const g = el('govde'); return g.scrollHeight - g.scrollTop - g.clientHeight <= 2; };
const alta = () => { el('govde').scrollTop = el('govde').scrollHeight; };

function listeCiz() {
  el('bitir').hidden = d.ekran !== 'sohbet' || !d.no || !['yarım', 'durduruldu', 'plan', 'yanıtladı', 'mesaj'].includes((d.sohbetler.find(x => x.no === d.no) || {}).hal);
  const kutu = el('sohbetler'), odak = document.activeElement && document.activeElement.dataset.no, p = proje();
  el('proje').replaceChildren(h('span', {}, p ? projeEtiketi(p) : 'Proje seç'), simge('asagi'));
  kutu.replaceChildren(...d.sohbetler.filter(s => s.yol === d.yol).map(s => {
    const baska = s.calisan && s.calisan !== s.ajan;
    const hal = baska ? `${asistan(s.calisan).baslik} ${s.hal === 'bekliyor' ? 'onay bekliyor' : s.hal}` : HAL[s.hal];
    const etiket = s.etiket && s.etiket !== 'genel' ? ` · #${s.etiket}` : '';
    return h('button', { type: 'button', class: 'sohbet', 'data-no': s.no, 'aria-current': d.ekran === 'sohbet' && s.no === d.no ? 'true' : null, onclick: dene(() => sohbetAc(s.no)) },
      h('span', { title: s.baslik }, s.baslik), h('span', { class: s.hal === 'bekliyor' ? 'bekliyor' : null }, `${asistan(s.ajan).baslik} · ${hal}${etiket}`));
  }));
  if (odak) { const e = kutu.querySelector(`[data-no="${odak}"]`); if (e) e.focus(); }
  for (const e of ['araclar', 'ayarlar']) if (d.ekran === e) el(e).setAttribute('aria-current', 'true'); else el(e).removeAttribute('aria-current');
}
function yazmaCiz() {
  const a = asistan(d.ajan), c = canli();
  el('yazma').hidden = d.ekran !== 'sohbet' || !d.yol;
  el('ajan').replaceChildren(rozet(d.ajan), h('strong', {}, a.baslik), simge('asagi'));
  el('ajan').setAttribute('aria-label', `Asistan: ${a.baslik}. Değiştir`);
  el('mod').replaceChildren(h('span', {}, h('span', { class: 'soluk' }, 'Mod: '), h('strong', {}, modAdi(d.mod)), d.ayar.tarayici ? h('span', { class: 'soluk' }, ' · Tarayıcı') : null), simge('asagi'));
  el('mod').setAttribute('aria-label', `Mod: ${modAdi(d.mod)}. Değiştir`);
  el('mesaj').placeholder = d.skill ? `/${d.skill} için not (isteğe bağlı)` : d.no ? `${a.baslik} için mesaj yaz` : 'Ne yapılmasını istediğini yaz';
  el('gonder').replaceChildren(simge(c ? 'dur' : 'gonder'));
  el('gonder').classList?.toggle('dur', !!c);
  el('gonder').setAttribute('aria-label', c ? 'Durdur' : 'Gönder');
  el('gonder').title = c ? 'Durdur' : 'Gönder';
  const bilgiler = [], son = d.sohbet && d.sohbet.turlar.at(-1);
  if (son && son.ajan !== d.ajan) {
    if (c && bekleyenVar(c)) bilgiler.push(`${asistan(son.ajan).baslik} onayını bekliyor, önce onu yanıtla.`);
    const ekler = d.sohbet.turlar.flatMap(t => t.ogeler).filter(o => o.tur === 'resim');
    if (ekler.length) bilgiler.push(`${ekler.length} ekran görüntüsü yeni asistana otomatik aktarılmaz.`);
    bilgiler.push(`Sonraki mesajını ${a.baslik} yanıtlar, bu sohbeti de görür.`);
  }
  if (d.eksik && d.eksik.ajan === d.ajan && d.eksik.no === d.no && d.eksik.adlar.length) bilgiler.push(`${a.baslik} şunları görmüyor: ${d.eksik.adlar.slice(0, 5).join(', ')}${d.eksik.adlar.length > 5 ? ' …' : ''}. Araçlar ekranından bakabilirsin.`);
  if (d.skill) bilgiler.push(`/${d.skill} çalışacak. Vazgeçmek için Esc.`);
  if (dusukKota(d.ajan)) {
    const { esik, davranis } = kotaKurali(d.ajan);
    const ek = davranis === 'dur' ? ' · Gönderim engellenir' : davranis === 'oner' ? ' · Göndermeden önce sorulur' : '';
    bilgiler.push(`Düşük kota (eşik %${esik}${ek}): ${kotaMetni(d.kotalar[d.ajan])}`);
  }
  el('bilgi').textContent = bilgiler.join(' '); el('bilgi').hidden = !bilgiler.length;
}
let durumSira = 0;
async function durumYukle() {
  const no = d.no, sira = ++durumSira;
  if (!no) return;
  try {
    const bilgi = await iste('durum_satiri', { no });
    if (sira !== durumSira || d.no !== no) return;
    d.satir = { no, ...bilgi };
    durumCiz();
  } catch { /* Git bilgisi olmadan da sohbet çalışır. */ }
}
function gorunumUygula(g = d.ayar?.gorunum) {
  const kok = document.documentElement;
  if (!kok || !g) return;
  kok.setAttribute('data-yazi', g.yazi || 'normal');
  kok.setAttribute('data-satir', g.satir || 'normal');
  kok.setAttribute('data-karsitlik', g.karsitlik ? '1' : '0');
}
const TEMALAR = [['sistem', 'Tema: Sistem', 'sistem'], ['acik', 'Tema: Açık', 'gunes'], ['koyu', 'Tema: Koyu', 'ay']];
function temaOku() {
  const v = typeof localStorage !== 'undefined' ? localStorage.getItem('tema') : null;
  return v === 'acik' || v === 'koyu' ? v : 'sistem';
}
function temaUygula(secim = temaOku()) {
  const deger = secim === 'acik' || secim === 'koyu' ? secim : 'sistem';
  if (typeof localStorage !== 'undefined') localStorage.setItem('tema', deger);
  const kok = document.documentElement;
  if (kok) {
    if (deger === 'sistem') kok.removeAttribute?.('data-tema');
    else kok.setAttribute('data-tema', deger);
  }
  const dugme = el('tema');
  if (dugme) {
    const [, etiket, ikon] = TEMALAR.find(([k]) => k === deger) || TEMALAR[0];
    dugme.replaceChildren(simge(ikon));
    dugme.setAttribute('aria-label', etiket);
    dugme.title = `${etiket} · Değiştirmek için tıkla`;
  }
}
function hataOzetiCiz() {
  const kutu = el('hata-ozeti'), hta = d.satir?.no === d.no ? d.satir.son_hata : null;
  if (d.ekran !== 'sohbet' || !d.no || !hta?.cikti || d.gizliHata === hta.zaman) { kutu.hidden = true; return; }
  kutu.hidden = false;
  kutu.replaceChildren(
    h('div', { class: 'kart-ust' },
      h('strong', {}, `Son hata · ${hta.komut}`),
      h('span', { class: 'soluk kucuk' }, hta.sure != null ? sureMetni(hta.sure) : '')),
    h('pre', { class: 'sar' }, hta.cikti),
    h('div', { class: 'kart-alt' },
      h('button', { type: 'button', class: 'dugme ana kucuk-dugme', onclick: () => {
        const ek = `Son hata (${hta.komut}):\n\`\`\`\n${hta.cikti}\n\`\`\`\n`;
        const m = el('mesaj');
        m.value = (m.value ? m.value.trimEnd() + '\n\n' : '') + ek;
        taslakSakla(); boyutla(); m.focus();
      } }, 'Hatayı mesaja ekle'),
      h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => { d.gizliHata = hta.zaman; kutu.hidden = true; } }, 'Gizle')));
}
function durumCiz() {
  if (!d.no || d.ekran !== 'sohbet') return;
  const b = d.satir?.no === d.no ? d.satir : {};
  const k = (d.kotalar[d.ajan] || []).filter(guncelKota);
  const ozet = b.test_ozeti;
  const testMetin = ozet && (ozet.basarili || ozet.basarisiz)
    ? [ozet.basarili ? `✓ ${ozet.basarili.komut} (${sureMetni(ozet.basarili.sure)})` : '',
       ozet.basarisiz ? `✗ ${ozet.basarisiz.komut} (${sureMetni(ozet.basarisiz.sure)})` : ''].filter(Boolean).join(' · ')
    : (b.test ? 'Test ' + b.test : '');
  const metin = [asistan(d.ajan).baslik, b.dal, b.sayi != null ? b.sayi + ' değişen dosya' : '',
    testMetin, ...k.map(x => x.ad + ' %' + Math.max(0, 100 - x.kullanilan) + ' kaldı')].filter(Boolean).join(' · ');
  el('alt').textContent = metin; el('alt').title = metin;
  hataOzetiCiz();
}
function atlamaCubugu(turlar) {
  let onay = 0, hata = 0, fark = 0;
  for (const t of turlar) {
    if (t.durum?.startsWith('Hata')) hata++;
    for (const o of t.ogeler || []) {
      if (o.tur === 'izin') onay++;
      if (o.tur === 'degisen') fark++;
    }
  }
  const ogeler = [['onay', 'Onaylar', onay], ['hata', 'Hatalar', hata], ['fark', 'Farklar', fark]].filter(([, , n]) => n > 0);
  if (!ogeler.length) return null;
  const sira = { onay: -1, hata: -1, fark: -1 };
  return h('div', { class: 'atlama-cubugu', role: 'navigation', 'aria-label': 'Sohbet içi atlama' },
    ogeler.map(([tur, ad, n]) => h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => {
      const hedefler = [...(el('icerik').querySelectorAll?.(`[data-atla="${tur}"]`) || [])];
      if (!hedefler.length) return;
      sira[tur] = (sira[tur] + 1) % hedefler.length;
      hedefler[sira[tur]].scrollIntoView?.({ behavior: 'smooth', block: 'center' });
    } }, `${ad} (${n})`)));
}
function govdeCiz(kaydir) {
  el('alinti').hidden = true;
  const s = d.sohbet, kutu = el('icerik'), alttaydi = altta(), ust = el('govde').scrollTop, p = proje();
  kutu.className = d.ekran === 'araclar' ? 'genis' : '';
  el('sil').hidden = d.ekran !== 'sohbet' || !d.no;
  el('aktar').hidden = el('sil').hidden;
  if (d.ekran === 'araclar') return araclarCiz();
  if (d.ekran === 'ayarlar') return ayarlarCiz();
  if (d.ekran === 'devral') return devralCiz();
  if (!d.no) {
    el('baslik').textContent = 'Yeni sohbet';
    el('alt').textContent = d.yol || '';
    kutu.replaceChildren(h('h2', {}, p ? `${p.ad} projesinde ne yapalım?` : 'Hangi projede çalışalım?'),
      ...(p && !d.sohbetler.length ? [h('div', { class: 'ornekler' }, ['Projenin yapısını özetle.', 'Testleri nasıl çalıştırabilirim?'].map(ornek =>
        h('button', { type: 'button', class: 'dugme ornek-dugme', onclick: () => {
          if (el('mesaj').value.trim()) return el('mesaj').focus();
          el('mesaj').value = ornek; taslakSakla(); boyutla(); el('mesaj').focus();
        } }, ornek)))] : []),
      ...(p ? [] : [h('div', {}, h('button', { type: 'button', class: 'dugme ana', onclick: e => { e.stopPropagation(); document.body.classList.add('yan-acik'); el('proje').click(); } }, 'Proje seç'))]), ...bekleyenCiz());
    return;
  }
  el('baslik').textContent = s.baslik;
  durumCiz();
  const gecisler = s.turlar.flatMap((t, i) => i && s.turlar[i - 1].ajan !== t.ajan
    ? [h('li', {}, `${i + 1}. istek · ${asistan(s.turlar[i - 1].ajan).baslik} → ${asistan(t.ajan).baslik} · ${t.mesaj.slice(0, 70)}`)] : []);
  const atla = atlamaCubugu(s.turlar);
  const gorunenSinir = d.gorunenSinir || 80;
  const baslangic = s.turlar.length > gorunenSinir ? s.turlar.length - gorunenSinir : 0;
  const gorunenTurlar = s.turlar.slice(baslangic);
  const oncekiDugme = baslangic > 0 ? [h('button', { type: 'button', class: 'dugme', onclick: () => { d.gorunenSinir = gorunenSinir + 80; govdeCiz(); } }, `Önceki ${baslangic} mesajı göster`)] : [];
  kutu.replaceChildren(...(atla ? [atla] : []), ...(gecisler.length ? [h('details', {}, h('summary', {}, 'Devir geçmişi · ' + gecisler.length), h('ol', {}, gecisler))] : []), ...oncekiDugme, ...gorunenTurlar.flatMap((t, i) => turCiz(t, baslangic + i === s.turlar.length - 1, baslangic + i + 1)));
  if (!canli() && s.turlar.at(-1)?.ajan !== d.ajan && d.ozet?.no === d.no) {
    const satirlar = [...(d.ozet.satirlar || []), ...(d.ozet.devredilmeyen || [])];
    if (d.ozet.baglam?.toplam) {
      const b = d.ozet.baglam;
      satirlar.push(`Aktarılacak bağlam: ${b.aktarilan} / ${b.toplam} karakter` + (b.kirpildi ? ` (${b.kirpilan} karakter kırpılır)` : ''));
    }
    if (satirlar.length) kutu.append(h('details', { open: true }, h('summary', {}, 'Devir özeti'),
      h('pre', { class: 'sar' }, satirlar.join('\n'))));
  }
  if (kaydir || alttaydi) alta(); else el('govde').scrollTop = ust;
}
const ciz = kaydir => { listeCiz(); yazmaCiz(); govdeCiz(kaydir); };

const DURUM = { connected: 'Hazır', ready: 'Hazır', 'hazır': 'Hazır', yok: 'Yok', 'needs-auth': 'Giriş gerekli', notLoggedIn: 'Giriş gerekli', failed: 'Bağlanamadı', pending: 'Bağlanıyor', starting: 'Bağlanıyor', disabled: 'Kapalı' };
function araclarCiz() {
  const v = d.araclar, kutu = el('icerik'), p = proje();
  el('baslik').textContent = 'Araçlar';
  el('alt').textContent = `Asistanların ${p ? p.ad : 'bu'} projesinde kullanabildikleri`;
  if (!v) return kutu.replaceChildren(h('p', { class: 'soluk calisiyor', role: 'status' }, 'Asistanlara soruluyor, birkaç saniye sürebilir.'));
  const hucre = x => {
    const ad = x == null ? 'Bilinmiyor' : DURUM[x] || x;
    return h('td', { class: ad === 'Hazır' ? null : 'soluk' }, ad === 'Hazır' ? h('span', { class: 'durum' }, simge('tamam'), ad) : ad);
  };
  const tablo = (baslik, satirlar) => h('section', {}, h('h2', {}, baslik), satirlar.length ? h('div', { class: 'tablo', tabindex: '0', role: 'group', 'aria-label': baslik }, h('table', {},
    h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Ad'), d.asistanlar.map(a => h('th', { scope: 'col' }, a.baslik)))),
    h('tbody', {}, satirlar.map(s => h('tr', {}, h('th', { scope: 'row' }, h('strong', {}, s.ad), h('span', { class: 'aciklama', title: s.aciklama }, s.aciklama)),
      d.asistanlar.map(a => hucre(s.asistanlar[a.ad]))))))) : h('p', { class: 'soluk' }, 'Bu projede yok.'));
  const kutuphane = v.kutuphane.length ? h('section', {}, h('h2', {}, 'Skill kütüphanem'), h('p', { class: 'soluk kucuk' }, 'Bu projede açık olanlar. Kapatınca kütüphaneden silinmez. Codex ve Antigravity ortak klasör kullanabilir.'),
    h('div', { class: 'tablo', tabindex: '0', role: 'group', 'aria-label': 'Skill kütüphanem' }, h('table', {}, h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Ad'), d.asistanlar.map(a => h('th', { scope: 'col' }, a.baslik)))),
      h('tbody', {}, v.kutuphane.map(s => h('tr', {}, h('th', { scope: 'row' }, h('strong', {}, s.ad), h('span', { class: 'aciklama', title: s.aciklama }, s.aciklama)),
        d.asistanlar.map(a => h('td', {}, a.ad in s.asistanlar ? acKapa(s.asistanlar[a.ad], `${s.ad}, ${a.baslik}`, async acik => { Object.assign(v, await iste('skill_ac', { yol: d.yol, ad: s.ad, ajan: a.ad, acik })); araclarCiz(); }) : '')))))))) : null;
  const ortak = Object.entries(v.ortak_mcp), ad = h('input', { class: 'girdi', 'aria-label': 'Sunucu adı', placeholder: 'ad' }), url = h('input', { class: 'girdi', 'aria-label': 'Sunucu adresi', placeholder: 'https://…/mcp' });
  const mcpYaz = async veri => { Object.assign(v, await iste('mcp_yaz', veri)); araclarCiz(); };
  const ortakBolum = h('section', { class: 'bolum' }, h('h2', {}, 'Bütün asistanlarda MCP'), h('p', { class: 'soluk kucuk' }, 'Yalnızca bu pencereden açılan sohbetlere bağlanır. Her kullanımı sorulur. Giriş veya anahtar isteyen sunucuyu asistanın kendi ayarından ekle.'),
    h('div', { class: 'liste' }, h('div', { class: 'is' }, h('div', {}, h('strong', {}, 'Tarayıcı'), h('span', { class: 'soluk' }, 'Siteyi ayrı bir profilde açıp dener. Node.js ister, ilk kullanımda indirilir.')), acKapa(d.ayar.tarayici, 'Tarayıcı', tarayiciAc)),
      ortak.map(([a, m]) => h('div', { class: 'is' }, h('div', {}, h('strong', {}, a), h('span', { class: 'soluk' }, m.url)), acKapa(m.acik, a, acik => mcpYaz({ ad: a, acik })),
        h('button', { type: 'button', class: 'dugme', onclick: dene(() => mcpYaz({ ad: a, sil: true })) }, 'Kaldır')))),
    h('div', { class: 'alan' }, ad, url, h('button', { type: 'button', class: 'dugme', onclick: dene(() => mcpYaz({ ad: ad.value.trim(), url: url.value.trim() })) }, 'Ekle')));
  kutu.replaceChildren(kutuphane || '', ortakBolum, ...Object.entries(v.hatalar).map(([a, m]) => h('p', { class: 'hata' }, `${asistan(a).baslik}: ${m}`)), tablo('Asistanların gördüğü skill’ler', v.skill), tablo('Asistanların kendi MCP sunucuları', v.mcp),
    h('div', {}, h('button', { type: 'button', class: 'dugme', onclick: dene(() => araclarYukle(true)) }, 'Yeniden sor')));
}
const acKapa = (acik, ad, is) => h('button', { type: 'button', class: 'anahtar', role: 'switch', 'aria-checked': String(!!acik), 'aria-label': ad, onclick: dene(() => is(!acik)) }, acik ? 'Açık' : 'Kapalı');
async function tarayiciAc(acik) { d.ayar = await iste('ayar_yaz', { tarayici: acik }); ciz(); }

// --- yarım kalan işler ve devralma ---
const ACIL = ['bekliyor', 'plan', 'durduruldu', 'yarım'];
const projeAdi = yol => (d.projeler.find(p => p.yol === yol) || {}).ad || yol.split(/[\\/]/).pop();
function bekleyenCiz() {
  const sonuc = [], b = d.bekleyen;
  const isler = d.sohbetler.filter(s => ACIL.includes(s.hal)).sort((x, y) => ACIL.indexOf(x.hal) - ACIL.indexOf(y.hal));
  const satir = (ajan, baslik, alt, dugme, is) => h('div', { class: 'is' }, rozet(ajan), h('div', {}, h('strong', {}, baslik), h('span', { class: 'soluk' }, alt)), h('button', { type: 'button', class: 'dugme', onclick: dene(is) }, dugme));
  const satirlar = [...isler.map(s => satir(s.calisan || s.ajan, s.baslik, `${projeAdi(s.yol)} · ${asistan(s.calisan || s.ajan).baslik} ${HAL[s.hal]}`, s.hal === 'bekliyor' ? 'Yanıtla' : 'Devam et', () => sohbetAc(s.no))),
    ...(b ? b.isler : []).map(i => satir(i.ajan, i.baslik, `${i.yol} · ${i.kart} ${i.durum === 'aktif' ? 'üzerinde' : 'yarım bıraktı'} · ${i.yas}${i.kime ? ` · ${i.kime} için bırakıldı` : ''}`, i.yol === d.yol ? 'Devral' : 'Klasörde devral', () => devralAc(i)))];
  if (satirlar.length) sonuc.push(h('section', {}, h('h2', {}, 'Yarım kalan işler'), h('div', { class: 'liste' }, satirlar)));
  if (b && b.projeler.length) sonuc.push(h('section', {}, h('h2', {}, 'Projeler'), h('div', { class: 'liste' }, b.projeler.map(p => h('div', { class: 'is' }, h('div', {}, h('strong', {}, p.ad),
    h('span', { class: p.satirlar.some(x => x[0] === 3) ? 'sorun kucuk' : 'soluk' }, [p.dal, ...p.satirlar.slice(0, 2).map(x => x[1])].filter(Boolean).join(' · ') + (p.satirlar.length > 2 ? ` · ${p.satirlar.length - 2} not daha` : ''))),
    b.isler.filter(i => i.yol === p.yol).map(i => h('button', { type: 'button', class: 'dugme',
      title: i.baslik, onclick: dene(() => devralAc(i)) }, 'Devral · ' + i.kart)),
    p.yol === d.yol ? null : h('button', { type: 'button', class: 'dugme', onclick: () => projeSec(p.yol) }, 'Aç'))))));
  else if (!b) sonuc.push(h('p', { class: 'soluk calisiyor' }, 'Projelere bakılıyor…'));
  return sonuc;
}
let bekleyenIstek = false;
async function bekleyenYukle() {
  if (bekleyenIstek) return;
  bekleyenIstek = true;
  try { d.bekleyen = await iste('bekleyenler'); } catch { d.bekleyen = d.bekleyen || { isler: [], projeler: [] }; } finally { bekleyenIstek = false; }
  if (d.ekran === 'sohbet' && !d.no) govdeCiz();
}
async function devralAc(is) {
  const o = await iste('devral_onizle', { yol: is.yol, kart: is.kart });
  taslakSakla();
  const uygun = d.asistanlar.filter(a => a.kurulu);
  Object.assign(d, { no: null, sohbet: null, ekran: 'devral', devir: { ...is, ...o, gizle: new Set(), ajan: (uygun.find(a => a.ad === is.kime) || uygun.find(a => a.ad !== is.ajan) || uygun[0] || {}).ad, ek: '' } });
  ciz(); el('govde').scrollTop = 0; el('govde').focus();
}
function devralCiz() {
  const v = d.devir, ek = h('textarea', { class: 'girdi', rows: '2', id: 'devir-ek', placeholder: 'İsteğe bağlı' });
  ek.value = v.ek; ek.oninput = () => { v.ek = ek.value; };
  let metin = v.duzenlenen ?? v.metin;
  if (v.duzenlenen == null) {
    for (const yol of v.yollar) if (v.gizle.has(yol)) metin = metin.replaceAll(yol, '[çıkarıldı]');
  }
  const metinKutu = h('textarea', { class: 'girdi', rows: '6', 'aria-label': 'Devir paketi metni' });
  metinKutu.value = metin;
  metinKutu.oninput = () => { v.duzenlenen = metinKutu.value; };
  el('baslik').textContent = 'İşi devral'; el('alt').textContent = `${projeAdi(v.yol)} · ${v.dal}`;
  el('icerik').replaceChildren(h('h2', {}, v.baslik), v.uyari ? h('p', { class: 'sorun' }, v.uyari) : '',
    h('section', { class: 'bolum' }, h('h2', {}, 'Kim devam etsin?'), h('div', { class: 'alan', role: 'group', 'aria-label': 'Asistan' }, d.asistanlar.map(a => h('button', { type: 'button', class: 'dugme' + (a.ad === v.ajan ? ' ana' : ''), 'aria-pressed': String(a.ad === v.ajan), disabled: !a.kurulu, onclick: () => { v.ajan = a.ad; devralCiz(); } }, a.baslik)))),
    h('section', { class: 'bolum' }, h('h2', {}, 'Bunları bilerek başlayacak (düzenlenebilir)'), metinKutu,
      v.yollar.length ? h('details', { open: v.gizle.size > 0 }, h('summary', {}, 'Özetten dosya yolu çıkar'),
        v.yollar.map(yol => h('div', {}, h('label', {}, h('input', { type: 'checkbox', checked: v.gizle.has(yol),
          onchange: e => { v.duzenlenen = null; if (e.target.checked) v.gizle.add(yol); else v.gizle.delete(yol); devralCiz(); } }), ' ' + yol)))) : null),
    h('div', { class: 'bolum' }, h('label', { for: 'devir-ek' }, h('strong', {}, 'Eklemek istediğin not')), ek),
    h('div', { class: 'alan' }, h('button', { type: 'button', class: 'dugme ana', onclick: dene(async () => {
      const s = await iste('devral', { yol: v.yol, kart: v.kart, ajan: v.ajan, mod: d.ayar.mod, ek: v.ek, gizle: [...v.gizle], onizleme: v.metin, metin: v.duzenlenen });
      d.projeler = (await iste('acilis')).projeler; d.yol = v.yol; d.bekleyen = null; await sohbetAc(s.no);
    }) }, `${asistan(v.ajan).baslik} devralsın`), h('button', { type: 'button', class: 'dugme', onclick: yeni }, 'Vazgeç')));
}

// --- ayarlar ---
async function ayarlarAc() {
  taslakSakla(); d.ekran = 'ayarlar'; d.durumlar = null; document.body.classList.remove('yan-acik'); ciz(); el('govde').scrollTop = 0;
  d.durumlar = (await iste('asistan_durumu')).asistanlar;
  if (d.ekran === 'ayarlar') ciz();
}
function modelKotaGrupla(modeller) {
  const harita = new Map();
  for (const m of modeller) {
    const ad = (m.ad || '').toLowerCase();
    const grup = m.grup || (ad.includes('opus') ? 'Opus kotası' : ad.includes('sonnet') ? 'Sonnet kotası' :
      ad.includes('haiku') ? 'Haiku kotası' : /^(gpt-|o1|o3|o4|codex)/.test(ad) ? 'OpenAI / Codex kotası' :
      ad.includes('gemini') ? 'Gemini kotası' : 'Diğer modeller');
    if (!harita.has(grup)) harita.set(grup, []);
    harita.get(grup).push(m);
  }
  return [...harita.entries()].map(([grup, liste]) => ({ grup, modeller: liste }));
}
const modelListesi = {};
function ayarlarCiz() {
  el('baslik').textContent = 'Ayarlar'; el('alt').textContent = 'Bu bilgisayardaki bütün projeler için';
  const yaz = async veri => { d.ayar = await iste('ayar_yaz', veri); gorunumUygula(); ciz(); };
  const secim = (ad, deger, secenekler, is) => { const s = h('select', { 'aria-label': ad, onchange: dene(() => is(s.value)) }, secenekler.map(([k, b]) => h('option', { value: k, selected: k === deger }, b))); return s; };
  const modelSec = (a, o, m, modeller) => {
    const ad = a.baslik + ' modeli';
    const sec = h('select', { 'aria-label': ad, onchange: dene(() => yaz({ ajan: a.ad, model: sec.value, efor: o.efor })) });
    const gruplar = m?.length ? modelKotaGrupla(m) : null;
    if (gruplar) {
      sec.append(h('option', { value: '', selected: !o.model }, 'Varsayılan model'));
      for (const g of gruplar) {
        sec.append(h('optgroup', { label: g.grup }, g.modeller.map(k => h('option', { value: k.ad, selected: k.ad === o.model }, k.baslik))));
      }
      if (o.model && !m.some(k => k.ad === o.model)) {
        sec.append(h('option', { value: o.model, selected: true }, o.model + ' (kaldırılmış)'));
      }
    } else {
      for (const [k, b] of modeller) sec.append(h('option', { value: k, selected: k === (o.model || '') }, b));
    }
    if (!m?.length) return sec;
    const ara = h('input', { type: 'search', placeholder: 'Model ara', 'aria-label': ad + ' ara' });
    const sayi = h('small', { role: 'status' });
    ara.oninput = () => {
      const bulunan = new Set(modelAra(m, ara.value).map(x => x.ad));
      for (const opt of sec.options || []) opt.hidden = !!opt.value && !bulunan.has(opt.value);
      sayi.textContent = ara.value ? (bulunan.size ? bulunan.size + ' model' : 'Eşleşme yok') : '';
    };
    const kaldirildi = o.model && !m.some(k => k.ad === o.model)
      ? h('p', { class: 'sorun kucuk' }, `Seçili model (${o.model}) artık listede yok; otomatik değiştirilmedi. Aşağıdan yeni model seç.`)
      : null;
    return h('div', { class: 'model-secimi' }, kaldirildi, ara, sec, sayi);
  };
  const satirlar = d.asistanlar.map(a => {
    const x = (d.durumlar || []).find(k => k.ad === a.ad), o = d.ayar.asistan[a.ad] || {}, m = modelListesi[a.ad];
    const k = kotaKurali(a.ad);
    const durum = !d.durumlar ? 'Bakılıyor…' : !x.kurulu ? 'Bu bilgisayarda kurulu değil' : x.surum ? `Kurulu · ${x.surum}${x.surum === x.denenen ? '' : ` · izinler ${x.denenen} sürümünde denendi`}` : 'Kurulu';
    const modeller = [['', 'Varsayılan model'], ...(m || []).map(k => [k.ad, k.baslik])];
    if (o.model && !m?.some(k => k.ad === o.model)) {
      modeller.push([o.model, o.model + (m?.length ? ' (listede yok)' : '')]);
    }
    const esikler = [['0', 'Kota uyarısı kapalı'], ['10', 'Düşük kota: %10'], ['20', 'Düşük kota: %20'],
      ['30', 'Düşük kota: %30'], ['40', 'Düşük kota: %40'], ['50', 'Düşük kota: %50']];
    if (!esikler.some(([v]) => Number(v) === k.esik)) esikler.push([String(k.esik), `Düşük kota: %${k.esik}`]);
    const davranisSec = secim(`${a.baslik} eşik sonrası davranış`, k.davranis,
      [['uyar', 'Eşikte: Yalnızca uyar'], ['oner', 'Eşikte: Sor ve asistan öner'], ['dur', 'Eşikte: Gönderimi engelle']],
      kota_davranis => yaz({ ajan: a.ad, kota_davranis }));
    davranisSec.disabled = k.esik === 0;
    return h('div', { class: 'is' }, rozet(a.ad), h('div', {}, h('strong', {}, a.baslik), h('span', { class: 'soluk' }, durum),
      x && x.kurulu ? h('div', { class: 'alan' }, modelSec(a, o, m, modeller),
        h('button', { type: 'button', class: 'dugme', onclick: dene(async e => { e.target.disabled = true; e.target.textContent = 'Soruluyor…'; try { modelListesi[a.ad] = (await iste('modeller', { ajan: a.ad })).modeller; } finally { ciz(); } }) }, m ? 'Modelleri yenile' : 'Modelleri göster'),
        x.eforlar.length ? secim(`${a.baslik} düşünme düzeyi`, o.efor || '', [['', 'Varsayılan düşünme'], ...x.eforlar.map(k => [k, `Düşünme: ${k}`])], efor => yaz({ ajan: a.ad, model: o.model, efor })) : null) : null,
      h('div', { class: 'alan' },
        secim(`${a.baslik} düşük kota eşiği`, String(k.esik), esikler, v => yaz({ ajan: a.ad, kota_esik: Number(v) })),
        davranisSec)));
  });
  el('icerik').replaceChildren(d.yeniSurum ? h('p', { class: 'sorun' }, d.yeniSurum) : '',
    h('section', { class: 'bolum' }, h('h2', {}, 'Asistanlar'), h('div', { class: 'liste' }, satirlar)),
    h('section', { class: 'bolum' }, h('h2', {}, 'Görünüm'),
      h('div', { class: 'alan' },
        secim('Tema', temaOku(), TEMALAR.map(([k, b]) => [k, b]), v => { temaUygula(v); }),
        secim('Yazı boyu', d.ayar.gorunum?.yazi || 'normal', [['kucuk', 'Yazı: Küçük'], ['normal', 'Yazı: Normal'], ['buyuk', 'Yazı: Büyük']], yazi => yaz({ gorunum: { yazi } })),
        secim('Satır aralığı', d.ayar.gorunum?.satir || 'normal', [['sikisik', 'Satır: Sıkışık'], ['normal', 'Satır: Normal'], ['rahat', 'Satır: Rahat']], satir => yaz({ gorunum: { satir } })),
        h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: !!d.ayar.gorunum?.karsitlik, onchange: dene(e => yaz({ gorunum: { karsitlik: e.target.checked } })) }), 'Yüksek karşıtlık'),
        h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: !!d.ayar.bildirim, onchange: dene(async e => {
          if (e.target.checked && typeof Notification !== 'undefined' && Notification.permission === 'default') await Notification.requestPermission();
          await yaz({ bildirim: e.target.checked });
        }) }), 'Masaüstü bildirimi'))),
    h('section', { class: 'bolum' }, h('h2', {}, 'Kayıtlı istemler'),
      h('div', { class: 'liste' }, (d.ayar.istemler || []).map(x => h('div', { class: 'is' }, h('div', {}, h('strong', {}, x.ad), h('span', { class: 'soluk' }, x.metin.slice(0, 80))),
        h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: dene(async () => { d.ayar.istemler = (await iste('istem_yaz', { ad: x.ad, sil: true })).istemler; ciz(); }) }, 'Sil')))),
      h('div', { class: 'alan' },
        h('button', { type: 'button', class: 'dugme', onclick: dene(async () => {
          const ad = prompt('İstem adı:'); if (!ad) return;
          const metin = prompt('İstem metni:'); if (!metin) return;
          d.ayar.istemler = (await iste('istem_yaz', { ad, metin })).istemler; ciz();
        }) }, 'Yeni istem ekle'))),
    h('section', { class: 'bolum' }, h('h2', {}, 'Yeni sohbetin modu'), h('div', {}, secim('Yeni sohbetin modu', d.ayar.mod, d.modlar.filter(m => m.ad !== 'otomatik').map(m => [m.ad, m.baslik]), mod => yaz({ mod }))),
      h('p', { class: 'soluk kucuk' }, 'Otomatik varsayılan yapılamaz, her sohbette ayrıca seçilir.')),
    h('section', { class: 'bolum' }, h('h2', {}, 'Kayıtlar'), h('p', { class: 'soluk kucuk' }, 'Sohbetler bu bilgisayarda şifrelenmeden saklanır. Tek bir sohbeti kendi sayfasındaki çöp kutusuyla silebilirsin.'),
      h('div', { class: 'alan' }, secim('Saklama süresi', String(d.ayar.saklama_gun || 0),
        [['0', 'Saklama: Sınırsız'], ['7', 'Saklama: 7 gün'], ['30', 'Saklama: 30 gün'], ['90', 'Saklama: 90 gün'], ['365', 'Saklama: 365 gün']],
        v => yaz({ saklama_gun: Number(v) }))),
      h('div', {}, h('button', { type: 'button', class: 'dugme', disabled: !d.sohbetler.length, onclick: dene(async () => {
        const sec = (await iste('liste')).sohbetler.filter(s => !s.calisan);
        if (!sec.length) return uyar('Silinebilecek sohbet yok.');
        if (!confirm(`${new Set(sec.map(s => s.yol)).size} projeden ${sec.length} sohbet silinsin mi? Geri getirilemez. Çalışan sohbetler ve proje dosyaları korunur.`)) return;
        await iste('hepsini_sil', { secilen: sec.map(s => s.no) });
        for (const s of sec) delete d.taslak[s.no];
        Object.assign(d, { no: null, sohbet: null }, await iste('liste')); taslakYukle(); ciz();
      }) }, 'Bütün sohbetleri sil'))));
}

// --- işlemler ---
function boyutla() { const m = el('mesaj'); m.style.height = 'auto'; m.style.height = Math.min(m.scrollHeight, 220) + 'px'; }
let sira = Promise.resolve(), gonderiliyor = false;
function taslakSakla() {
  const ad = String(d.no || d.yol), metin = el('mesaj').value;
  if (!d.yol || d.ekran !== 'sohbet' || (d.taslak[ad]?.metin || '') === metin) return;
  const istek = crypto.randomUUID();
  d.taslak[ad] = { metin, istek };
  sira = sira.then(() => {
    if (d.taslak[ad]?.istek === istek) return iste('taslak_yaz', { ad, metin, istek });
  }).catch(() => uyar('Taslak kaydedilemedi. Pencereyi kapatmadan metni kopyala.'));
}
function taslakYukle() { el('mesaj').value = d.taslak[d.no || d.yol]?.metin || ''; boyutla(); }

async function sohbetAc(no) {
  const s = await iste('sohbet', { no });
  taslakSakla();
  Object.assign(d, { no, sohbet: s, ajan: s.ajan, mod: s.mod, yol: s.yol, ekran: 'sohbet' });
  d.skill = null; soruKapat();
  if (s.kota.length) d.kotalar[s.ajan] = s.kota;
  document.body.classList.remove('yan-acik');
  taslakYukle(); ciz(true); boyutla(); el('mesaj').focus();
  if (s.turlar.at(-1)?.ajan !== d.ajan) ozetYukle(no);
  durumYukle();
}
function yeni() {
  taslakSakla();
  Object.assign(d, { no: null, sohbet: null, ekran: 'sohbet', mod: asistan(d.ajan).modlar.includes(d.ayar.mod) ? d.ayar.mod : 'sor', skill: null });
  soruKapat(); bekleyenYukle();
  if (!asistan(d.ajan).kurulu) d.ajan = (d.asistanlar.find(a => a.kurulu) || d.asistanlar[0]).ad;
  document.body.classList.remove('yan-acik');
  uyar(); taslakYukle(); ciz(); boyutla(); el('mesaj').focus();
}
async function tazele() {
  if (!d.no) return;
  const no = d.no, s = await iste('sohbet', { no });
  if (d.no !== no || s.olayNo < d.sohbet?.olayNo) return;
  d.sohbet = s;
  if (!canli()) durumYukle();
  if (d.ekran === 'sohbet') ciz();
}
async function gonder(mesaj, ek = {}) {
  if (canli()) throw new Error('Asistan hâlâ çalışıyor. Önce durdur ya da bitmesini bekle.');
  if (gonderiliyor) return;
  const ad = d.no || d.yol;
  const anahtar = JSON.stringify([ad, mesaj, d.skill, d.ajan, d.mod]);
  if (d.sonIstek?.anahtar !== anahtar) {
    const taslak = d.taslak[ad];
    const id = taslak?.metin.trim() === mesaj && taslak.istek ? taslak.istek : crypto.randomUUID();
    d.sonIstek = { anahtar, id };
  }
  const veri = { mesaj, no: d.no, yol: d.yol, ajan: d.ajan, mod: d.mod, skill: d.skill, ...ek, istek: d.sonIstek.id };
  gonderiliyor = true;
  let y;
  try { await sira; y = await iste('gonder', veri); }
  finally { gonderiliyor = false; }
  if (ad !== (d.no || d.yol)) return;
  if (y.sor) return sor(y.sor, secim => {
    if (y.sor.tur === 'kota') {
      if (secim === 'devam') return gonder(mesaj, { ...ek, kota_onay: true });
      if (secim.startsWith('ajan:')) return sec(secim.slice(5), d.mod).then(() => gonder(mesaj, ek));
    }
    return gonder(mesaj, { ...ek, yer: secim });
  });
  soruKapat(); d.skill = null;
  if (ek.yer === 'kopya') d.projeler = (await iste('acilis')).projeler;
  await gonderildi(y.no, veri.istek);
  d.sonIstek = null;
}
async function incele(ajan, olcut) {
  const y = await iste('incele', { no: d.no, ajan, olcut });
  await gonderildi(y.no);
}
function soruKapat() { el('soru').hidden = true; }
function sor(soru, is) {
  el('soru').replaceChildren(h('p', {}, soru.metin), h('div', { class: 'kart-alt' }, soru.secenekler.map(([yer, ad]) => h('button', { type: 'button', class: 'dugme', onclick: dene(() => is(yer)) }, ad)),
    h('button', { type: 'button', class: 'dugme', onclick: () => { soruKapat(); el('mesaj').focus(); } }, 'Vazgeç')));
  el('soru').hidden = false; el('soru').querySelector('button').focus();
}
async function gonderildi(no, istek) {
  const ad = String(d.no || d.yol);
  const [s, liste] = await Promise.all([iste('sohbet', { no }), iste('liste')]);
  if (String(d.no || d.yol) !== ad) return;
  if (istek && d.taslak[ad]?.istek === istek) delete d.taslak[ad];
  Object.assign(d, { no, sohbet: s, ajan: s.ajan, mod: s.mod, yol: s.yol }, liste);
  taslakYukle();
  ciz(true);
  await tazele();
}
async function sec(ajan, mod) {
  const eski = d.ajan;
  if (!asistan(ajan).modlar.includes(mod)) mod = 'sor';
  localStorage.setItem('ajan', ajan);
  Object.assign(d, { ajan, mod });  // sunucuyu beklemeden: hemen gönderilen mesaj yeni seçimle gitsin
  ciz(); el('mesaj').focus();
  d.skill = null;
  if (!d.no) return;
  const no = d.no;
  await iste('sec', { no, ajan, mod });
  if (ajan !== eski) ozetYukle(no);
  if (ajan !== eski) iste('eksikler', { yol: d.yol, eski, yeni: ajan }).then(v => { d.eksik = { ajan, no, adlar: v.eksik }; yazmaCiz(); }).catch(() => {});
}

async function ozetYukle(no) {
  try {
    const o = await iste('gecis_ozeti', { no });
    if (no !== d.no || canli()) return;
    d.ozet = { no, ...o };
    if (d.ekran === 'sohbet') govdeCiz();
  } catch { /* Özet alınamasa da sohbet sürdürülebilir. */ }
}

// --- menüler ---
const MENULER = { ajan: 'ajan-menu', mod: 'mod-menu', proje: 'proje-menu', mesaj: 'skill-menu' };
function menuKapat(odakla) {
  for (const [dugme, menu] of Object.entries(MENULER)) {
    if (el(menu).hidden) continue;
    el(menu).hidden = true; el(dugme).setAttribute('aria-expanded', 'false');
    if (odakla) el(dugme).focus();
  }
}
function menuAc(ad, ogeler) {
  const acik = !el(MENULER[ad]).hidden;
  menuKapat();
  if (acik) return;
  el(MENULER[ad]).replaceChildren(...ogeler);
  el(MENULER[ad]).hidden = false; el(ad).setAttribute('aria-expanded', 'true');
  const ilk = el(MENULER[ad]).querySelector('[aria-pressed=true]') || el(MENULER[ad]).querySelector('button:not(:disabled), input');
  if (ilk) ilk.focus();
}
const menuOgesi = (baslik, alt, secili, is, ek = {}) => h('button', { type: 'button', 'aria-pressed': String(secili), disabled: !!ek.kapali, onclick: () => { menuKapat(); dene(is)(); } },
  ek.on || null, h('span', {}, h('strong', {}, baslik), h('small', {}, alt)), secili ? simge('tamam') : null);

el('ajan').onclick = () => menuAc('ajan', d.asistanlar.map(a => {
  const baska = d.sohbetler.some(s => s.calisan === a.ad && s.no !== d.no);
  const durum = !a.kurulu ? 'Bu bilgisayarda kurulu değil' : baska ? 'Başka sohbette çalışıyor' : 'Hazır';
  return menuOgesi(a.baslik, [durum, kotaMetni(d.kotalar[a.ad])].filter(Boolean).join(' · '), a.ad === d.ajan,
    () => sec(a.ad, d.mod), { on: rozet(a.ad), kapali: !a.kurulu && a.ad !== d.ajan });
}));
el('mod').onclick = () => menuAc('mod', d.modlar.filter(m => asistan(d.ajan).modlar.includes(m.ad)).map(m => menuOgesi(m.baslik, m.aciklama, m.ad === d.mod, () => sec(d.ajan, m.ad))).concat(
  h('button', { type: 'button', class: 'anahtar', role: 'switch', 'aria-checked': String(!!d.ayar.tarayici), onclick: () => { menuKapat(); dene(tarayiciAc)(!d.ayar.tarayici); } }, h('span', {}, h('strong', {}, 'Tarayıcı'), h('small', {}, 'Siteyi açıp dener, her adımı sorar')))));
let skillSira = 0;
async function skillMenu() {
  const m = el('mesaj').value.match(/^\/([\p{L}\p{N}_:-]*)$/u), sira = ++skillSira;
  if (!m || !d.yol) { if (!el('skill-menu').hidden) menuKapat(); return; }
  if (!d.araclar) { try { await araclarYukle(); } catch { return; } if (sira !== skillSira) return; }
  const bulunan = d.araclar.skill.filter(s => (s.asistanlar[d.ajan] || 'yok') !== 'yok' && arama(s.ad).includes(arama(m[1]))).slice(0, 30);
  menuKapat();
  if (!bulunan.length) return;
  el('skill-menu').replaceChildren(...bulunan.map(s => menuOgesi('/' + s.ad, s.aciklama.slice(0, 90), false, () => { d.skill = s.ad; el('mesaj').value = ''; boyutla(); yazmaCiz(); el('mesaj').focus(); })));
  el('skill-menu').hidden = false;
}
function projeSec(yol) {
  taslakSakla();
  const araclarda = d.ekran === 'araclar';
  Object.assign(d, { no: null, sohbet: null, yol, araclar: null });
  localStorage.setItem('proje', yol);
  taslakYukle();
  if (araclarda) araclarAc(); else yeni();
}
el('proje').onclick = () => {
  const yol = h('input', { type: 'text', 'aria-label': 'Klasör yolu', placeholder: 'Klasörün yolu' });
  const ekle = async y => { const s = await iste('klasor_ekle', { yol: y }); d.projeler = s.projeler; menuKapat(); projeSec(s.yol); };
  yol.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); dene(ekle)(yol.value); } };
  menuAc('proje', [...d.projeler.map(p => menuOgesi(projeEtiketi(p), d.sohbetler.find(s => s.yol === p.yol)?.baslik || p.yol, p.yol === d.yol, () => projeSec(p.yol))),
    h('div', { class: 'ekle-klasor' }, h('strong', {}, 'Klasör ekle'), yol, h('div', {}, h('button', { type: 'button', class: 'dugme', onclick: dene(() => ekle(yol.value)) }, 'Ekle'),
      h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { const s = await iste('klasor_sec'); if (s.yol) await ekle(s.yol); }) }, 'Gözat')))]);
};
const araclarAc = dene(async () => {
  if (!d.yol) throw new Error('Önce bir proje seç.');
  taslakSakla(); d.ekran = 'araclar'; document.body.classList.remove('yan-acik'); ciz(); el('govde').scrollTop = 0;
  await araclarYukle();
});
async function araclarYukle(yenile = false) {
  if (d.araclar && !yenile) return;
  if (yenile) { d.araclar = null; ciz(); }
  const yol = d.yol, v = await iste('araclar', { yol, yenile });
  if (d.yol !== yol) return;
  d.araclar = v;
  if (d.ekran === 'araclar') ciz();
}
el('ayarlar').onclick = dene(ayarlarAc);
el('tema').onclick = () => {
  const sira = ['sistem', 'acik', 'koyu'];
  temaUygula(sira[(sira.indexOf(temaOku()) + 1) % sira.length]);
  if (d.ekran === 'ayarlar') ayarlarCiz();
};
el('bitir').onclick = dene(async () => { await iste('bitir', { no: d.no }); Object.assign(d, await iste('liste')); yeni(); });
el('araclar').onclick = araclarAc;
el('yeni').onclick = yeni;
el('aktar').onclick = dene(disaAktar);
let alinti = '';
document.addEventListener('selectionchange', () => {
  const secim = window.getSelection();
  if (document.activeElement === el('alinti')) return;
  const yanit = secim?.anchorNode?.parentElement?.closest('.yanit');
  alinti = d.ekran === 'sohbet' && yanit?.contains(secim.focusNode) ? secim.toString().trim() : '';
  el('alinti').hidden = !alinti;
});
el('alinti').onmousedown = e => e.preventDefault();
el('alinti').onclick = () => {
  if (!alinti) return;
  const alan = el('mesaj');
  alan.value += (alan.value ? '\n\n' : '') + alinti.replace(/^/gm, '> ') + '\n\n';
  alinti = '';
  el('alinti').hidden = true;
  taslakSakla(); boyutla(); alan.focus();
};
el('odak').onclick = () => {
  const acik = document.body.classList.toggle('odak');
  el('odak').setAttribute('aria-pressed', String(acik));
  el('odak').textContent = acik ? 'Listeyi göster' : 'Odak';
  el('odak').title = acik ? 'Sohbet listelerini göster' : 'Sohbet listelerini gizle';
};
el('yan-ac').onclick = () => {
  const acik = document.body.classList.toggle('yan-acik');
  el('yan-ac').setAttribute('aria-expanded', String(acik));
  if (!acik) menuKapat();
};
el('mobil-proje').onclick = e => {
  e.stopPropagation();
  document.body.classList.add('yan-acik');
  el('yan-ac').setAttribute('aria-expanded', 'true');
  if (el('proje-menu').hidden) el('proje').click();
};
el('sil').onclick = dene(async () => {
  if (!confirm(`“${d.sohbet.baslik}” silinsin mi? Konuşma kaydı geri getirilemez, proje dosyaları değişmez.`)) return;
  await iste('sil', { no: d.no });
  delete d.taslak[d.no]; el('mesaj').value = d.taslak[d.yol]?.metin || '';
  Object.assign(d, await iste('liste')); d.no = null; yeni();
});
el('yazma').onsubmit = e => {
  e.preventDefault();
  if (canli()) return dene(() => iste('durdur', { no: d.no }))();
  const m = el('mesaj').value.trim();
  if (m || d.skill) dene(() => gonder(m))();
};
function sirMaskele(metin) {
  let sayi = 0;
  const kurallar = [
    [/-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----/g, '[GİZLİ-ANAHTAR]'],
    [/\b(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{25,}|AKIA[0-9A-Z]{16})\b/g, '[GİZLİ-ANAHTAR]'],
    [/\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g, '[GİZLİ-JWT]'],
    [/(Bearer\s+)[A-Za-z0-9._~+/=-]{16,}/gi, '$1[GİZLİ-TOKEN]'],
    [/(\b(?:api[_-]?key|secret|token|password|parola)\s*[:=]\s*['"]?)([^\s'"]{8,})(['"]?)/gi, '$1[GİZLİ]$3'],
  ];
  let sonuc = metin || '';
  for (const [desen, yerine] of kurallar) {
    sonuc = sonuc.replace(desen, (...a) => { sayi++; return typeof yerine === 'string' ? yerine.replace(/\$(\d)/g, (_, n) => a[Number(n)] || '') : yerine; });
  }
  return { metin: sonuc, sayi };
}
el('mesaj').addEventListener('paste', e => {
  const ham = e.clipboardData?.getData('text');
  if (!ham) return;
  const { metin, sayi } = sirMaskele(ham);
  if (!sayi) return;
  e.preventDefault();
  const m = el('mesaj'), bas = m.selectionStart ?? m.value.length, son = m.selectionEnd ?? m.value.length;
  m.value = m.value.slice(0, bas) + metin + m.value.slice(son);
  boyutla(); taslakSakla();
  uyar(`Yapıştırılan metindeki ${sayi} olası sır maskelendi.`);
});
el('mesaj').oninput = () => { boyutla(); taslakSakla(); skillMenu(); };
el('mesaj').onkeydown = e => {
  if (!el('skill-menu').hidden && (e.key === 'ArrowDown' || e.key === 'Enter')) { const b = el('skill-menu').querySelector('button'); e.preventDefault(); if (e.key === 'Enter') b.click(); else b.focus(); return; }
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!canli() && !e.repeat) el('yazma').requestSubmit(); }
};
// --- Ortak arama ---
function komutListesi() {
  const liste = [];
  const ekle = (ad, id, ipucu = '') => liste.push({ ad, tur: 'İşlem', ipucu, ac: () => el(id).click() });
  ekle('Yeni sohbet', 'yeni');
  if (d.yol) ekle('Araçlar', 'araclar', 'Skill, MCP ve Pano');
  ekle('Ayarlar', 'ayarlar', 'Modeller ve kayıtlar');
  ekle('Tema değiştir', 'tema', 'Sistem / Açık / Koyu');
  if (d.ekran === 'sohbet' && d.yol) {
    ekle('Asistan değiştir', 'ajan', 'Kota ve bağlantı');
    ekle('Mod değiştir', 'mod', 'İzinler ve tarayıcı');
    if (d.no) {
      liste.push({ ad: 'Sohbet içinde ara', tur: 'İşlem', ipucu: 'Ctrl+F', ac: () => sohbetAraAc() });
      ekle('Sohbeti indir', 'aktar', 'Markdown');
    }
  }
  if (window.matchMedia('(min-width: 761px)').matches) ekle(el('odak').textContent, 'odak');
  for (const p of d.projeler) {
    liste.push({ ad: p.ad, tur: 'Proje', ipucu: p.yol, ac: () => {
      document.body.classList.remove('yan-acik');
      projeSec(p.yol);
    } });
  }
  for (const x of (d.ayar?.istemler || [])) {
    liste.push({ ad: x.ad, tur: 'İstem', ipucu: x.metin.slice(0, 60), ac: () => {
      el('mesaj').value = (el('mesaj').value ? el('mesaj').value.trimEnd() + '\n' : '') + x.metin;
      taslakSakla(); boyutla(); el('mesaj').focus();
    } });
  }
  for (const s of d.sohbetler) {
    liste.push({ ad: s.baslik, tur: 'Sohbet', ipucu: asistan(s.ajan).baslik + ' · ' + s.yol, ac: () => sohbetAc(s.no) });
  }
  return liste;
}

function komutBul(liste, sorgu) {
  const sade = metin => arama(metin).normalize('NFD').replace(/\p{M}/gu, '');
  const kelimeler = sade(sorgu.trim()).split(/\s+/);
  const adlar = [], diger = [];
  for (const oge of liste) {
    const ad = sade(oge.ad), tumu = ad + ' ' + sade(oge.tur + ' ' + oge.ipucu);
    if (kelimeler.every(k => tumu.includes(k))) (ad.startsWith(kelimeler[0]) ? adlar : diger).push(oge);
  }
  return adlar.concat(diger);
}

const pencere = el('komutlar'), sorgu = el('arama'), sonuclar = el('sonuclar');
let komutlar = [], seciliKomut = -1, oncekiOdak = null;
function komutSec(i) {
  const satirlar = sonuclar.children;
  if (!satirlar.length) return;
  satirlar[seciliKomut]?.setAttribute('aria-selected', 'false');
  seciliKomut = (i + satirlar.length) % satirlar.length;
  const satir = satirlar[seciliKomut];
  satir.setAttribute('aria-selected', 'true');
  sorgu.setAttribute('aria-activedescendant', satir.id);
  satir.scrollIntoView({ block: 'nearest' });
}
let araSira = 0;
function komutCiz() {
  const eslesen = komutBul(komutlar, sorgu.value);
  seciliKomut = -1;
  sorgu.removeAttribute('aria-activedescendant');
  el('bulunamadi').hidden = !!eslesen.length;
  sonuclar.replaceChildren(...eslesen.map((oge, i) =>
    h('div', { id: 'sonuc-' + i, role: 'option', 'aria-selected': 'false',
      onclick: dene(e => { e.stopPropagation(); pencere.close(); return oge.ac(); }) },
    h('span', {}, h('strong', {}, oge.ad), oge.ipucu ? h('small', {}, oge.ipucu) : null),
    h('small', {}, oge.tur))));
  komutSec(0);
  const q = sorgu.value.trim(), sira = ++araSira;
  if (q.length >= 2 && typeof iste === 'function') {
    iste('ara', { sorgu: q, sinir: 12 }).then(y => {
      if (sira !== araSira || !pencere.open || !y?.sonuclar?.length) return;
      el('bulunamadi').hidden = true;
      const taban = sonuclar.children.length;
      for (const [j, r] of y.sonuclar.entries()) {
        sonuclar.append(h('div', { id: 'sonuc-' + (taban + j), role: 'option', 'aria-selected': 'false',
          onclick: dene(e => { e.stopPropagation(); pencere.close(); return sohbetAc(r.no); }) },
          h('span', {}, h('strong', {}, r.baslik), h('small', {}, r.parca)),
          h('small', {}, 'Mesaj')));
      }
      if (seciliKomut < 0) komutSec(0);
    }).catch(() => {});
  }
}
function komutAc() {
  if (!d.ajan) return;
  oncekiOdak = document.activeElement;
  menuKapat();
  komutlar = komutListesi();
  sorgu.value = '';
  pencere.showModal();
  sorgu.focus();
  komutCiz();
}
pencere.addEventListener?.('close', () => { oncekiOdak?.focus?.(); oncekiOdak = null; });
el('ara').onclick = komutAc;
el('ara-kapat').onclick = () => pencere.close();
sorgu.oninput = komutCiz;
sorgu.onkeydown = e => {
  if (e.isComposing) return;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault();
    komutSec(seciliKomut + (e.key === 'ArrowDown' ? 1 : -1));
  } else if (e.key === 'Enter') {
    e.preventDefault();
    if (!e.repeat) sonuclar.children[seciliKomut]?.click();
  }
};
// --- Sohbet içi arama (Y37) ve okunmayan konum (Y36) ---
let eslesmeler = [], eslesmeNo = -1;
function eslesmeTemizle() {
  for (const m of [...(el('icerik').querySelectorAll?.('mark.eslesme') || [])]) {
    m.replaceWith?.(m.textContent);
  }
  eslesmeler = []; eslesmeNo = -1;
  el('sohbet-eslesme').textContent = '';
}
function sohbetAraUygula() {
  eslesmeTemizle();
  const q = arama(el('sohbet-sorgu').value.trim());
  if (!q || !document.createTreeWalker) return;
  const gezgin = document.createTreeWalker(el('icerik'), NodeFilter.SHOW_TEXT);
  const dugumler = [];
  for (let n; (n = gezgin.nextNode());) {
    if (n.nodeValue && arama(n.nodeValue).includes(q)) dugumler.push(n);
  }
  for (const n of dugumler) {
    const metin = n.nodeValue, kucuk = arama(metin);
    let bas = 0, i;
    const parcalar = [];
    while ((i = kucuk.indexOf(q, bas)) !== -1) {
      if (i > bas) parcalar.push(metin.slice(bas, i));
      const m = h('mark', { class: 'eslesme' }, metin.slice(i, i + q.length));
      eslesmeler.push(m); parcalar.push(m);
      bas = i + q.length;
    }
    if (bas < metin.length) parcalar.push(metin.slice(bas));
    n.replaceWith(...parcalar);
  }
  if (eslesmeler.length) eslesmeGit(0);
  else el('sohbet-eslesme').textContent = '0 / 0';
}
function eslesmeGit(i) {
  if (!eslesmeler.length) return;
  eslesmeler[eslesmeNo]?.classList?.remove('aktif');
  eslesmeNo = (i + eslesmeler.length) % eslesmeler.length;
  const aktif = eslesmeler[eslesmeNo];
  aktif.classList?.add('aktif');
  aktif.scrollIntoView?.({ block: 'center' });
  el('sohbet-eslesme').textContent = `${eslesmeNo + 1} / ${eslesmeler.length}`;
}
function sohbetAraAc() {
  if (d.ekran !== 'sohbet' || !d.no) return;
  el('sohbet-ara').hidden = false;
  el('sohbet-sorgu').focus();
  el('sohbet-sorgu').select?.();
}
function sohbetAraKapat() {
  eslesmeTemizle();
  el('sohbet-ara').hidden = true;
}
el('sohbet-sorgu').oninput = sohbetAraUygula;
el('sohbet-sorgu').onkeydown = e => {
  if (e.key === 'Escape') { e.preventDefault(); sohbetAraKapat(); el('mesaj').focus(); }
  else if (e.key === 'Enter') { e.preventDefault(); eslesmeGit(eslesmeNo + (e.shiftKey ? -1 : 1)); }
};
el('eslesme-once').onclick = () => eslesmeGit(eslesmeNo - 1);
el('eslesme-sonra').onclick = () => eslesmeGit(eslesmeNo + 1);
el('sohbet-ara-kapat').onclick = sohbetAraKapat;
el('okunmayan-don').onclick = () => {
  const hedef = d.okunmayanKonum;
  d.okunmayanKonum = null;
  el('okunmayan-don').hidden = true;
  if (hedef != null) el('govde').scrollTop = hedef; else alta();
};
el('govde').addEventListener('scroll', () => {
  if (altta() && d.okunmayanKonum != null) { d.okunmayanKonum = null; el('okunmayan-don').hidden = true; }
});

document.addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'f' && d.ekran === 'sohbet' && d.no) {
    e.preventDefault();
    sohbetAraAc();
    return;
  }
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'k') {
    e.preventDefault();
    if (!e.repeat) pencere.open ? pencere.close() : komutAc();
    return;
  }
  if (pencere.open) return;
  if (e.key === 'Escape') { if (d.skill && el('skill-menu').hidden) { d.skill = null; yazmaCiz(); } menuKapat(true); document.body.classList.remove('yan-acik'); }
  const menu = e.target.closest && e.target.closest('.menu');
  if (menu && (e.key === 'ArrowDown' || e.key === 'ArrowUp') && e.target.tagName === 'BUTTON') {
    const b = [...menu.querySelectorAll('button:not(:disabled)')];
    b[(b.indexOf(e.target) + (e.key === 'ArrowDown' ? 1 : b.length - 1)) % b.length].focus(); e.preventDefault();
  }
});
document.addEventListener('click', e => {
  if (!e.target.closest('.menu, .secici, .proje')) menuKapat();
  if (!e.target.closest('#yan, #yan-ac')) document.body.classList.remove('yan-acik');
});

// --- olaylar ---
let cizimBekliyor = false;
function canliCiz() {
  if (cizimBekliyor) return;
  cizimBekliyor = true;
  setTimeout(() => { cizimBekliyor = false; if (d.ekran === 'sohbet' && canli()) sonTuruCiz(); }, 60);
}
function sonTuruCiz() {
  const alttaydi = altta(), yeniOge = turCiz(d.sohbet.turlar.at(-1), true, d.sohbet.turlar.length)[1], eski = el('icerik').lastElementChild;
  const odakta = eski.contains(document.activeElement);
  eski.replaceWith(yeniOge);
  if (odakta) (yeniOge.querySelector('.kart.acik button') || el('mesaj')).focus();
  if (alttaydi) alta();
  else {
    if (d.okunmayanKonum == null) d.okunmayanKonum = el('govde').scrollTop + el('govde').clientHeight;
    el('okunmayan-don').hidden = false;
  }
}
function bildir(baslik, metin) {
  if (!d.ayar?.bildirim || !document.hidden || typeof Notification === 'undefined' || Notification.permission !== 'granted') return;
  try { new Notification(baslik, { body: metin }); } catch {}
}
async function olay(o) {
  if (o.tur === 'liste') { Object.assign(d, await iste('liste')); listeCiz(); if (d.ekran === 'sohbet' && !d.no) govdeCiz(); return; }
  if (o.tur === 'kota') {
    d.kotalar[o.ajan] = o.kotalar; yazmaCiz(); durumCiz();
    if (o.yenilendi && d.ayar?.kota_bildirim) bildir('Kota yenilendi', `${asistan(o.ajan).baslik} kotası yenilendi.`);
    return;
  }
  if (o.sohbet !== d.no) return;
  // Yeniden bağlanırken kuyruktaki ilk parçalar güncel yanıtta zaten bulunabilir.
  if (o.olayNo <= d.sohbet?.olayNo) return;
  const t = canli();
  if (o.tur === 'sohbet' || !t) { bildir('Araçlar', 'Asistan yanıtı tamamlandı.'); return tazele(); }
  const oge = t.ogeler[o.sira];
  if (o.tur === 'metin') {
    if (oge?.tur !== 'metin') return tazele();
    oge.metin += o.metin;
  } else {
    if (o.sira > t.ogeler.length) return tazele();
    t.ogeler[o.sira] = o.oge; yazmaCiz();
    if (o.oge?.tur === 'izin' && o.oge.karar === 'bekliyor') bildir('Onay bekleniyor', o.oge.baslik || 'İşlem onayı');
  }
  d.sohbet.olayNo = o.olayNo;
  canliCiz();
}
async function dinle() {
  for (;;) {
    const denetim = new AbortController();
    try {
      const y = await fetch('/olaylar', { headers: { 'X-Anahtar': anahtar }, signal: denetim.signal });
      if (!y.ok) throw new Error();
      const okur = y.body.pipeThrough(new TextDecoderStream()).getReader();
      Object.assign(d, await iste('liste')); listeCiz(); await tazele();
      if (el('uyari').textContent === KAPALI) uyar();
      let kalan = '';
      for (;;) {
        const { value, done } = await okur.read();
        if (done) break;
        const satirlar = (kalan + value).split('\n');
        kalan = satirlar.pop();
        for (const s of satirlar) if (s) await olay(JSON.parse(s));
      }
    } catch { /* aşağıda yeniden denenir */ }
    finally { denetim.abort(); }
    uyar(KAPALI);
    await new Promise(r => setTimeout(r, 2000));
  }
}
(async () => {
  try {
    Object.assign(d, await iste('acilis'));
    const son = localStorage.getItem('proje');
    d.yol = (d.projeler.find(p => p.yol === son) || {}).yol || null;
    const sonAjan = localStorage.getItem('ajan');
    d.ajan = (d.asistanlar.find(a => a.ad === sonAjan && a.kurulu) || d.asistanlar.find(a => a.kurulu) || d.asistanlar[0]).ad;
    d.yeniSurum = d.yeni_surum;
    d.mod = asistan(d.ajan).modlar.includes(d.ayar.mod) ? d.ayar.mod : 'sor';
    d.taslak = d.taslaklar || {}; gorunumUygula(); temaUygula(); taslakYukle();
    ciz(); el('mesaj').focus(); dinle(); bekleyenYukle();
    if (d.guvenli) uyar('Güvenli açılış etkin: ek MCP sunucuları ve tarayıcı devre dışı.');
    else if (d.yeniSurum) uyar(d.yeniSurum);
  } catch (e) { uyar(e.message); }
})();
