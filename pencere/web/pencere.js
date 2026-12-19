'use strict';
// Çekirdekle yalnızca JSON iletileriyle konuşur (pencere/merkez.py). Dışarıdan gelen metin HTML olarak yorumlanmaz.
const el = id => document.getElementById(id);
const anahtar = location.hash.slice(1) || sessionStorage.getItem('anahtar') || '';
sessionStorage.setItem('anahtar', anahtar);
history.replaceState(null, '', '/');

const d = { asistanlar: [], modlar: [], projeler: [], sohbetler: [], yol: null, no: null, sohbet: null,
            ajan: null, mod: 'sor', ekran: 'sohbet', kotalar: {}, taslak: {}, araclar: null };
const HAL = { 'çalışıyor': 'çalışıyor', bekliyor: 'onayını bekliyor', plan: 'planı hazır', mesaj: 'mesajını bekliyor', durduruldu: 'durduruldu', 'yarım': 'yarım kaldı', 'yanıtladı': 'yanıtladı' };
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
    icerik,
    komut && oge.ayrinti && !oge.ayrinti.startsWith('{') ? h('div', { class: 'metin soluk' }, oge.ayrinti) : null,
    h('div', { class: 'kart-alt' }, h('button', { type: 'button', class: 'dugme ana', onclick: yanitla(true) }, dosya ? 'Uygula' : komut ? 'Çalıştır' : 'İzin ver'),
      h('button', { type: 'button', class: 'dugme', onclick: yanitla(false) }, 'Vazgeç')));
}
function planKarti(oge, acik) {
  return h('section', { class: 'kart acik', 'aria-label': 'Plan' }, h('div', { class: 'kart-ust' }, h('strong', {}, 'Plan')), bicimle(oge.metin),
    acik ? h('div', { class: 'kart-alt' },
      h('button', { type: 'button', class: 'dugme ana', onclick: dene(() => gonder('Planı uygula.', 'sor')) }, `${asistan(d.ajan).baslik} uygulasın`),
      h('button', { type: 'button', class: 'dugme', onclick: () => el('mesaj').focus() }, 'Planı düzelt')) : null);
}
function degisenKarti(oge, tur, son) {
  return h('section', { class: 'kart' }, h('div', { class: 'kart-ust' },
    h('span', { class: 'durum' }, simge('tamam'), h('span', {}, h('strong', {}, oge.geri_alindi ? 'Geri alındı' : 'Değişti'), ' ', oge.sayi === 1 ? oge.dosyalar[0] : `${oge.sayi} dosya`)),
    oge.geri && !oge.geri_alindi && son ? h('button', { type: 'button', class: 'dugme', onclick: dene(() => iste('geri_al', { no: d.no, tur: tur.no })) }, 'Geri al') : null),
    oge.sayi > 1 ? h('div', { class: 'metin soluk' }, oge.dosyalar.join(', ') + (oge.sayi > oge.dosyalar.length ? ' …' : '')) : null);
}
function ogeCiz(oge, tur, son) {
  if (oge.tur === 'metin') return bicimle(oge.metin);
  if (oge.tur === 'izin') return izinKarti(oge);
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
  const kutu = el('sohbetler'), odak = document.activeElement && document.activeElement.dataset.no, p = proje();
  el('proje').replaceChildren(h('span', {}, p ? p.ad : 'Proje seç'), simge('asagi'));
  kutu.replaceChildren(...d.sohbetler.filter(s => s.yol === d.yol).map(s => {
    const baska = s.calisan && s.calisan !== s.ajan;
    const hal = baska ? `${asistan(s.calisan).baslik} ${s.hal === 'bekliyor' ? 'onay bekliyor' : s.hal}` : HAL[s.hal];
    return h('button', { type: 'button', class: 'sohbet', 'data-no': s.no, 'aria-current': d.ekran === 'sohbet' && s.no === d.no ? 'true' : null, onclick: dene(() => sohbetAc(s.no)) },
      h('span', { title: s.baslik }, s.baslik), h('span', { class: s.hal === 'bekliyor' ? 'bekliyor' : null }, `${asistan(s.ajan).baslik} · ${hal}`));
  }));
  if (odak) { const e = kutu.querySelector(`[data-no="${odak}"]`); if (e) e.focus(); }
  if (d.ekran === 'araclar') el('araclar').setAttribute('aria-current', 'true'); else el('araclar').removeAttribute('aria-current');
}
function yazmaCiz() {
  const a = asistan(d.ajan), c = canli();
  el('yazma').hidden = d.ekran !== 'sohbet' || !d.yol;
  el('ajan').replaceChildren(rozet(d.ajan), h('strong', {}, a.baslik), simge('asagi'));
  el('ajan').setAttribute('aria-label', `Asistan: ${a.baslik}. Değiştir`);
  el('mod').replaceChildren(h('span', {}, h('span', { class: 'soluk' }, 'Mod: '), h('strong', {}, modAdi(d.mod))), simge('asagi'));
  el('mod').setAttribute('aria-label', `Mod: ${modAdi(d.mod)}. Değiştir`);
  el('mesaj').placeholder = d.no ? `${a.baslik} için mesaj yaz` : 'Ne yapılmasını istediğini yaz';
  el('gonder').replaceChildren(simge(c ? 'dur' : 'gonder'));
  el('gonder').setAttribute('aria-label', c ? 'Durdur' : 'Gönder');
  el('gonder').title = c ? 'Durdur' : 'Gönder';
  const bilgiler = [], son = d.sohbet && d.sohbet.turlar.at(-1);
  if (son && son.ajan !== d.ajan) {
    if (c && bekleyenVar(c)) bilgiler.push(`${asistan(son.ajan).baslik} onayını bekliyor, önce onu yanıtla.`);
    bilgiler.push(`Sonraki mesajını ${a.baslik} yanıtlar, bu sohbeti de görür.`);
  }
  for (const k of d.kotalar[d.ajan] || []) if (k.kullanilan >= 80) {
    const z = k.yenilenme ? ', ' + new Date(k.yenilenme * 1000).toLocaleString('tr', { weekday: 'long', hour: '2-digit', minute: '2-digit' }) + ' yenilenir' : '';
    bilgiler.push(`${a.baslik} kotası ${k.kullanilan >= 100 ? 'doldu' : 'azaldı'}: ${k.ad} %${k.kullanilan}${z}.`);
  }
  el('bilgi').textContent = bilgiler.join(' '); el('bilgi').hidden = !bilgiler.length;
}
function govdeCiz(kaydir) {
  const s = d.sohbet, kutu = el('icerik'), alttaydi = altta(), ust = el('govde').scrollTop, p = proje();
  kutu.className = d.ekran === 'araclar' ? 'genis' : '';
  el('sil').hidden = d.ekran !== 'sohbet' || !d.no;
  if (d.ekran === 'araclar') return araclarCiz();
  if (!d.no) {
    el('baslik').textContent = 'Yeni sohbet';
    el('alt').textContent = d.yol || '';
    kutu.replaceChildren(h('h2', {}, p ? `${p.ad} projesinde ne yapalım?` : 'Hangi projede çalışalım?'),
      ...(p ? [] : [h('div', {}, h('button', { type: 'button', class: 'dugme ana', onclick: e => { e.stopPropagation(); document.body.classList.add('yan-acik'); el('proje').click(); } }, 'Proje seç'))]));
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
  kutu.replaceChildren(...Object.entries(v.hatalar).map(([a, m]) => h('p', { class: 'hata' }, `${asistan(a).baslik}: ${m}`)), tablo('Skill’ler', v.skill), tablo('MCP sunucuları', v.mcp));
}

// --- işlemler ---
function boyutla() { const m = el('mesaj'); m.style.height = 'auto'; m.style.height = Math.min(m.scrollHeight, 220) + 'px'; }
function taslakSakla() { d.taslak[d.no || d.yol] = el('mesaj').value; }
function taslakYukle() { el('mesaj').value = d.taslak[d.no || d.yol] || ''; boyutla(); }

async function sohbetAc(no) {
  const s = await iste('sohbet', { no });
  taslakSakla();
  Object.assign(d, { no, sohbet: s, ajan: s.ajan, mod: s.mod, yol: s.yol, ekran: 'sohbet' });
  if (s.kota.length) d.kotalar[s.ajan] = s.kota;
  document.body.classList.remove('yan-acik');
  taslakYukle(); ciz(true); boyutla(); el('mesaj').focus();
}
function yeni() {
  taslakSakla();
  Object.assign(d, { no: null, sohbet: null, ekran: 'sohbet', mod: 'sor' });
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
async function gonder(mesaj, mod) {
  if (canli()) throw new Error('Asistan hâlâ çalışıyor. Önce durdur ya da bitmesini bekle.');
  const { no } = await iste('gonder', { mesaj, no: d.no, yol: d.yol, ajan: d.ajan, mod: mod || d.mod });
  delete d.taslak[d.no || d.yol];
  el('mesaj').value = ''; boyutla();
  d.no = no;
  const s = await iste('sohbet', { no });
  Object.assign(d, { sohbet: s, ajan: s.ajan, mod: s.mod }, await iste('liste'));
  ciz(true);
}
async function sec(ajan, mod) {
  if (!asistan(ajan).modlar.includes(mod)) mod = 'sor';
  localStorage.setItem('ajan', ajan);
  Object.assign(d, { ajan, mod });  // sunucuyu beklemeden: hemen gönderilen mesaj yeni seçimle gitsin
  ciz(); el('mesaj').focus();
  if (d.no) await iste('sec', { no: d.no, ajan, mod });
}

// --- menüler ---
const MENULER = { ajan: 'ajan-menu', mod: 'mod-menu', proje: 'proje-menu' };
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
el('mod').onclick = () => menuAc('mod', d.modlar.filter(m => asistan(d.ajan).modlar.includes(m.ad)).map(m => menuOgesi(m.baslik, m.aciklama, m.ad === d.mod, () => sec(d.ajan, m.ad))));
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
  if (d.araclar) return;
  const yol = d.yol, v = await iste('araclar', { yol });
  if (d.yol !== yol) return;
  d.araclar = v;
  if (d.ekran === 'araclar') ciz();
});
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
  if (m) dene(() => gonder(m))();
};
el('mesaj').oninput = boyutla;
el('mesaj').onkeydown = e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!canli() && !e.repeat) el('yazma').requestSubmit(); }
};
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') { menuKapat(true); document.body.classList.remove('yan-acik'); }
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
  if (o.tur === 'liste') { Object.assign(d, await iste('liste')); listeCiz(); return; }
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
    ciz(); el('mesaj').focus(); dinle();
  } catch (e) { uyar(e.message); }
})();
