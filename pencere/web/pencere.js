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
      kok.append(h('pre', { tabindex: '0' }, h('code', {}, govde.join('\n'))));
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
function farkGoster(oge) {
  const k = h('div', { class: 'fark', tabindex: '0', role: 'group', 'aria-label': 'Değişen satırlar' });
  for (const [no, im, metin] of oge.fark) {
    k.append(h('div', { class: im === '+' ? 'ekle' : im === '-' ? 'cikar' : null }, h('span', {}, no == null ? '' : String(no)), h('span', {}, im + ' ' + metin)));
  }
  if (oge.kalan) k.append(h('div', {}, h('span', {}), h('span', {}, `… ${oge.kalan} satır daha`)));
  return k;
}
function izinKarti(oge) {
  const dosya = oge.izin === 'dosya', komut = oge.izin === 'komut';
  const icerik = dosya ? farkGoster(oge) : h('pre', { tabindex: '0' }, komut ? oge.baslik : oge.ayrinti);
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
  const ozet = dosya ? oge.baslik + (oge.eklenen + oge.silinen ? ` · ${oge.eklenen} satır eklendi, ${oge.silinen} silindi` : '') : komut ? d.sohbet.yol : oge.baslik;
  return h('section', { class: 'kart acik', 'aria-label': 'Onay isteği' },
    h('div', { class: 'kart-ust' }, h('strong', {}, dosya ? 'Bu değişiklik uygulansın mı?' : komut ? 'Bu komut çalışsın mı?' : 'Bu araç kullanılsın mı?'),
      h('span', { class: oge.disarida ? 'hata' : 'soluk' }, (oge.disarida ? 'Proje dışında: ' : '') + ozet)),
    oge.cakisma ? h('p', { class: 'metin sorun' }, `${oge.cakisma} de bu dosyada çalışıyor. Uygularsan değişiklikler çakışabilir.`) : null,
    icerik,
    komut && oge.ayrinti && !oge.ayrinti.startsWith('{') ? h('div', { class: 'metin soluk' }, oge.ayrinti) : null,
    h('div', { class: 'kart-alt' }, h('button', { type: 'button', class: 'dugme ana', onclick: yanitla(true) }, dosya ? 'Uygula' : komut ? 'Çalıştır' : 'İzin ver'),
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
  return h('section', { class: 'kart' }, h('div', { class: 'kart-ust' },
    h('span', { class: 'durum' }, simge('tamam'), h('span', {}, h('strong', {}, oge.geri_alindi ? 'Geri alındı' : 'Değişti'), ' ', oge.sayi === 1 ? oge.dosyalar[0] : `${oge.sayi} dosya`)),
    oge.geri && !oge.geri_alindi ? h('button', { type: 'button', class: 'dugme', disabled: !!canli(), onclick: dene(() => geriAl(tur.no, son)) }, son ? 'Geri al' : 'Bu yanıttan öncesine dön') : null),
    oge.sayi > 1 ? h('div', { class: 'metin soluk' }, oge.dosyalar.join(', ') + (oge.sayi > oge.dosyalar.length ? ' …' : '')) : null,
    son && !oge.geri_alindi && !canli() && digerleri(tur.ajan).length ? h('div', { class: 'kart-alt' }, h('span', { class: 'soluk' }, 'İkinci görüş al:'),
      digerleri(tur.ajan).map(a => h('button', { type: 'button', class: 'dugme', onclick: dene(() => incele(a.ad)) }, `${a.baslik} incelesin`))) : null);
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
function turCiz(t, son) {
  const govde = h('div', {}, h('strong', {}, asistan(t.ajan).baslik), t.ogeler.map(o => ogeCiz(o, t, son)));
  if (t.canli) { if (!bekleyenVar(t)) govde.append(h('p', { class: 'soluk calisiyor' }, 'Çalışıyor…')); }
  else if (t.durum.startsWith('Hata')) govde.append(h('p', { class: 'hata' }, t.durum.replace('Hata · ', '')));
  else if (t.durum !== 'tamam') govde.append(h('p', { class: 'soluk' }, t.durum === 'Durduruldu' ? 'Durduruldu.' : 'Yanıt yarım kaldı. Devam etmesi için mesaj yazabilirsin.'));
  return [h('div', { class: 'ben' }, t.mesaj), h('div', { class: 'yanit' }, rozet(t.ajan), govde)];
}

// --- ekranlar ---
const altta = () => { const g = el('govde'); return g.scrollHeight - g.scrollTop - g.clientHeight < 80; };
const alta = () => { el('govde').scrollTop = el('govde').scrollHeight; };

function listeCiz() {
  el('bitir').hidden = d.ekran !== 'sohbet' || !d.no || !['yarım', 'durduruldu', 'plan', 'yanıtladı', 'mesaj'].includes((d.sohbetler.find(x => x.no === d.no) || {}).hal);
  const kutu = el('sohbetler'), odak = document.activeElement && document.activeElement.dataset.no, p = proje();
  el('proje').replaceChildren(h('span', {}, p ? p.ad : 'Proje seç'), simge('asagi'));
  kutu.replaceChildren(...d.sohbetler.filter(s => s.yol === d.yol).map(s => {
    const baska = s.calisan && s.calisan !== s.ajan;
    const hal = baska ? `${asistan(s.calisan).baslik} ${s.hal === 'bekliyor' ? 'onay bekliyor' : s.hal}` : HAL[s.hal];
    return h('button', { type: 'button', class: 'sohbet', 'data-no': s.no, 'aria-current': d.ekran === 'sohbet' && s.no === d.no ? 'true' : null, onclick: dene(() => sohbetAc(s.no)) },
      h('span', { title: s.baslik }, s.baslik), h('span', { class: s.hal === 'bekliyor' ? 'bekliyor' : null }, `${asistan(s.ajan).baslik} · ${hal}`));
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
  el('gonder').setAttribute('aria-label', c ? 'Durdur' : 'Gönder');
  el('gonder').title = c ? 'Durdur' : 'Gönder';
  const bilgiler = [], son = d.sohbet && d.sohbet.turlar.at(-1);
  if (son && son.ajan !== d.ajan) {
    if (c && bekleyenVar(c)) bilgiler.push(`${asistan(son.ajan).baslik} onayını bekliyor, önce onu yanıtla.`);
    bilgiler.push(`Sonraki mesajını ${a.baslik} yanıtlar, bu sohbeti de görür.`);
  }
  if (d.eksik && d.eksik.ajan === d.ajan && d.eksik.no === d.no && d.eksik.adlar.length) bilgiler.push(`${a.baslik} şunları görmüyor: ${d.eksik.adlar.slice(0, 5).join(', ')}${d.eksik.adlar.length > 5 ? ' …' : ''}. Araçlar ekranından bakabilirsin.`);
  if (d.skill) bilgiler.push(`/${d.skill} çalışacak. Vazgeçmek için Esc.`);
  for (const k of d.kotalar[d.ajan] || []) if (k.kullanilan >= 80) {
    const z = k.yenilenme ? ', ' + new Date(k.yenilenme * 1000).toLocaleString('tr', { weekday: 'long', hour: '2-digit', minute: '2-digit' }) + ' yenilenir' : '';
    bilgiler.push(`${a.baslik} kotası ${k.kullanilan >= 100 ? 'doldu' : 'azaldı'}: ${k.ad} %${k.kullanilan}${z}.`);
  }
  if ((d.kotalar[d.ajan] || []).some(k => k.kullanilan >= 80) && digerleri(d.ajan).length) bilgiler.push(`İstersen ${digerleri(d.ajan).map(x => x.baslik).join(' ya da ')} ile sürdür.`);
  el('bilgi').textContent = bilgiler.join(' '); el('bilgi').hidden = !bilgiler.length;
}
function govdeCiz(kaydir) {
  const s = d.sohbet, kutu = el('icerik'), alttaydi = altta(), ust = el('govde').scrollTop, p = proje();
  kutu.className = d.ekran === 'araclar' ? 'genis' : '';
  el('sil').hidden = d.ekran !== 'sohbet' || !d.no;
  if (d.ekran === 'araclar') return araclarCiz();
  if (d.ekran === 'ayarlar') return ayarlarCiz();
  if (d.ekran === 'devral') return devralCiz();
  if (!d.no) {
    el('baslik').textContent = 'Yeni sohbet';
    el('alt').textContent = d.yol || '';
    kutu.replaceChildren(h('h2', {}, p ? `${p.ad} projesinde ne yapalım?` : 'Hangi projede çalışalım?'),
      ...(p ? [] : [h('div', {}, h('button', { type: 'button', class: 'dugme ana', onclick: e => { e.stopPropagation(); document.body.classList.add('yan-acik'); el('proje').click(); } }, 'Proje seç'))]), ...bekleyenCiz());
    return;
  }
  el('baslik').textContent = s.baslik;
  el('alt').textContent = `${asistan(d.ajan).baslik} ile ${d.mod === 'planla' ? 'planlıyorsun' : 'çalışıyorsun'}`;
  kutu.replaceChildren(...s.turlar.flatMap((t, i) => turCiz(t, i === s.turlar.length - 1)));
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
    ...(b ? b.isler : []).map(i => satir(i.ajan, i.baslik, `${projeAdi(i.yol)} · ${i.kart} ${i.durum === 'aktif' ? 'üzerinde' : 'yarım bıraktı'} · ${i.yas}${i.kime ? ` · ${i.kime} için bırakıldı` : ''}`, 'Devral', () => devralAc(i)))];
  if (satirlar.length) sonuc.push(h('section', {}, h('h2', {}, 'Yarım kalan işler'), h('div', { class: 'liste' }, satirlar)));
  if (b && b.projeler.length) sonuc.push(h('section', {}, h('h2', {}, 'Projeler'), h('div', { class: 'liste' }, b.projeler.map(p => h('div', { class: 'is' }, h('div', {}, h('strong', {}, p.ad),
    h('span', { class: p.satirlar.some(x => x[0] === 3) ? 'sorun kucuk' : 'soluk' }, [p.dal, ...p.satirlar.slice(0, 2).map(x => x[1])].filter(Boolean).join(' · ') + (p.satirlar.length > 2 ? ` · ${p.satirlar.length - 2} not daha` : ''))),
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
  Object.assign(d, { no: null, sohbet: null, ekran: 'devral', devir: { ...is, ...o, ajan: (uygun.find(a => a.ad === is.kime) || uygun.find(a => a.ad !== is.ajan) || uygun[0] || {}).ad, ek: '' } });
  ciz(); el('govde').scrollTop = 0; el('govde').focus();
}
function devralCiz() {
  const v = d.devir, ek = h('textarea', { class: 'girdi', rows: '2', id: 'devir-ek', placeholder: 'İsteğe bağlı' });
  ek.value = v.ek; ek.oninput = () => { v.ek = ek.value; };
  el('baslik').textContent = 'İşi devral'; el('alt').textContent = `${projeAdi(v.yol)} · ${v.dal}`;
  el('icerik').replaceChildren(h('h2', {}, v.baslik), v.uyari ? h('p', { class: 'sorun' }, v.uyari) : '',
    h('section', { class: 'bolum' }, h('h2', {}, 'Kim devam etsin?'), h('div', { class: 'alan', role: 'group', 'aria-label': 'Asistan' }, d.asistanlar.map(a => h('button', { type: 'button', class: 'dugme' + (a.ad === v.ajan ? ' ana' : ''), 'aria-pressed': String(a.ad === v.ajan), disabled: !a.kurulu, onclick: () => { v.ajan = a.ad; devralCiz(); } }, a.baslik)))),
    h('section', { class: 'bolum' }, h('h2', {}, 'Bunları bilerek başlayacak'), h('pre', { tabindex: '0', class: 'sar' }, v.metin)),
    h('div', { class: 'bolum' }, h('label', { for: 'devir-ek' }, h('strong', {}, 'Eklemek istediğin not')), ek),
    h('div', { class: 'alan' }, h('button', { type: 'button', class: 'dugme ana', onclick: dene(async () => {
      const s = await iste('devral', { yol: v.yol, kart: v.kart, ajan: v.ajan, mod: d.ayar.mod, ek: v.ek });
      d.projeler = (await iste('acilis')).projeler; d.yol = v.yol; d.bekleyen = null; await sohbetAc(s.no);
    }) }, `${asistan(v.ajan).baslik} devralsın`), h('button', { type: 'button', class: 'dugme', onclick: yeni }, 'Vazgeç')));
}

// --- ayarlar ---
async function ayarlarAc() {
  taslakSakla(); d.ekran = 'ayarlar'; d.durumlar = null; document.body.classList.remove('yan-acik'); ciz(); el('govde').scrollTop = 0;
  d.durumlar = (await iste('asistan_durumu')).asistanlar;
  if (d.ekran === 'ayarlar') ciz();
}
const modelListesi = {};
function ayarlarCiz() {
  el('baslik').textContent = 'Ayarlar'; el('alt').textContent = 'Bu bilgisayardaki bütün projeler için';
  const yaz = async veri => { d.ayar = await iste('ayar_yaz', veri); ciz(); };
  const secim = (ad, deger, secenekler, is) => { const s = h('select', { 'aria-label': ad, onchange: dene(() => is(s.value)) }, secenekler.map(([k, b]) => h('option', { value: k, selected: k === deger }, b))); return s; };
  const satirlar = d.asistanlar.map(a => {
    const x = (d.durumlar || []).find(k => k.ad === a.ad), o = d.ayar.asistan[a.ad] || {}, m = modelListesi[a.ad];
    const durum = !d.durumlar ? 'Bakılıyor…' : !x.kurulu ? 'Bu bilgisayarda kurulu değil' : x.surum ? `Kurulu · ${x.surum}${x.surum === x.denenen ? '' : ` · izinler ${x.denenen} sürümünde denendi`}` : 'Kurulu';
    const modeller = m ? [['', 'Varsayılan model'], ...m.map(k => [k.ad, k.baslik])] : [['', 'Varsayılan model'], ...(o.model ? [[o.model, o.model]] : [])];
    return h('div', { class: 'is' }, rozet(a.ad), h('div', {}, h('strong', {}, a.baslik), h('span', { class: 'soluk' }, durum),
      x && x.kurulu ? h('div', { class: 'alan' }, secim(`${a.baslik} modeli`, o.model || '', modeller, model => yaz({ ajan: a.ad, model, efor: o.efor })),
        m ? null : h('button', { type: 'button', class: 'dugme', onclick: dene(async e => { e.target.disabled = true; e.target.textContent = 'Soruluyor…'; try { modelListesi[a.ad] = (await iste('modeller', { ajan: a.ad })).modeller; } finally { ciz(); } }) }, 'Modelleri göster'),
        x.eforlar.length ? secim(`${a.baslik} düşünme düzeyi`, o.efor || '', [['', 'Varsayılan düşünme'], ...x.eforlar.map(k => [k, `Düşünme: ${k}`])], efor => yaz({ ajan: a.ad, model: o.model, efor })) : null) : null));
  });
  el('icerik').replaceChildren(d.yeniSurum ? h('p', { class: 'sorun' }, d.yeniSurum) : '',
    h('section', { class: 'bolum' }, h('h2', {}, 'Asistanlar'), h('div', { class: 'liste' }, satirlar)),
    h('section', { class: 'bolum' }, h('h2', {}, 'Yeni sohbetin modu'), h('div', {}, secim('Yeni sohbetin modu', d.ayar.mod, d.modlar.filter(m => m.ad !== 'otomatik').map(m => [m.ad, m.baslik]), mod => yaz({ mod }))),
      h('p', { class: 'soluk kucuk' }, 'Otomatik varsayılan yapılamaz, her sohbette ayrıca seçilir.')),
    h('section', { class: 'bolum' }, h('h2', {}, 'Kayıtlar'), h('p', { class: 'soluk kucuk' }, 'Sohbetler bu bilgisayarda şifrelenmeden saklanır. Tek bir sohbeti kendi sayfasındaki çöp kutusuyla silebilirsin.'),
      h('div', {}, h('button', { type: 'button', class: 'dugme', disabled: !d.sohbetler.length, onclick: dene(async () => {
        if (!confirm(`${d.sohbetler.length} sohbetin kaydı silinsin mi? Geri getirilemez. Proje dosyaları değişmez, çalışan sohbetler atlanır.`)) return;
        await iste('hepsini_sil'); Object.assign(d, { no: null, sohbet: null, taslak: {} }, await iste('liste')); el('mesaj').value = ''; ciz();
      }) }, 'Bütün sohbetleri sil'))));
}

// --- işlemler ---
function boyutla() { const m = el('mesaj'); m.style.height = 'auto'; m.style.height = Math.min(m.scrollHeight, 220) + 'px'; }
function taslakSakla() { d.taslak[d.no || d.yol] = el('mesaj').value; }
function taslakYukle() { el('mesaj').value = d.taslak[d.no || d.yol] || ''; boyutla(); }

async function sohbetAc(no) {
  const s = await iste('sohbet', { no });
  taslakSakla();
  Object.assign(d, { no, sohbet: s, ajan: s.ajan, mod: s.mod, yol: s.yol, ekran: 'sohbet' });
  d.skill = null; soruKapat();
  if (s.kota.length) d.kotalar[s.ajan] = s.kota;
  document.body.classList.remove('yan-acik');
  taslakYukle(); ciz(true); boyutla(); el('mesaj').focus();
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
  if (d.no !== no) return;
  d.sohbet = s;
  if (d.ekran === 'sohbet') ciz();
}
async function gonder(mesaj, ek = {}) {
  if (canli()) throw new Error('Asistan hâlâ çalışıyor. Önce durdur ya da bitmesini bekle.');
  const y = await iste('gonder', { mesaj, no: d.no, yol: d.yol, ajan: d.ajan, mod: d.mod, skill: d.skill, ...ek });
  if (y.sor) return sor(y.sor, yer => gonder(mesaj, { ...ek, yer }));
  soruKapat(); d.skill = null;
  if (ek.yer === 'kopya') d.projeler = (await iste('acilis')).projeler;
  await gonderildi(y.no);
}
async function incele(ajan, yer) {
  const y = await iste('incele', { no: d.no, ajan });
  await gonderildi(y.no);
}
function soruKapat() { el('soru').hidden = true; }
function sor(soru, is) {
  el('soru').replaceChildren(h('p', {}, soru.metin), h('div', { class: 'kart-alt' }, soru.secenekler.map(([yer, ad]) => h('button', { type: 'button', class: 'dugme', onclick: dene(() => is(yer)) }, ad)),
    h('button', { type: 'button', class: 'dugme', onclick: () => { soruKapat(); el('mesaj').focus(); } }, 'Vazgeç')));
  el('soru').hidden = false; el('soru').querySelector('button').focus();
}
async function gonderildi(no) {
  delete d.taslak[d.no || d.yol];
  el('mesaj').value = ''; boyutla();
  d.no = no;
  const s = await iste('sohbet', { no });
  Object.assign(d, { sohbet: s, ajan: s.ajan, mod: s.mod, yol: s.yol }, await iste('liste'));
  ciz(true);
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
  if (ajan !== eski) iste('eksikler', { yol: d.yol, eski, yeni: ajan }).then(v => { d.eksik = { ajan, no, adlar: v.eksik }; yazmaCiz(); }).catch(() => {});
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
  return menuOgesi(a.baslik, !a.kurulu ? 'Bu bilgisayarda kurulu değil' : baska ? 'Başka sohbette çalışıyor' : 'Hazır', a.ad === d.ajan,
    () => sec(a.ad, d.mod), { on: rozet(a.ad), kapali: !a.kurulu && a.ad !== d.ajan });
}));
el('mod').onclick = () => menuAc('mod', d.modlar.filter(m => asistan(d.ajan).modlar.includes(m.ad)).map(m => menuOgesi(m.baslik, m.aciklama, m.ad === d.mod, () => sec(d.ajan, m.ad))).concat(
  h('button', { type: 'button', class: 'anahtar', role: 'switch', 'aria-checked': String(!!d.ayar.tarayici), onclick: () => { menuKapat(); dene(tarayiciAc)(!d.ayar.tarayici); } }, h('span', {}, h('strong', {}, 'Tarayıcı'), h('small', {}, 'Siteyi açıp dener, her adımı sorar')))));
let skillSira = 0;
async function skillMenu() {
  const m = el('mesaj').value.match(/^\/([\w:-]*)$/), sira = ++skillSira;
  if (!m || !d.yol) { if (!el('skill-menu').hidden) menuKapat(); return; }
  if (!d.araclar) { try { await araclarYukle(); } catch { return; } if (sira !== skillSira) return; }
  const bulunan = d.araclar.skill.filter(s => (s.asistanlar[d.ajan] || 'yok') !== 'yok' && s.ad.toLowerCase().includes(m[1].toLowerCase())).slice(0, 30);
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
  menuAc('proje', [...d.projeler.map(p => menuOgesi(p.ad, p.yol, p.yol === d.yol, () => projeSec(p.yol))),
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
el('bitir').onclick = dene(async () => { await iste('bitir', { no: d.no }); Object.assign(d, await iste('liste')); yeni(); });
el('araclar').onclick = araclarAc;
el('yeni').onclick = yeni;
el('yan-ac').onclick = () => { el('yan-ac').setAttribute('aria-expanded', String(document.body.classList.toggle('yan-acik'))); };
el('sil').onclick = dene(async () => {
  if (!confirm(`“${d.sohbet.baslik}” silinsin mi? Konuşma kaydı geri getirilemez, proje dosyaları değişmez.`)) return;
  await iste('sil', { no: d.no });
  delete d.taslak[d.no]; el('mesaj').value = d.taslak[d.yol] || '';
  Object.assign(d, await iste('liste')); d.no = null; yeni();
});
el('yazma').onsubmit = e => {
  e.preventDefault();
  if (canli()) return dene(() => iste('durdur', { no: d.no }))();
  const m = el('mesaj').value.trim();
  if (m || d.skill) dene(() => gonder(m))();
};
el('mesaj').oninput = () => { boyutla(); skillMenu(); };
el('mesaj').onkeydown = e => {
  if (!el('skill-menu').hidden && (e.key === 'ArrowDown' || e.key === 'Enter')) { const b = el('skill-menu').querySelector('button'); e.preventDefault(); if (e.key === 'Enter') b.click(); else b.focus(); return; }
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!canli() && !e.repeat) el('yazma').requestSubmit(); }
};
document.addEventListener('keydown', e => {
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
  const alttaydi = altta(), yeniOge = turCiz(d.sohbet.turlar.at(-1), true)[1], eski = el('icerik').lastElementChild;
  const odakta = eski.contains(document.activeElement);
  eski.replaceWith(yeniOge);
  if (odakta) (yeniOge.querySelector('.kart.acik button') || el('mesaj')).focus();
  if (alttaydi) alta();
}
async function olay(o) {
  if (o.tur === 'liste') { Object.assign(d, await iste('liste')); listeCiz(); if (d.ekran === 'sohbet' && !d.no) govdeCiz(); return; }
  if (o.tur === 'kota') { d.kotalar[o.ajan] = o.kotalar; yazmaCiz(); return; }
  if (o.sohbet !== d.no) return;
  const t = canli();
  if (o.tur === 'sohbet' || !t) return tazele();
  const oge = t.ogeler[o.sira];
  if (o.tur === 'metin') {
    if (!oge || oge.metin.length < o.bas) return tazele();
    oge.metin = oge.metin.slice(0, o.bas) + o.metin;
  } else {
    if (o.sira > t.ogeler.length) return tazele();
    t.ogeler[o.sira] = o.oge; yazmaCiz();
  }
  canliCiz();
}
async function dinle() {
  for (;;) {
    try {
      const y = await fetch('/olaylar', { headers: { 'X-Anahtar': anahtar } });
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
    ciz(); el('mesaj').focus(); dinle(); bekleyenYukle(); if (d.yeniSurum) uyar(d.yeniSurum);
  } catch (e) { uyar(e.message); }
})();
