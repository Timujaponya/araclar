'use strict';
// Çekirdekle yalnızca JSON iletileriyle konuşur (pencere/merkez.py). Dışarıdan gelen metin HTML olarak yorumlanmaz.
const el = id => document.getElementById(id);
const [oturumAnahtari, acilisHedefi] = location.hash.slice(1).split('~');
const anahtar = oturumAnahtari || sessionStorage.getItem('anahtar') || '';
sessionStorage.setItem('anahtar', anahtar);
history.replaceState(null, '', '/');

const d = { asistanlar: [], modlar: [], projeler: [], sohbetler: [], yol: null, no: null, sohbet: null,
            ajan: null, mod: 'sor', ekran: 'sohbet', kotalar: {}, taslak: {}, araclar: null,
            ayar: {}, bekleyen: null, devir: null, skill: null, eksik: null };
const HAL = { 'çalışıyor': 'çalışıyor', bekliyor: 'onayını bekliyor', plan: 'planı hazır', mesaj: 'mesajını bekliyor', durduruldu: 'durduruldu', 'yarım': 'yarım kaldı', 'yanıtladı': 'yanıtladı', bitti: 'bitti' };
const KAPALI = 'Araçlar kapanmış. Terminalde “araclar sohbet” ile yeniden aç.';

// --- dil: Türkçe metin anahtardır, İngilizcesi en.js içindedir ---
let kaliplar = null;
function cevir(metin) {
  if (d.ayar?.dil !== 'en' || typeof metin !== 'string' || !/\p{L}/u.test(metin) || typeof EN === 'undefined') return metin;
  const oz = metin.trim();
  if (Object.hasOwn(EN, oz)) return metin.replace(oz, () => EN[oz]);
  // "{0} dosya" gibi kalıplar; parçalar da çevrilir.
  kaliplar ||= EN_KALIP.map(([tr, en]) => [new RegExp('^' + tr.split(/\{\d\}/).map(x => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('([^]*?)') + '$'), [...tr.matchAll(/\{(\d)\}/g)].map(m => Number(m[1])), en]);
  for (const [desen, sira, en] of kaliplar) {
    const m = oz.match(desen);
    if (m) return metin.replace(oz, () => en.replace(/\{(\d)\}/g, (_, n) => cevir(m[sira.indexOf(Number(n)) + 1])).replace(/\b1 (\w+ )?(file|action|commit|chat|part|request|note|day|project|line|folder|backup)s\b/g, '1 $1$2'));
  }
  const iki = oz.indexOf(':') + 1;
  if (iki && iki < oz.length && Object.hasOwn(EN, oz.slice(0, iki))) return metin.replace(oz, () => EN[oz.slice(0, iki)] + oz.slice(iki));
  if (/^· /.test(oz)) return metin.replace(oz, () => '· ' + cevir(oz.slice(2)));
  if (oz.includes(' · ')) return metin.split(' · ').map(cevir).join(' · ');
  return metin;
}
const CEVRILEN = ['aria-label', 'title', 'placeholder', 'label', 'alt'], asil = new WeakMap();
function dilUygula() {
  // Sayfadaki sabit metinler; sonradan çizilenler h() içinde çevrilir.
  const kok = document.documentElement;
  if (!document.createTreeWalker) return;
  kok.setAttribute('lang', d.ayar?.dil === 'en' ? 'en' : 'tr');
  for (const alan of ['#yan', 'header', '#yazma', '#sohbet-ara', '#komutlar', '#okunmayan-don']) {
    const bas = document.querySelector(alan), gezgin = document.createTreeWalker(bas, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    for (let n = bas; n; n = gezgin.nextNode()) {
      if (n.closest?.('#sohbetler, #baslik, #alt, [translate=no]') || n.parentElement?.closest('#sohbetler, #baslik, #alt, textarea, [translate=no]')) continue;
      const eski = asil.get(n) || (n.nodeType === 3 ? { metin: n.nodeValue } : Object.fromEntries(CEVRILEN.filter(a => n.hasAttribute(a)).map(a => [a, n.getAttribute(a)])));
      asil.set(n, eski);
      if (n.nodeType === 3) n.nodeValue = cevir(eski.metin); else for (const [a, v] of Object.entries(eski)) n.setAttribute(a, cevir(v));
    }
  }
}
function onayla(metin, ek = {}) {
  const dlg = el('onay-modal');
  if (!dlg || typeof dlg.showModal !== 'function') return Promise.resolve(Boolean(confirm(cevir(metin))));
  const tehlike = ek.tehlike ?? /silinsin mi|kaldırılsın mı|unutulsun mu|geri getirilemez/i.test(String(metin || ''));
  return new Promise(coz => {
    let bitti = false;
    const kapat = sonuc => {
      if (bitti) return;
      bitti = true;
      dlg.removeEventListener?.('close', onCancel);
      if (dlg.open) dlg.close();
      coz(!!sonuc);
    };
    // Kapanma olayı gecikmeli gelir: önceki sorununki, hemen ardından açılan yeni soruyu yanıtlamasın.
    const onCancel = () => { if (!dlg.open) kapat(false); };
    dlg.addEventListener('close', onCancel);
    const onayBtn = h('button', { type: 'button', class: tehlike ? 'dugme tehlike' : 'dugme ana', onclick: () => kapat(true) }, ek.onay || 'Onayla');
    const vazgecBtn = h('button', { type: 'button', class: 'dugme', onclick: () => kapat(false) }, ek.vazgec || 'Vazgeç');
    dlg.replaceChildren(h('div', { class: 'onay-ic' },
      h('h2', {}, ek.baslik || 'Onay'),
      h('p', {}, metin),
      h('div', { class: 'onay-eylem' }, vazgecBtn, onayBtn)));
    dlg.showModal();
    (tehlike ? vazgecBtn : onayBtn).focus?.();
  });
}
function kisayollarAc() {
  const dlg = el('kisayollar-modal');
  if (!dlg || typeof dlg.showModal !== 'function') return;
  if (dlg.open) { dlg.close(); return; }
  const satirlar = [
    ['Ctrl + K', 'Ortak arama (komut paleti)'],
    ['Alt + 1–6', 'Ortak aramada sonuç türünü seç'],
    ['Ctrl + ,', 'Ayarları aç / kapat'],
    ['Ctrl + B', 'Kenar çubuğunu daralt / genişlet'],
    ['Ctrl + N', 'Yeni sohbet başlat'],
    ['Ctrl + F', 'Sohbet içinde ara'],
    ['Shift + Tab', 'Sohbet modunu değiştir'],
    ['Ctrl + /', 'Kısayolları göster'],
    ['Esc', 'Açık menü veya pencereyi kapat'],
  ];
  dlg.replaceChildren(h('div', { class: 'kisayol-ic' },
    h('div', { class: 'kisayol-ust' }, h('h2', {}, 'Klavye kısayolları'),
      h('button', { type: 'button', class: 'simge ayar-kapat', 'aria-label': 'Kapat', onclick: () => dlg.close() }, '×')),
    h('div', { class: 'kisayol-liste' }, satirlar.map(([tus, ad]) =>
      h('div', { class: 'kisayol-satir' }, h('span', {}, ad), h('kbd', {}, ham(tus)))))));
  dlg.showModal();
}

// --- yardımcılar ---
function h(ad, ozellik, ...icerik) {
  const e = document.createElement(ad);
  for (const [k, v] of Object.entries(ozellik || {})) {
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v === true) e.setAttribute(k, '');
    else if (v !== false && v != null) e.setAttribute(k, CEVRILEN.includes(k) ? cevir(v) : v);
  }
  e.append(...icerik.flat(3).filter(x => x != null && x !== false).map(cevir));
  return e;
}
function simge(ad) {
  const ns = 'http://www.w3.org/2000/svg', s = document.createElementNS(ns, 'svg'), u = document.createElementNS(ns, 'use');
  s.setAttribute('aria-hidden', 'true'); u.setAttribute('href', '#i-' + ad); s.append(u);
  return s;
}
const ham = metin => document.createTextNode ? document.createTextNode(metin ?? '') : String(metin ?? '');  // kullanıcının ya da projenin metni: çevrilmez
const gorevAlir = a => !a.yerel || !!d.ayar?.yerel_gorev;
const gorevAjanlari = () => d.asistanlar.filter(gorevAlir);
const asistan = ad => d.asistanlar.find(a => a.ad === ad) || { ad, baslik: ad || '', harf: '?', renk: '#5c616b', modlar: [], kurulu: false };
const modAdi = ad => (d.modlar.find(m => m.ad === ad) || {}).baslik || ad;
const proje = () => d.projeler.find(p => p.yol === d.yol);
const canli = () => d.sohbet && d.sohbet.turlar.find(t => t.canli);
const bekleyenVar = t => t.ogeler.some(o => o.karar === 'bekliyor');
function rozet(ad) {
  if (['claude', 'antigravity', 'codex'].includes(ad)) {
    return h('span', { class: 'rozet logo logo-' + ad, 'aria-hidden': 'true' });
  }
  const a = asistan(ad), e = h('span', { class: 'rozet', 'aria-hidden': 'true' }, a.harf || a.baslik?.[0] || '?');
  e.style.background = a.renk || '#356b68';
  return e;
}
const acikBildirimler = new Map();
function uyar(metin, ek = {}) {
  const e = el('uyari');
  if (e) { e.textContent = cevir(metin || ''); e.hidden = true; }
  if (!metin) { acikBildirimler.get('uyari-baglanti')?.(); return; }
  const metinStr = String(metin);
  const baglanti = metinStr === KAPALI || metinStr === 'Araçlar kapatıldı.';
  const basari = /^Yanıt kopyalandı|^Parola koruması/.test(metinStr);
  const bilgi = /Güvenli açılış|sır maskelendi|kullanılabilir skill yok|başka sohbet yok|Silinebilecek sohbet yok|Yanıt bitince oynatabilirsin/.test(metinStr) || (d.yeniSurum && metinStr === d.yeniSurum);
  const tur = ek.tur || (basari ? 'basari' : bilgi ? 'uyari' : 'hata');
  const baslik = ek.baslik || (baglanti ? 'Bağlantı' : basari ? 'Araçlar' : 'Uyarı');
  const sure = ek.sure ?? (basari ? 3800 : baglanti ? 6500 : 5500);
  const anahtar = ek.anahtar || (baglanti ? 'uyari-baglanti' : 'uyari:' + cevir(metinStr));
  bildirimGoster(metinStr, { baslik, tur, sure, anahtar, eylem: ek.eylem || null });
}
function servisUyariCiz() {
  const kutu = el('servis-uyari');
  if (kutu) { kutu.hidden = true; kutu.replaceChildren(); }
  const gizli = d.servisGizle ||= new Set();
  const uyarilar = (d.servisler || []).filter(s => s.durum === 'uyari' && !gizli.has(s.ad));
  const bildirilen = d.servisBildirildi ||= new Set();
  for (const ad of [...bildirilen]) {
    if (!uyarilar.some(s => s.ad === ad)) bildirilen.delete(ad);
  }
  for (const s of uyarilar) {
    if (!bildirilen.has(s.ad)) {
      bildirilen.add(s.ad);
      bildirimGoster(`${s.baslik}: ${cevir(s.mesaj)}`, {
        baslik: 'İsteğe bağlı servis uyarısı', tur: 'uyari', sure: 7000, anahtar: 'servis:' + s.ad,
        eylem: s.ad === 'ollama' ? { ad: 'Tekrar dene', is: async () => {
          bildirilen.delete('ollama');
          const y = await iste('servis_baslat', { ad: 'ollama' });
          d.servisler = y.servisler || d.servisler; servisUyariCiz();
          if (d.ayarAcik || d.ekran === 'ayarlar') ayarlarCiz();
        } } : null
      });
    }
  }
}
function sayfaDilimi(liste, sayfa, boyut) {
  const toplam = liste.length, toplamSayfa = Math.max(1, Math.ceil(toplam / boyut));
  const aktif = Math.min(Math.max(1, Number(sayfa) || 1), toplamSayfa);
  const bas = (aktif - 1) * boyut;
  return { ogeler: liste.slice(bas, bas + boyut), sayfa: aktif, toplamSayfa, bas: toplam ? bas + 1 : 0, son: Math.min(toplam, bas + boyut), toplam };
}
function sayfalamaCubugu(dilim, git) {
  if (dilim.toplamSayfa <= 1) return null;
  const { sayfa, toplamSayfa, bas, son, toplam } = dilim;
  const numaralar = [];
  for (let i = 1; i <= toplamSayfa; i++) {
    if (i === 1 || i === toplamSayfa || Math.abs(i - sayfa) <= 1) numaralar.push(i);
    else if (numaralar.at(-1) !== '…') numaralar.push('…');
  }
  return h('nav', { class: 'sayfalama', 'aria-label': 'Sayfalama' },
    h('span', { class: 'sayfalama-bilgi', role: 'status' }, cevir(`Sayfa ${sayfa} / ${toplamSayfa}`) + ` · ${bas}–${son} / ${toplam}`),
    h('div', { class: 'sayfalama-dugmeler' },
      h('button', { type: 'button', class: 'dugme kucuk-dugme', disabled: sayfa <= 1, onclick: () => git(sayfa - 1) }, 'Önceki'),
      numaralar.map(n => n === '…' ? h('span', { class: 'sayfalama-nokta', 'aria-hidden': 'true' }, '…')
        : h('button', { type: 'button', class: 'dugme kucuk-dugme' + (n === sayfa ? ' ana' : ''),
            'aria-current': n === sayfa ? 'page' : null, onclick: () => git(n) }, String(n))),
      h('button', { type: 'button', class: 'dugme kucuk-dugme', disabled: sayfa >= toplamSayfa, onclick: () => git(sayfa + 1) }, 'Sonraki')));
}
let tostSaati;
function bildirimGoster(metin, secenekler = {}) {
  const { baslik = 'Araçlar', tur = 'bilgi', sure = 4500, eylem = null, anahtar = '' } = secenekler;
  const kap = el('bildirimler');
  if (!kap || typeof kap.append !== 'function') return;
  if (anahtar && acikBildirimler.has(anahtar)) return acikBildirimler.get(anahtar);
  const kaldir = () => {
    kart.remove?.();
    const kalanlar = kap.children || kap.alt || [];
    if (!kalanlar.length) { try { kap.hidePopover?.(); } catch {} }
  };
  const kapat = () => {
    if (kart._kapandi) return;
    kart._kapandi = true;
    if (anahtar && acikBildirimler.get(anahtar) === kapat) acikBildirimler.delete(anahtar);
    if (typeof clearTimeout === 'function' && zaman) clearTimeout(zaman);
    kart.classList?.add('kapaniyor');
    if (typeof setTimeout === 'function') setTimeout(kaldir, 190); else kaldir();
  };
  if (anahtar) acikBildirimler.set(anahtar, kapat);
  const kart = h('div', { class: `bildirim-kart ${tur}`, role: tur === 'hata' ? 'alert' : 'status' },
    h('div', { class: 'bildirim-ust' }, h('strong', {}, baslik),
      h('button', { type: 'button', class: 'bildirim-kapat', 'aria-label': 'Bildirimi kapat', onclick: kapat }, '×')),
    h('p', { class: 'bildirim-metin' }, metin),
    eylem ? h('div', { class: 'bildirim-eylem' }, h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { await eylem.is(); kapat(); }) }, eylem.ad)) : null,
    sure > 0 ? h('div', { class: 'bildirim-sure', style: `--bildirim-sure:${sure}ms` }) : null);
  kart.kapat = kapat;
  kap.append(kart);
  try { if (!kap.matches?.(':popover-open')) kap.showPopover?.(); } catch {}
  const cocuklar = kap.children || kap.alt || [];
  if (cocuklar.length > 4) { const ilk = cocuklar[0]; ilk?.kapat?.(); ilk?.remove?.(); }  // anahtarı da bırakılsın, aynı uyarı sonra yine görünebilsin
  let kalan = sure, baslaAn = Date.now(), zaman = null;
  const baslat = () => {
    if (kalan <= 0 || typeof setTimeout !== 'function') return;
    baslaAn = Date.now();
    zaman = setTimeout(kapat, kalan);
  };
  kart.addEventListener?.('mouseenter', () => { if (zaman) { if (typeof clearTimeout === 'function') clearTimeout(zaman); zaman = null; kalan = Math.max(400, kalan - (Date.now() - baslaAn)); } });
  kart.addEventListener?.('mouseleave', baslat);
  baslat();
  return kapat;
}
function tost(metin, ek = {}) {  // kısa onay bildirimi; köşe kartı olarak görünür ve ekran okuyucuya okunur
  const e = el('tost');
  if (e) {
    e.replaceChildren(simge('tamam'), h('span', {}, metin));
    e.hidden = true;
  }
  bildirimGoster(metin, { baslik: ek.baslik || 'Araçlar', tur: ek.tur || 'basari', sure: ek.sure ?? 3600, eylem: ek.eylem || null });
}
const iskelet = (...satirlar) => h('div', { class: 'iskelet-kutu', role: 'status', 'aria-label': cevir('Yükleniyor') },  // satır: [boy, adet]; boy kisa | orta | uzun
  satirlar.map(([boy, adet = 1]) => adet > 1
    ? h('div', { class: 'iskelet-sira' }, Array.from({ length: adet }, () => h('div', { class: 'iskelet ' + boy })))
    : h('div', { class: 'iskelet ' + boy })));
const turBaslangic = {};  // canlı turun bu pencerede ilk görüldüğü an; geçen süre için
function sureSayaci(anahtar) {
  turBaslangic[anahtar] = turBaslangic[anahtar] || Date.now();
  const e = h('span', { class: 'sure-sayac', 'data-bas': String(turBaslangic[anahtar]) });
  e.textContent = sayacMetni(turBaslangic[anahtar]);
  return e;
}
const sayacMetni = bas => { const sn = Math.max(0, Math.floor((Date.now() - bas) / 1000)); return sn < 60 ? `${sn} sn` : `${Math.floor(sn / 60)} dk ${sn % 60} sn`; };
if (typeof setInterval === 'function') setInterval(() => { for (const e of document.querySelectorAll?.('.sure-sayac[data-bas]') || []) e.textContent = sayacMetni(Number(e.dataset.bas)); }, 1000);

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
const adresCoz = adres => { try { return decodeURI(adres); } catch { return adres; } };  // yarım kalmış %… bütün yanıtı düşürmesin
function satirIci(metin) {
  const sonuc = [], kalip = /`([^`]+)`|\*\*([^*]+)\*\*|\[([^\]]+)\]\((https?:\/\/[^\s)]+|file:\/\/[^\s)]+)\)/g;
  let son = 0, m;
  while ((m = kalip.exec(metin))) {
    if (m.index > son) sonuc.push(ham(metin.slice(son, m.index)));
    sonuc.push(m[1] ? h('code', {}, ham(m[1])) : m[2] ? h('strong', {}, ham(m[2])) : m[4].startsWith('file:') ? h('code', { title: adresCoz(m[4]) }, ham(m[3])) : h('a', { href: m[4], target: '_blank', rel: 'noreferrer', title: m[4] }, ham(m[3])));
    son = kalip.lastIndex;
  }
  if (son < metin.length) sonuc.push(ham(metin.slice(son)));
  return sonuc;
}
const KOD_KW = /\b(?:async|await|break|case|catch|class|const|continue|def|elif|else|enum|export|extends|false|finally|fn|for|from|func|function|if|impl|import|in|interface|let|match|mod|mut|new|None|null|pub|raise|return|self|static|struct|super|switch|this|throw|trait|true|True|False|try|type|typeof|undefined|use|var|void|while|with|yield)\b/;
function kodRenklendir(kod) {
  if (!kod || kod.length > 16000) return [ham(kod)];
  const desen = /(\/\/[^\n]*|#[^\n]*|\/\*[\s\S]*?\*\/)|('(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`)|\b(\d+(?:\.\d+)?)\b|\b(async|await|break|case|catch|class|const|continue|def|elif|else|enum|export|extends|false|finally|fn|for|from|func|function|if|impl|import|in|interface|let|match|mod|mut|new|None|null|pub|raise|return|self|static|struct|super|switch|this|throw|trait|true|True|False|try|type|typeof|undefined|use|var|void|while|with|yield)\b/g;
  const parcalar = [];
  let son = 0, m;
  while ((m = desen.exec(kod))) {
    if (m.index > son) parcalar.push(ham(kod.slice(son, m.index)));
    const sinif = m[1] ? 'tok-com' : m[2] ? 'tok-str' : m[3] ? 'tok-num' : 'tok-kw';
    parcalar.push(h('span', { class: sinif }, ham(m[0])));
    son = desen.lastIndex;
  }
  if (son < kod.length) parcalar.push(ham(kod.slice(son)));
  return parcalar;
}
function tabloSatiri(s) {
  return s.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map(x => x.trim());
}
// sabit verilirse, sonradan gelen metinle değişmeyecek baş kısım oraya yazılır: { boy: karakter, oge: öge sayısı }.
function bicimle(metin, sabit) {
  const kok = h('div', { class: 'metin' }), satirlar = metin.split('\n');
  let par = [], liste = null;
  const bitir = () => { if (par.length) kok.append(h('p', {}, satirIci(par.join('\n')))); par = []; };
  for (let i = 0; i < satirlar.length; i++) {
    const s = satirlar[i];
    if (sabit && i && i < satirlar.length - 1 && !liste && !par.length) { sabit.satir = i; sabit.oge = kok.childNodes.length; }
    const kodBas = s.match(/^\s*```([\w.+#-]*)/);
    if (kodBas) {
      bitir(); liste = null;
      const dil = (kodBas[1] || '').trim(), govde = [];
      while (++i < satirlar.length && !/^\s*```\s*$/.test(satirlar[i])) govde.push(satirlar[i]);
      const kod = govde.join('\n');
      const kopyala = h('button', { type: 'button', class: 'kod-kopyala', 'aria-label': 'Kodu kopyala', onclick: async e => {
        const b = e.currentTarget;  // beklemeden sonra boşalır
        try {
          await navigator.clipboard.writeText(kod);
          b.replaceChildren(simge('tamam'), cevir('Kopyalandı'));
          setTimeout(() => b.replaceChildren(simge('kopyala'), cevir('Kopyala')), 1500);
        } catch { uyar('Kopyalanamadı.'); }
      } }, simge('kopyala'), 'Kopyala');
      const ust = h('div', { class: 'kod-ust' }, h('span', { class: 'kod-dil' }, ham(dil || 'kod')), kopyala);
      kok.append(h('div', { class: 'kod-kutu' }, ust, h('pre', { tabindex: '0' }, h('code', {}, dil ? kodRenklendir(kod) : ham(kod)))));
      continue;
    }
    if (/^\s*(?:---+|___+|\*\*\*+)\s*$/.test(s)) { bitir(); liste = null; kok.append(h('hr')); continue; }
    if (/^\s*>\s?/.test(s)) {
      bitir(); liste = null;
      const alinti = [s.replace(/^\s*>\s?/, '')];
      while (i + 1 < satirlar.length && /^\s*>\s?/.test(satirlar[i + 1])) alinti.push(satirlar[++i].replace(/^\s*>\s?/, ''));
      kok.append(h('blockquote', { class: 'md-alinti' }, satirIci(alinti.join('\n'))));
      continue;
    }
    if (s.includes('|') && i + 1 < satirlar.length && /^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)+\|?\s*$/.test(satirlar[i + 1])) {
      bitir(); liste = null;
      const basliklar = tabloSatiri(s);
      i++; // ayırıcı satırı geç
      const govdeSatirlar = [];
      while (i + 1 < satirlar.length && satirlar[i + 1].includes('|') && satirlar[i + 1].trim()) {
        govdeSatirlar.push(tabloSatiri(satirlar[++i]));
      }
      kok.append(h('div', { class: 'md-tablo-kap' }, h('table', { class: 'md-tablo' },
        h('thead', {}, h('tr', {}, basliklar.map(b => h('th', {}, satirIci(b))))),
        h('tbody', {}, govdeSatirlar.map(r => h('tr', {}, basliklar.map((_, k) => h('td', {}, satirIci(r[k] || '')))))))));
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
  if (sabit?.satir) sabit.boy = satirlar.slice(0, sabit.satir).join('\n').length + 1;
  return kok;
}
// Akan yanıt: bitmiş paragraflar yerinde kalır, yalnızca metnin sonu yeniden çizilir. Bitenler 40'lık iç
// gruplarda durur; tek satır eklenince tarayıcı bütün paragrafları yeniden ölçmesin. Görünüm aynıdır.
let akan = null;
function akaniEkle() {
  const sabit = { boy: 0, oge: 0 }, yeni = [...bicimle(akan.oge.metin.slice(akan.boy), sabit).childNodes];
  for (const x of yeni.slice(0, sabit.oge)) {
    if (!akan.grup || akan.grup.childNodes.length >= 40) akan.kap.append(akan.grup = h('div', { class: 'metin' }));
    akan.grup.append(x);
  }
  akan.son = yeni.slice(sabit.oge);
  akan.kap.append(...akan.son);
  akan.boy += sabit.boy; akan.uzunluk = akan.oge.metin.length;
}
function akanBicimle(oge) {
  akan = { oge, kap: h('div', { class: 'metin' }), grup: null, son: [], boy: 0, uzunluk: 0 };
  akaniEkle();
  return akan.kap;
}
function akaniUzat(oge) {
  if (!akan || akan.oge !== oge || !akan.kap.isConnected || oge.metin.length < akan.uzunluk ||
      akan.son.some(x => x.contains(document.activeElement))) return false;
  akan.son.forEach(x => x.remove());
  akaniEkle();
  return true;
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
// Arka arkaya silinen ve eklenen satırları yan yana eşler: [[eski, yeni], ...]
function farkEsle(satirlar) {
  const sonuc = [];
  for (let i = 0; i < satirlar.length;) {
    if (satirlar[i][1] !== '-' && satirlar[i][1] !== '+') { sonuc.push([satirlar[i], satirlar[i]]); i++; continue; }
    const eski = [], yeni = [];
    while (satirlar[i]?.[1] === '-') eski.push(satirlar[i++]);
    while (satirlar[i]?.[1] === '+') yeni.push(satirlar[i++]);
    for (let k = 0; k < Math.max(eski.length, yeni.length); k++) sonuc.push([eski[k] || null, yeni[k] || null]);
  }
  return sonuc;
}
// İki satırın ortak başı ve sonu dışında kalan değişen kısmını işaretler.
function kelimeFarki(metin, diger) {
  if (diger == null || metin === diger) return [ham(metin)];
  let bas = 0, son = 0;
  while (bas < metin.length && bas < diger.length && metin[bas] === diger[bas]) bas++;
  while (son < metin.length - bas && son < diger.length - bas && metin.at(-1 - son) === diger.at(-1 - son)) son++;
  const orta = metin.slice(bas, metin.length - son);
  if (!orta || (bas + son) * 3 < metin.length) return [ham(metin)];  // satır baştan yazılmışsa işaret yalnızca gürültü olur
  return [ham(metin.slice(0, bas)), h('mark', {}, ham(orta)), ham(metin.slice(metin.length - son))];
}
function farkGoster(oge, { yanYana = false, boslukGizle = false } = {}) {
  const k = h('div', { class: 'fark' + (yanYana ? ' yan-yana' : ''), tabindex: '0', role: 'group', 'aria-label': 'Değişen satırlar' });
  const satirlar = boslukGizle ? farkEsle(oge.fark).flatMap(([a, b]) => a === b ? [a] : [a, b].filter(x => x && x[2].trim()).length === 2 && a[2].replace(/\s+/g, '') === b[2].replace(/\s+/g, '')
    ? [[b[0], ' ', b[2]]] : [a, b].filter(x => x?.[2].trim())) : oge.fark;
  if (yanYana) {
    const hucre = (s, diger) => h('div', { class: !s ? 'bos' : s[1] === '+' ? 'ekle' : s[1] === '-' ? 'cikar' : null },
      h('span', {}, s?.[0] == null ? '' : String(s[0])), h('span', {}, s ? kelimeFarki(s[2], s[1] === ' ' || s[1] === '…' ? null : diger?.[2]) : ''));
    for (const [a, b] of farkEsle(satirlar)) k.append(hucre(a, b), hucre(b, a));
    if (oge.kalan) k.append(h('div', {}, h('span', {}), h('span', {}, `… ${oge.kalan} satır daha`)));
    return k;
  }
  for (const [no, im, metin] of satirlar) {
    k.append(h('div', { class: im === '+' ? 'ekle' : im === '-' ? 'cikar' : null }, h('span', {}, no == null ? '' : String(no)), h('span', {}, ham(im + ' ' + metin))));
  }
  if (oge.kalan) k.append(h('div', {}, h('span', {}), h('span', {}, `… ${oge.kalan} satır daha`)));
  return k;
}
// --- ekler: dosya seçme, sürükleyip bırakma, yapıştırma ve görsel kırpma ---
const EK_SINIR_BAYT = 10 * 1024 * 1024, EK_SAYISI = 10;
function ekDosyaDogrula(dosyalar) {
  return [...(dosyalar || [])].map(f => ({
    ad: f.name, boyut: f.size, asildi: f.size > EK_SINIR_BAYT,
    etiket: `${f.name} (${(f.size / 1024).toFixed(1)} KB${f.size > EK_SINIR_BAYT ? ' · 10 MB sınırı aşıldı' : ''})`,
  }));
}
function gorselKirpKutu(en, boy, { x = 0, y = 0, genislik = en, yukseklik = boy } = {}) {
  const cx = Math.max(0, Math.min(en - 1, Math.round(x)));
  const cy = Math.max(0, Math.min(boy - 1, Math.round(y)));
  return { x: cx, y: cy, genislik: Math.max(1, Math.min(en - cx, Math.round(genislik))), yukseklik: Math.max(1, Math.min(boy - cy, Math.round(yukseklik))) };
}
const ekler = () => (d.ekler ||= {})[d.no || d.yol] ||= [];
const base64 = dosya => new Promise((tamam, hata) => {
  const o = new FileReader();
  o.onload = () => tamam(o.result.slice(o.result.indexOf(',') + 1)); o.onerror = () => hata(new Error('Dosya okunamadı.'));
  o.readAsDataURL(dosya);
});
async function ekEkle(dosyalar) {
  const liste = ekler(), gelen = [...dosyalar], buyuk = ekDosyaDogrula(gelen).filter(x => x.asildi);
  if (buyuk.length) throw new Error('10 MB’tan büyük dosya eklenemez: ' + buyuk.map(x => x.ad).join(', '));
  if (liste.length + gelen.length > EK_SAYISI) throw new Error(`Bir mesaja en çok ${EK_SAYISI} dosya eklenebilir.`);
  for (const f of gelen) {
    const y = await iste('ek_yukle', { ad: f.name || 'görsel.png', veri: await base64(f) });
    liste.push({ ...y, dosya: f, url: y.gorsel ? URL.createObjectURL(f) : null });
    ekCiz();
  }
}
function ekKaldir(liste, ek) {
  liste.splice(liste.indexOf(ek), 1); if (ek.url) URL.revokeObjectURL(ek.url);
  iste('ek_sil', { kimlik: ek.id }).catch(() => {}); ekCiz();
}
function ekCiz() {
  const liste = ekler(), kutu = el('ekler');
  kutu.hidden = !liste.length || d.ekran !== 'sohbet';
  kutu.replaceChildren(...liste.map(x => h('span', { class: 'ek' }, x.url ? h('img', { src: x.url, alt: '' }) : null, h('span', { class: 'ek-ad', title: x.ad }, ham(x.ad)),
    x.url && !x.ad.toLowerCase().endsWith('.gif') ? h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: dene(() => kirpAc(liste, x)) }, 'Kırp') : null,
    h('button', { type: 'button', class: 'dugme kucuk-dugme', 'aria-label': `${x.ad} ekini kaldır`, onclick: () => ekKaldir(liste, x) }, '✕'))));
}
async function kirpAc(liste, ek) {
  const pencere = el('kirp'), img = new Image();
  await new Promise((t, r) => { img.onload = t; img.onerror = () => r(new Error('Görsel açılamadı.')); img.src = ek.url; });
  const tuval = h('canvas', { 'aria-label': 'Kırpılacak görsel', role: 'img' }), c = tuval.getContext('2d');
  const oran = Math.min(1, 900 / img.width, 560 / img.height);
  tuval.width = Math.max(1, Math.round(img.width * oran)); tuval.height = Math.max(1, Math.round(img.height * oran));
  let secim = { x: 0, y: 0, genislik: img.width, yukseklik: img.height }, bas = null;
  const alanlar = [['x', 'Sol'], ['y', 'Üst'], ['genislik', 'Genişlik'], ['yukseklik', 'Yükseklik']].map(([k, ad]) => {
    const g = h('input', { class: 'girdi', type: 'number', min: '0', 'aria-label': ad, onchange: () => { secim = gorselKirpKutu(img.width, img.height, { ...secim, [k]: Number(g.value) }); ciz(); } });
    return [k, ad, g];
  });
  const ciz = () => {
    c.clearRect(0, 0, tuval.width, tuval.height); c.drawImage(img, 0, 0, tuval.width, tuval.height);
    c.fillStyle = 'rgba(0,0,0,.55)'; c.beginPath(); c.rect(0, 0, tuval.width, tuval.height);
    c.rect(secim.x * oran, secim.y * oran, secim.genislik * oran, secim.yukseklik * oran); c.fill('evenodd');
    for (const [k, , g] of alanlar) g.value = secim[k];
  };
  const nokta = e => { const r = tuval.getBoundingClientRect(); return [(e.clientX - r.left) * img.width / r.width, (e.clientY - r.top) * img.height / r.height]; };
  tuval.onpointerdown = e => { bas = nokta(e); tuval.setPointerCapture(e.pointerId); };
  tuval.onpointermove = e => {
    if (!bas) return;
    const [x, y] = nokta(e);
    secim = gorselKirpKutu(img.width, img.height, { x: Math.max(0, Math.min(x, bas[0])), y: Math.max(0, Math.min(y, bas[1])), genislik: Math.abs(x - bas[0]), yukseklik: Math.abs(y - bas[1]) }); ciz();
  };
  tuval.onpointerup = () => { bas = null; };
  pencere.replaceChildren(h('h2', {}, 'Görseli kırp'), h('p', { class: 'soluk kucuk' }, 'Görselin üzerinde sürükleyerek seç ya da ölçüleri yaz.'), tuval,
    h('div', { class: 'alan' }, alanlar.map(([, ad, g]) => h('label', { class: 'olcu' }, ad, g))),
    h('div', { class: 'alan' }, h('button', { type: 'button', class: 'dugme ana', onclick: dene(async () => {
      const k = h('canvas'); k.width = secim.genislik; k.height = secim.yukseklik;
      k.getContext('2d').drawImage(img, secim.x, secim.y, secim.genislik, secim.yukseklik, 0, 0, secim.genislik, secim.yukseklik);
      const b = await new Promise(t => k.toBlob(t, 'image/png'));
      const f = new File([b], ek.ad.replace(/\.[^.]+$/, '') + '.png', { type: 'image/png' });
      const y = await iste('ek_yukle', { ad: f.name, veri: await base64(f) }), i = liste.indexOf(ek);
      if (i < 0) return pencere.close();
      liste[i] = { ...y, dosya: f, url: URL.createObjectURL(f) }; URL.revokeObjectURL(ek.url);
      iste('ek_sil', { kimlik: ek.id }).catch(() => {}); pencere.close(); ekCiz();
    }) }, 'Kırp'), h('button', { type: 'button', class: 'dugme', onclick: () => pencere.close() }, 'Vazgeç')));
  ciz(); pencere.showModal();
}
function ekOgesi(oge) {
  const no = d.cizilen || d.no;
  return h('div', { class: 'ekler' }, oge.ekler.map(x => {
    const e = h('span', { class: 'ek' }, h('span', { class: 'ek-ad', title: x.ad }, ham(x.ad)));
    if (x.gorsel) {
      const img = h('img', { alt: x.ad }), ad = 'ek-' + x.id;
      resimAl(ad, 'ek_oku', { no, kimlik: x.id }).then(veri => { img.src = veri; }).catch(() => {});
      e.prepend?.(img);
    }
    return e;
  }));
}
function izinFarki(oge) {
  const kutu = h('div', {}), tercih = ad => typeof localStorage !== 'undefined' && localStorage.getItem(ad) === '1';
  const ciz = () => kutu.replaceChildren(h('div', { class: 'fark-secim' }, [['yanYana', 'Yan yana'], ['boslukGizle', 'Yalnızca boşluk değişenleri gizle']].map(([ad, yazi]) =>
    h('button', { type: 'button', class: 'dugme kucuk-dugme', 'aria-pressed': String(tercih(ad)), onclick: () => { localStorage.setItem(ad, tercih(ad) ? '0' : '1'); ciz(); } }, yazi))),
    farkGoster(oge, { yanYana: tercih('yanYana'), boslukGizle: tercih('boslukGizle') }));
  ciz();
  return kutu;
}
const GORSEL_MI = /\.(png|jpe?g|gif|webp)$/i;
function gorselFark(oge, tur) {
  const adlar = oge.dosyalar.filter(y => GORSEL_MI.test(y));
  if (!adlar.length || !tur.no) return null;
  const no = d.cizilen || d.no, sonuc = h('div', {});
  return h('details', { class: 'metin' }, h('summary', {}, 'Görselin önceki halini gör'), h('div', { class: 'alan' }, adlar.map(y => h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: dene(async () => {
    const v = await iste('gorsel_fark', { no, tur: tur.no, dosya: y });
    const kare = (ad, veri) => h('figure', {}, h('figcaption', { class: 'soluk kucuk' }, ad), veri ? h('img', { src: veri, alt: `${y} · ${ad}` }) : h('p', { class: 'soluk' }, 'Yok'));
    const ust = v.eski && v.yeni ? h('figure', {}, h('figcaption', { class: 'soluk kucuk' }, 'Fark (siyah yerler aynı)'), h('div', { class: 'ust-uste' }, h('img', { src: v.eski, alt: '' }), h('img', { src: v.yeni, alt: `${y} · Fark` }))) : null;
    sonuc.replaceChildren(h('div', { class: 'gorsel-fark' }, kare('Önce', v.eski), kare('Şimdi', v.yeni), ust));
  }) }, ham(y)))), sonuc);
}
function izinKarti(oge) {
  const dosya = oge.izin === 'dosya', komut = oge.izin === 'komut';
  const icerik = oge.ikili
    ? h('div', { class: 'metin soluk' }, `İkili dosya · ${oge.ikili.boyut_metin} · ${oge.ikili.tur}`)
    : dosya ? (oge.fark.length ? izinFarki(oge) : farkGoster(oge)) : h('pre', { tabindex: '0' }, ham(komut ? oge.baslik : oge.ayrinti));
  if (oge.karar !== 'bekliyor') {
    const ad = oge.yasak ? 'Yasak, reddedildi' : oge.kural && oge.karar === 'kabul' ? 'Kuralla izin verildi' : oge.otomatik && oge.karar === 'kabul' ? 'Otomatik onaylandı' : { kabul: dosya ? 'Onaylandı' : 'İzin verildi', ret: 'Vazgeçildi', durduruldu: 'Durduruldu' }[oge.karar];
    const neden = oge.yasak ? `Yasak desen: ${oge.yasak}` : oge.kural ? `Proje kuralı: ${oge.kural}` : '';
    return h('details', { class: 'kart' }, h('summary', {}, h('strong', { class: oge.yasak ? 'hata' : null }, ad), ' ', h('span', { class: 'soluk' }, ham(oge.baslik.split('\n')[0].slice(0, 160)))),
      neden ? h('p', { class: 'metin soluk kucuk' }, neden) : null, icerik);
  }
  const yanitla = (kabul, hep = false) => dene(async e => {
    const dugmeler = [...e.target.closest('.kart').querySelectorAll('button')], basilan = e.target.closest('button');
    for (const b of dugmeler) b.disabled = true;
    basilan?.setAttribute('aria-busy', 'true');
    try { await iste('yanitla', { no: d.no, izin: oge.no, kabul, hep }); if (hep) tost(`Bu projede kural eklendi: ${oge.oneri}`); } catch (hata) { for (const b of dugmeler) b.disabled = false; basilan?.removeAttribute('aria-busy'); throw hata; }
    if (kabul) tost(dosya ? 'Değişiklik uygulandı' : komut ? 'Komut çalıştırılıyor' : 'İzin verildi');
    el('mesaj').focus();
  });
  const ozet = dosya ? oge.baslik + (oge.eklenen + oge.silinen ? ` · ${oge.eklenen} satır eklendi, ${oge.silinen} silindi` : '') : komut ? '' : oge.baslik;
  return h('section', { class: 'kart acik', 'aria-label': 'Onay isteği', 'data-atla': 'onay' },
    h('div', { class: 'kart-ust' }, h('strong', { class: 'izin-baslik' }, simge('kalkan'), dosya ? 'Bu değişiklik uygulansın mı?' : komut ? 'Bu komut çalışsın mı?' : 'Bu araç kullanılsın mı?'),
      komut && oge.etki ? h('span', { class: oge.etki.risk === 'yuksek' ? 'hata' : 'soluk' }, `[${oge.etki.rozet}] ${oge.etki.aciklama}`) : null,
      h('span', { class: oge.disarida ? 'hata' : 'soluk' }, (oge.disarida ? 'Proje dışında: ' : '') + ozet)),
    oge.engel ? h('p', { class: 'metin sorun' }, `Otomatik onay bunu sana bıraktı: ${oge.engel}`) : null,
    oge.cakisma ? h('p', { class: 'metin sorun' }, `${oge.cakisma} de bu dosyada çalışıyor. Uygularsan değişiklikler çakışabilir.`) : null,
    icerik,
    komut && oge.ayrinti && !oge.ayrinti.startsWith('{') ? h('div', { class: 'metin soluk' }, ham(oge.ayrinti)) : null,
    h('div', { class: 'kart-alt' },
      komut ? h('span', { class: 'konum' }, (oge.varsayilan || !oge.klasor ? 'Proje klasörü · ' : 'Çalışma klasörü · ') + (oge.klasor || d.sohbet.yol)) : null,
      h('button', { type: 'button', class: 'dugme ana', onclick: yanitla(true) }, dosya ? 'Uygula' : komut ? 'Çalıştır' : 'İzin ver'),
      oge.oneri ? h('button', { type: 'button', class: 'dugme', title: `Desen: ${oge.oneri}`, onclick: yanitla(true, true) }, 'Bu projede hep izin ver') : null,
      h('button', { type: 'button', class: 'dugme', onclick: yanitla(false) }, 'Vazgeç')),
    oge.oneri ? h('p', { class: 'metin soluk kucuk' }, `“Hep izin ver” bu deseni kaydeder: ${oge.oneri}`) : null);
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
  const izinler = (tur?.ogeler || []).filter(x => x.tur === 'izin' && x.izin === 'dosya' && x.karar === 'kabul');
  const eklenen = oge.eklenen ?? izinler.reduce((n, x) => n + (x.eklenen || 0), 0);
  const silinen = oge.silinen ?? izinler.reduce((n, x) => n + (x.silinen || 0), 0);
  const baslikYazi = oge.geri_alindi ? 'Geri alındı' : oge.sayi === 1 ? 'Değişti' : cevir(`${oge.sayi} dosya değişti`);
  return h('section', { class: 'kart degisen-kart', 'data-atla': 'fark' },
    h('div', { class: 'kart-ust degisen-ust' },
      h('span', { class: 'durum degisen-ozet' }, simge('tamam'),
        h('span', {},
          h('strong', {}, baslikYazi),
          oge.sayi === 1 ? [' ', ham(oge.dosyalar[0])] : (oge.geri_alindi ? ` ${oge.sayi} dosya` : ''),
          eklenen > 0 ? [' ', h('span', { class: 'git-fark-ekle' }, `+${eklenen}`)] : null,
          silinen > 0 ? [' ', h('span', { class: 'git-fark-cikar' }, `-${silinen}`)] : null,
          oge.bicimlenen?.length ? h('span', { class: 'soluk', title: oge.bicimlenen.join(', ') }, ` · ${oge.bicimlenen.length} ${cevir('dosya biçimlendirildi')}`) : null,
          oge.hatalar?.length ? h('span', { class: 'sorun', title: oge.hatalar.join('\n') }, ` · ${cevir('biçimlendirilemedi')}`) : null)),
      oge.geri && !oge.geri_alindi ? h('button', { type: 'button', class: 'dugme kucuk-dugme', disabled: !!canli(), onclick: dene(() => geriAl(tur.no, son)) }, son ? (oge.geri_alinan ? 'Kalanları geri al' : 'Geri al') : 'Bu yanıttan öncesine dön') : null,
      oge.yinele ? h('button', { type: 'button', class: 'dugme kucuk-dugme', disabled: !!canli(), title: 'Geri almayı iptal et, değişiklikleri yeniden uygula', onclick: dene(async () => { await iste('yinele', { no: d.no, tur: tur.no }); tost('Değişiklikler yeniden uygulandı'); }) }, 'Yinele') : null),
    oge.geri && !oge.geri_alindi && son && oge.sayi > 1 && oge.sayi === oge.dosyalar.length ? dosyaSecimi(oge, tur) : null,
    oge.sayi > 1 ? h('div', { class: 'metin soluk degisen-liste' }, oge.dosyalar.join(', ') + (oge.sayi > oge.dosyalar.length ? ' …' : '')) : null,
    d.vscode && tur.no && !oge.geri_alindi ? h('details', { class: 'metin' }, h('summary', {}, 'VS Code’da farkı aç'),
      h('div', { class: 'alan' }, oge.dosyalar.map(y => h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: dene(() => iste('vscode_ac', { no: d.no, tur: tur.no, dosya: y })) }, y)))) : null,
    gorselFark(oge, tur),
    oge.silinen_gruplar?.length ? h('div', { class: 'metin soluk' }, 'Silinenler: ' + oge.silinen_gruplar.map(g => `${g.klasor}/ (${g.sayi}): ${g.dosyalar.join(', ')}`).join(' · ')) : null,
    son && !oge.geri_alindi && !canli() && digerleri(tur.ajan).length ? h('div', { class: 'kart-alt' }, h('span', { class: 'soluk' }, 'İkinci görüş al:'),
      olcut, digerleri(tur.ajan).map(a => h('button', { type: 'button', class: 'dugme', onclick: dene(() => incele(a.ad, olcut.value)) }, `${a.baslik} incelesin`))) : null);
}
const digerleri = ad => gorevAjanlari().filter(a => a.kurulu && a.ad !== ad);
function dosyaSecimi(oge, tur) {
  const kalan = oge.dosyalar.filter(y => !(oge.geri_alinan || []).includes(y)), secilen = new Set();
  const dugme = h('button', { type: 'button', class: 'dugme', disabled: true, onclick: dene(() => geriAl(tur.no, true, [...secilen])) }, 'Seçilenleri geri al');
  return h('details', { class: 'metin' }, h('summary', {}, 'Dosya seçerek geri al'),
    oge.geri_alinan?.length ? h('p', { class: 'soluk' }, 'Geri alınanlar: ' + oge.geri_alinan.join(', ')) : null,
    kalan.map(y => h('label', { class: 'secenek' }, h('input', { type: 'checkbox', onchange: e => {
      if (e.target.checked) secilen.add(y); else secilen.delete(y);
      dugme.disabled = !secilen.size || !!canli();
    } }), y)), h('div', { class: 'alan' }, dugme));
}
async function geriAl(tur, son, dosyalar) {
  if (!son && !(await onayla('Bu yanıttaki ve sonraki yanıtlardaki dosya değişiklikleri geri alınsın mı? Konuşma olduğu gibi kalır.'))) return;
  const no = d.no, degisen = son ? (await iste('geri_al_onizle', { no, tur })).sonradan_degisen : {};
  const kalan = d.sohbet.turlar.find(t => t.no === tur)?.ogeler.find(o => o.tur === 'degisen')?.geri_alinan || [];
  const elle = Object.entries(degisen).filter(([y]) => dosyalar ? dosyalar.includes(y) : !kalan.includes(y));
  if (elle.length) throw new Error('Sonradan düzenlenen dosya var, hiçbirine dokunulmadı: ' +
    elle.slice(0, 3).map(([y, s]) => `${y} (satır ${s.slice(0, 5).join(', ')}${s.length > 5 ? ' …' : ''})`).join(', ') + '. Diğer dosyaları seçerek geri alabilirsin.');
  const sonuc = await iste('geri_al', { no, tur, ...(dosyalar ? { dosyalar } : {}) });
  const kutu = el('mesaj');
  if (son && sonuc.mesaj && d.no === no && kutu && !kutu.value.trim()) {  // OpenCode'daki gibi: isteği düzenleyip yeniden göndermek için
    kutu.value = sonuc.mesaj; kutu.dispatchEvent(new Event('input')); kutu.focus();
    tost('Geri alındı. İsteğin yazma kutusuna kondu.');
  } else tost('Geri alındı');
}
const resimler = new Map(), RESIM_SAYISI = 60;
async function resimAl(anahtar, islem, veri) {  // son bakılanlar bellekte kalır, eskiler bırakılır
  const adres = resimler.get(anahtar) || (await iste(islem, veri)).veri;
  resimler.delete(anahtar); resimler.set(anahtar, adres);
  if (resimler.size > RESIM_SAYISI) resimler.delete(resimler.keys().next().value);
  return adres;
}
function resimKarti(oge) {
  const img = h('img', { alt: 'Tarayıcının ekran görüntüsü' }), no = d.cizilen || d.no;
  resimAl(oge.ad, 'resim', { no, ad: oge.ad }).then(veri => { img.src = veri; }).catch(() => { img.alt = 'Ekran görüntüsü bulunamadı'; });
  return h('section', { class: 'kart', 'aria-label': 'Tarayıcı' }, h('div', { class: 'kart-ust' }, h('strong', {}, 'Tarayıcı')),
    h('button', { type: 'button', class: 'resim', 'aria-label': 'Ekran görüntüsünü büyüt veya küçült', onclick: e => e.currentTarget.classList.toggle('buyuk') }, img));
}
function adimIkonu(durum) {
  const ns = 'http://www.w3.org/2000/svg';
  if (durum === 'aktif') {
    return h('span', { class: 'gorev-akis-im', 'aria-hidden': 'true' },
      h('span', { class: 'adim-noktalar' }, h('i'), h('i'), h('i'), h('i')));
  }
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 0 20 20');
  const c = document.createElementNS(ns, 'circle');
  c.setAttribute('cx', '10'); c.setAttribute('cy', '10'); c.setAttribute('r', '7.5');
  svg.append(c);
  if (durum === 'tamam') {
    const p = document.createElementNS(ns, 'path');
    p.setAttribute('d', 'M6.8 10.3l2.2 2.2 4.3-4.6');
    svg.append(p);
  } else if (durum === 'hata') {
    const p = document.createElementNS(ns, 'path');
    p.setAttribute('d', 'M7.5 7.5l5 5M12.5 7.5l-5 5');
    svg.append(p);
  }
  return h('span', { class: 'gorev-akis-im', 'aria-hidden': 'true' }, svg);
}
function adimlarKarti(oge, tur, sira = 0) {
  const ogeler = oge.ogeler || [];
  if (!ogeler.length && !oge.odak) return null;
  const tamam = ogeler.filter(x => x.durum === 'tamam').length;
  const liste = h('ul', { class: 'gorev-akis-liste', 'aria-label': 'Çalışma adımları' },
    ogeler.map(x => h('li', { class: 'gorev-akis-satir ' + (x.durum || 'bekliyor') },
      adimIkonu(x.durum || 'bekliyor'), h('span', {}, ham(x.baslik)))));
  const kart = tur.canli
    ? h('div', { class: 'gorev-akis-kart', role: 'status', 'aria-live': 'polite' }, liste)
    : h('details', { class: 'gorev-akis-kart', open: ogeler.length <= 6 },
        h('summary', {}, cevir(`${tamam} / ${ogeler.length} adım tamamlandı`)), liste);
  const odakMetin = tur.canli ? (oge.odak || ogeler.find(x => x.durum === 'aktif')?.baslik || '') : '';
  return h('div', { class: 'gorev-akis' },
    ogeler.length ? kart : null,
    tur.canli ? h('div', { class: 'gorev-akis-odak', role: 'status' },
      h('span', { class: 'odak-metin' }, odakMetin ? ham(odakMetin) : 'Çalışıyor'),
      sureSayaci(`${d.cizilen || d.no}:${sira}`),
      h('span', { class: 'odak-ok', 'aria-hidden': 'true' }, '›')) : null);
}
function ogeCiz(oge, tur, son, sira = 0) {
  if (oge.tur === 'metin') return son && tur.canli && oge === tur.ogeler.at(-1) ? akanBicimle(oge) : bicimle(oge.metin);
  if (oge.tur === 'adimlar') return adimlarKarti(oge, tur, sira);
  if (oge.tur === 'izin') return izinKarti(oge);
  if (oge.tur === 'resim') return resimKarti(oge);
  if (oge.tur === 'ek' || oge.tur === 'kota_devri') return null;  // kullanıcının mesajında gösterilir
  if (oge.tur === 'plan') return planKarti(oge, son && !tur.canli);
  return degisenKarti(oge, tur, son);
}
function sureMetni(sn) {
  if (sn == null || Number.isNaN(sn)) return '';
  if (sn < 60) return sn.toFixed(sn < 10 ? 1 : 0) + ' sn';
  return `${Math.floor(sn / 60)} dk ${Math.round(sn % 60)} sn`;
}
async function yerelDenetle(no, tur) {
  const sonuc = { no, tur, metin: cevir('Yerel AI inceliyor…') };
  d.yerelNot = sonuc;
  try { sonuc.metin = (await iste('yerel_denetle', { no, tur })).metin; }
  catch (e) { sonuc.metin = e.message; }
  if (d.no === no && d.ekran === 'sohbet' && d.yerelNot === sonuc) govdeCiz();
}
function turCiz(t, son, sira = 0) {
  const ogeler = t.ogeler.map(o => ogeCiz(o, t, son, sira));
  const govde = h('div', {}, h('strong', {}, asistan(t.ajan).baslik), ogeler);
  if (t.canli) {
    const sonOge = t.ogeler.at(-1), sonEl = ogeler.at(-1);
    const adimVar = t.ogeler.some(o => o.tur === 'adimlar');
    if (bekleyenVar(t) || adimVar) { /* onay kartı veya canlı adım odak satırı yeterli */ }
    else if (sonOge?.tur === 'metin' && sonEl?.classList) sonEl.classList.add('akiyor');  // yanıt akarken satır sonunda imleç
    else govde.append(h('p', { class: 'dusunuyor', role: 'status' }, h('span', { class: 'noktalar', 'aria-hidden': 'true' }, h('i'), h('i'), h('i')),
      h('span', {}, 'Çalışıyor'), sureSayaci(`${d.cizilen || d.no}:${sira}`)));
  }
  else if (!son && t.durum.includes('kotası doldu')) govde.append(h('p', { class: 'soluk' }, 'Kota doldu.'));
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
  const islemler = t.no && !t.canli ? h('div', { class: 'tur-islem' },
    h('button', { type: 'button', class: 'dugme kucuk-dugme', title: 'Mesajı değiştirip yeni bir sohbette yeniden gönder', onclick: () => duzenleAc(t) }, 'Düzenle'),
    h('button', { type: 'button', class: 'dugme kucuk-dugme', title: 'Bu yanıta kadar olan konuşmayla yeni sohbet aç', onclick: dene(async () => {
      const y = await iste('dal_ac', { no: d.no, tur_no: t.no }); Object.assign(d, await iste('liste')); await sohbetAc(y.no);
    }) }, 'Buradan dal aç')) : null;
  if (islemler && !d.oynat) {
    if (son && d.asistanlar.some(a => a.yerel && a.kurulu)) {
      islemler.append(h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: async e => {
        e.target.disabled = true; e.target.textContent = cevir('Yerel AI inceliyor…');
        await yerelDenetle(d.no, t.no);
      } }, 'Yerel AI ile denetle'));
    }
    govde.append(islemler);
    if (d.yerelNot?.no === d.no && d.yerelNot.tur === t.no)
      govde.append(h('aside', { class: 'kart yerel-not', role: 'status' }, h('strong', {}, 'Yerel AI · Kontrol notu'),
        h('p', { class: 'sar' }, ham(d.yerelNot.metin))));
  }
  const ekOge = t.ogeler.find(o => o.tur === 'ek');
  const yeni = yeniTur(sira);
  const devir = t.ogeler.find(o => o.tur === 'kota_devri');
  const bas = devir ? h('div', { class: 'devir-serit', role: 'status' }, 'Kota devri', ' · ',
    ham(asistan(devir.ajan).baslik + ' → ' + asistan(t.ajan).baslik)) :
    h('div', { class: yeni ? 'ben gir' : 'ben' }, ham(t.mesaj), ekOge ? ekOgesi(ekOge) : null);
  if (t.no) bas.setAttribute('data-tur-no', String(t.no));
  return [bas, h('div', { class: yeni ? 'yanit gir' : 'yanit' }, rozet(t.ajan), govde)];
}
// Açık sohbete yeni eklenen tur bir kez kayarak gelir; sohbet açılırken ya da yeniden çizilirken gelmez.
const gorulenTur = { no: null, sayi: 0, sinir: Infinity };
function yeniTurlariSay(no, sayi) {
  if (gorulenTur.no !== no) Object.assign(gorulenTur, { no, sayi, sinir: Infinity });
  else if (sayi > gorulenTur.sayi) Object.assign(gorulenTur, { sinir: gorulenTur.sayi, sayi });
}
const yeniTur = sira => sira > gorulenTur.sinir;

// --- sohbeti baştan oynatma ---
// Her adım bir mesaj ya da yanıttaki bir öge; kayıt değişmez.
function oynatAdimlari(turlar) { return turlar.flatMap((t, i) => [[i, 0], ...t.ogeler.map((_, k) => [i, k + 1])]); }
function oynatKes(turlar, adim) {
  const [i, k] = oynatAdimlari(turlar)[adim];
  return turlar.slice(0, i + 1).map((t, n) => n < i || k === t.ogeler.length ? t : { ...t, ogeler: t.ogeler.slice(0, k), durum: 'tamam', kurtarma: null });
}
function oynatCubugu(s) {
  const son = oynatAdimlari(s.turlar).length - 1, o = d.oynat;
  const git = n => { o.adim = Math.max(0, Math.min(son, n)); if (o.adim === son) oynatDur(); govdeCiz(true); };
  const dugme = (ad, is, ek = {}) => h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: is, ...ek }, ad);
  return h('div', { class: 'oynat', role: 'group', 'aria-label': 'Sohbeti oynat' }, dugme('Önceki', () => git(o.adim - 1), { disabled: !o.adim }),
    dugme(o.zaman ? 'Duraklat' : 'Oynat', () => { if (o.zaman) oynatDur(); else { if (o.adim === son) o.adim = 0; o.zaman = setInterval(() => d.oynat === o && d.ekran === 'sohbet' ? git(o.adim + 1) : clearInterval(o.zaman), 1500); } govdeCiz(true); }),
    dugme('Sonraki', () => git(o.adim + 1), { disabled: o.adim === son }),
    h('input', { type: 'range', min: '0', max: String(son), value: String(o.adim), 'aria-label': 'Adım', onchange: e => git(Number(e.target.value)) }),
    h('span', { class: 'soluk kucuk', role: 'status' }, `${o.adim + 1} / ${son + 1}`), dugme('Kapat', () => { oynatDur(); d.oynat = null; ciz(true); }));
}
function oynatDur() { if (d.oynat?.zaman) { clearInterval(d.oynat.zaman); d.oynat.zaman = null; } }
function oynatAc() { if (canli()) return uyar('Yanıt bitince oynatabilirsin.'); d.oynat = { no: d.no, adim: 0, zaman: null }; ciz(true); }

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

function projeHarfi(p) {
  return h('span', { class: 'proje-harf', 'aria-hidden': 'true' }, ham(p.ad.slice(0, 1)));
}
function sonZaman(zaman) {
  if (!zaman) return '';
  const tarih = new Date(zaman * 1000);
  const gun = t => Date.UTC(t.getFullYear(), t.getMonth(), t.getDate());
  const fark = (gun(new Date()) - gun(tarih)) / 86400000;
  if (fark <= 0) return '';
  if (fark === 1) return cevir('dün');
  return tarih.toLocaleDateString(d.ayar.dil === 'en' ? 'en' : 'tr', { day: 'numeric', month: 'short' });
}

function sabitleriOku() {
  try { return new Set(JSON.parse(typeof localStorage !== 'undefined' ? (localStorage.getItem('sabitSohbetler') || '[]') : '[]')); }
  catch { return new Set(); }
}
function sabitleriYaz(set) {
  try { if (typeof localStorage !== 'undefined') localStorage.setItem('sabitSohbetler', JSON.stringify([...set])); } catch {}
}
function listeCiz() {
  if (d.yanAdlandir != null && document.activeElement?.classList?.contains?.('sohbet-ad-girdi')) return;  // ad yazılırken yazılanı silme; bitince çizilir
  el('bitir').hidden = d.ekran !== 'sohbet' || !d.no || !['yarım', 'durduruldu', 'plan', 'yanıtladı', 'mesaj'].includes((d.sohbetler.find(x => x.no === d.no) || {}).hal);
  const kutu = el('sohbetler'), odak = document.activeElement && document.activeElement.dataset.no, p = proje();
  const araOdakta = document.activeElement?.id === 'yan-sohbet-ara';
  const araImlec = araOdakta ? [document.activeElement.selectionStart, document.activeElement.selectionEnd] : null;
  el('proje').replaceChildren(...(p ? [projeHarfi(p)] : []), h('span', {}, p ? ham(projeEtiketi(p)) : 'Proje seçilmedi'), simge('asagi'));
  el('proje').title = p ? projeEtiketi(p) : cevir('Proje seçilmedi');
  if (d.ekran === 'panel') el('panel').setAttribute('aria-current', 'page'); else el('panel').removeAttribute('aria-current');
  for (const id of ['panel', 'gorevler', 'asistan-gecmisi', 'skills', 'proje-ekrani', 'git-analiz', 'araclar', 'kullanim', 'ayarlar', 'yeni']) {
    if (el(id)) el(id).title = (el(id).textContent || '').trim();
  }
  const hamSohbetler = p ? d.sohbetler.filter(s => s.yol === d.yol) : d.sohbetler;
  el('yan-bos').hidden = !!p || hamSohbetler.length > 0;
  el('yeni').hidden = el('proje-ekrani').hidden = el('araclar').hidden = !p;
  if (el('git-analiz')) el('git-analiz').hidden = !p;

  const sabitler = sabitleriOku();
  const filtre = d.yanFiltre ||= { ara: '', hal: 'tumu' };
  const q = arama(filtre.ara || '');
  const tumSohbetler = hamSohbetler.filter(s => {
    if (filtre.hal === 'bekleyen' && !ACIL.includes(s.hal)) return false;
    if (filtre.hal === 'calisan' && !['çalışıyor', 'bekliyor'].includes(s.hal)) return false;
    if (q && !arama((s.baslik || '') + ' ' + projeAdi(s.yol)).includes(q)) return false;
    return true;
  });

  const filtreBar = hamSohbetler.length >= 4 ? h('div', { class: 'yan-filtre' },
    h('input', { id: 'yan-sohbet-ara', type: 'search', placeholder: 'Sohbetlerde ara', 'aria-label': 'Sohbetlerde ara', value: filtre.ara || '',
      oninput: e => { filtre.ara = e.target.value; listeCiz(); } }),
    h('div', { class: 'yan-filtre-cipler' }, [['tumu', 'Tümü'], ['bekleyen', 'Bekleyen'], ['calisan', 'Çalışan']].map(([kod, ad]) =>
      h('button', { type: 'button', 'aria-pressed': String(filtre.hal === kod), onclick: () => { filtre.hal = kod; listeCiz(); } }, ad)))) : null;

  const satirCiz = s => {
    if (d.yanAdlandir === s.no) {
      const girdi = h('input', { type: 'text', class: 'sohbet-ad-girdi', value: s.baslik, maxlength: '120', 'aria-label': 'Yeni başlık' });
      const kaydet = dene(async () => {
        if (d.yanAdlandir !== s.no) return;  // Enter ya da Esc'den sonra gelen odak kaybı
        const yeniAd = girdi.value.trim();
        d.yanAdlandir = null;
        if (yeniAd && yeniAd !== s.baslik) { await iste('sohbet_adlandir', { no: s.no, baslik: yeniAd }); Object.assign(d, await iste('liste')); }
        listeCiz();
      });
      girdi.onkeydown = e => { if (e.key === 'Enter') kaydet(); if (e.key === 'Escape') { d.yanAdlandir = null; listeCiz(); } };
      girdi.onblur = kaydet;
      setTimeout(() => { girdi.focus(); girdi.select?.(); });
      return h('div', { class: 'sohbet-sarmal' }, girdi);
    }
    const durum = s.hal === 'bekliyor' ? 'Onay bekliyor' : HAL[s.hal] || '';
    const etiket = s.etiket && s.etiket !== 'genel' ? '#' + s.etiket : '';
    const alt = [cevir(durum), asistan(s.calisan || s.ajan).baslik, etiket, sonZaman(s.zaman)].filter(Boolean).join(' · ');
    const sabit = sabitler.has(s.no);
    const calisiyor = ['çalışıyor', 'bekliyor'].includes(s.hal);
    return h('div', { class: 'sohbet-sarmal' },
      h('button', { type: 'button', class: 'sohbet', 'data-no': s.no, 'aria-current': d.ekran === 'sohbet' && s.no === d.no ? 'true' : null, onclick: dene(() => sohbetAc(s.no)) },
        h('span', { title: s.baslik }, sabit ? h('span', { class: 'sohbet-sabit-im', 'aria-hidden': 'true' }, simge('pin')) : null, ham(s.baslik)),
        h('span', { class: s.hal, title: alt }, ham(alt))),
      h('div', { class: 'sohbet-hizli' },
        h('button', { type: 'button', title: sabit ? 'Sabitlemeyi kaldır' : 'Sabitle', 'aria-label': sabit ? 'Sabitlemeyi kaldır' : 'Sabitle', onclick: e => {
          e.stopPropagation();
          if (sabit) sabitler.delete(s.no); else sabitler.add(s.no);
          sabitleriYaz(sabitler); listeCiz();
        } }, simge('pin')),
        h('button', { type: 'button', title: 'Yeniden adlandır', 'aria-label': 'Yeniden adlandır', onclick: e => {
          e.stopPropagation(); d.yanAdlandir = s.no; listeCiz();
        } }, '✎'),
        !calisiyor ? h('button', { type: 'button', class: 'tehlike-im', title: 'Sil', 'aria-label': 'Sil', onclick: dene(async e => {
          e.stopPropagation();
          if (!(await onayla(`“${s.baslik}” silinsin mi? Konuşma kaydı geri getirilemez, proje dosyaları değişmez.`))) return;
          await iste('sil', { no: s.no }); delete d.taslak[s.no]; sabitler.delete(s.no); sabitleriYaz(sabitler);
          if (d.no === s.no) Object.assign(d, { no: null, sohbet: null });
          Object.assign(d, await iste('liste')); ciz();
        }) }, simge('sil')) : null));
  };
  const grup = (ad, liste) => liste.length ? [h('h2', {}, ad), ...liste.map(satirCiz)] : [];
  const sabitListe = tumSohbetler.filter(s => sabitler.has(s.no));
  const normalListe = tumSohbetler.filter(s => !sabitler.has(s.no));
  if (p) {
    const bekleyen = normalListe.filter(s => ACIL.includes(s.hal));
    kutu.replaceChildren(...(filtreBar ? [filtreBar] : []),
      ...grup('Sabitlenenler', sabitListe),
      ...grup(cevir('Seni bekleyenler') + ' · ' + bekleyen.length, bekleyen),
      ...grup('Son sohbetler', normalListe.filter(s => !ACIL.includes(s.hal))));
  } else {
    const gruplar = new Map(), acikGruplar = d.yanGruplar ||= new Set(), suzuluyor = !!q || filtre.hal !== 'tumu';
    for (const s of normalListe) {
      const y = s.yol || '';
      if (!gruplar.has(y)) gruplar.set(y, []);
      gruplar.get(y).push(s);
    }
    kutu.replaceChildren(...(filtreBar ? [filtreBar] : []),
      ...grup('Sabitlenenler', sabitListe),
      ...[...gruplar.entries()].map(([y, liste]) =>
        h('details', { class: 'yan-proje-grup', open: true },
          h('summary', { title: y }, h('span', {}, ham(y ? projeAdi(y) : cevir('Genel')))),
          ...(suzuluyor || acikGruplar.has(y) ? liste : liste.slice(0, 8)).map(satirCiz),
          !suzuluyor && !acikGruplar.has(y) && liste.length > 8 ? h('button', { type: 'button', class: 'sohbet', onclick: () => { acikGruplar.add(y); listeCiz(); } },
            h('span', { class: 'soluk' }, cevir('Tümünü göster') + ' · ' + liste.length)) : null)));
  }
  if (araOdakta && el('yan-sohbet-ara')) { el('yan-sohbet-ara').focus({ preventScroll: true }); if (araImlec) el('yan-sohbet-ara').setSelectionRange?.(...araImlec); }
  else if (odak) { const e = kutu.querySelector(`[data-no="${odak}"]`); if (e) e.focus(); }
  for (const e of ['gorevler', 'asistan-gecmisi', 'proje-ekrani', 'git-analiz', 'araclar', 'skills', 'kullanim', 'ayarlar']) if (el(e)) { if (d.ekran === e) el(e).setAttribute('aria-current', 'true'); else el(e).removeAttribute('aria-current'); }
}
function yazmaCiz() {
  const a = asistan(d.ajan), c = canli();
  el('yazma').hidden = d.ekran !== 'sohbet' || !d.yol || !!d.oynat;
  ekCiz(); if (d.ekran !== 'sohbet') el('taslak-bilgi').hidden = true;
  const serit = el('calisan-serit');
  if (serit) {
    const aktifler = (d.sohbetler || []).filter(s => s.hal === 'çalışıyor' || s.hal === 'bekliyor');
    const bekleyenler = aktifler.filter(s => s.hal === 'bekliyor');
    serit.hidden = d.ekran !== 'sohbet' || !d.yol || !!d.oynat || !aktifler.length;
    if (!serit.hidden) {
      const n = aktifler.length - bekleyenler.length;
      const metin = !n ? '' : n === 1 ? cevir('1 görev çalışıyor') : cevir(`${n} görev çalışıyor`);
      const ek = bekleyenler.length ? cevir(`${bekleyenler.length} onay bekliyor`) : '';
      serit.replaceChildren(h('span', { class: 'calisan-nokta' + (bekleyenler.length ? ' onay' : ''), 'aria-hidden': 'true' }),
        h('span', {}, ham([metin, ek].filter(Boolean).join(' · '))), h('span', { class: 'soluk', 'aria-hidden': 'true' }, '›'));
      serit.onclick = dene(() => bekleyenler.length === 1 && bekleyenler[0].no !== d.no ? sohbetAc(bekleyenler[0].no) : kullanimAc(true));
    }
  }
  const guncelAjanKotalar = (d.kotalar[d.ajan] || []).filter(guncelKota);
  const enDusukKalan = guncelAjanKotalar.length ? Math.min(...guncelAjanKotalar.map(k => Math.max(0, 100 - k.kullanilan))) : null;
  const kotaSinif = enDusukKalan == null ? '' : enDusukKalan <= 0 ? ' dolu' : enDusukKalan <= kotaKurali(d.ajan).esik ? ' dusuk' : ' iyi';
  const kotaHap = enDusukKalan != null ? h('span', { class: 'secici-kota' + kotaSinif, title: kotaMetni(guncelAjanKotalar) }, simge('hiz'), `%${enDusukKalan}`) : null;
  const ajanAyar = d.ayar?.asistan?.[d.ajan] || {};
  const modelKisa = ajanAyar.model ? ajanAyar.model.split('/').pop().slice(0, 22) : '';
  const altModel = [modelKisa, ajanAyar.efor].filter(Boolean).join(' · ');
  el('ajan').replaceChildren(rozet(d.ajan), h('strong', {}, a.baslik),
    altModel ? h('span', { class: 'secici-model soluk' }, ham(altModel)) : null, kotaHap, simge('asagi'));
  el('ajan').setAttribute('aria-label', cevir(`Asistan: ${a.baslik}. Değiştir`));
  el('mod').replaceChildren(h('span', {}, h('span', { class: 'soluk' }, 'Mod: '), h('strong', {}, modAdi(d.mod)), d.rol ? h('span', { class: 'soluk' }, ' · ' + ((d.roller || []).find(r => r.ad === d.rol)?.baslik || d.rol)) : null, d.ayar.tarayici ? h('span', { class: 'soluk' }, ' · Tarayıcı') : null), simge('asagi'));
  el('mod').setAttribute('aria-label', cevir(`Mod: ${modAdi(d.mod)}. Değiştir`));
  el('mesaj').placeholder = cevir(d.skill ? `/${d.skill} için not (isteğe bağlı)` : d.no ? `${a.baslik} için mesaj yaz` : 'Mesaj yaz — @ ile dosya, / ile skill ekle');
  const hal = el('yazma-hal');
  hal.hidden = !c;
  hal.textContent = c ? cevir(bekleyenVar(c) ? 'Onay bekliyor' : 'Çalışıyor') : '';
  hal.className = c && bekleyenVar(c) ? 'onay-hal' : '';
  el('skill-kisayol').hidden = !!d.skill;
  el('gonder').replaceChildren(simge(c ? 'dur' : 'gonder'));
  el('gonder').classList?.toggle('dur', !!c);
  gonderDurumu();
  el('gonder').setAttribute('aria-label', cevir(c ? 'Durdur' : 'Gönder'));
  el('gonder').title = cevir(c ? 'Durdur' : 'Gönder');
  const bilgiler = [], son = d.sohbet && d.sohbet.turlar.at(-1);
  if (d.mod === 'tam_otomatik') {
    const hedef = digerleri(d.ajan).filter(a => a.modlar.includes('tam_otomatik')).map(a => a.baslik);
    bilgiler.push(hedef.length ? cevir('Kota devri') + ' → ' + hedef.join(', ') : cevir('Uygun devir hedefi yok.'));
  }
  if (!gorevAlir(a)) bilgiler.push(cevir('Yerel AI yönetim modunda. Devam etmek için asistan seç.'));
  if (son && son.ajan !== d.ajan) {
    if (c && bekleyenVar(c)) bilgiler.push(`${asistan(son.ajan).baslik} onayını bekliyor, önce onu yanıtla.`);
    const ekler = d.sohbet.turlar.flatMap(t => t.ogeler).filter(o => o.tur === 'resim');
    if (ekler.length) bilgiler.push(`${ekler.length} ekran görüntüsü yeni asistana otomatik aktarılmaz.`);
    bilgiler.push(`Sonraki mesajını ${a.baslik} yanıtlar, bu sohbeti de görür.`);
  }
  if (d.eksik && d.eksik.ajan === d.ajan && d.eksik.no === d.no && d.eksik.adlar.length) bilgiler.push(`${a.baslik} şunları görmüyor: ${d.eksik.adlar.slice(0, 5).join(', ')}${d.eksik.adlar.length > 5 ? ' …' : ''}. Araçlar ekranından bakabilirsin.`);
  if (d.duzenle) bilgiler.push('Mesajı düzenliyorsun. Gönderince yeni sohbet açılır, bu sohbet ve dosyalar değişmez. Vazgeçmek için Esc.');
  if (d.skill) bilgiler.push(`/${d.skill} çalışacak. Vazgeçmek için Esc.`);
  if (dusukKota(d.ajan)) {
    const { esik, davranis } = kotaKurali(d.ajan);
    const ek = davranis === 'dur' ? ' · Gönderim engellenir' : davranis === 'oner' ? ' · Göndermeden önce sorulur' : '';
    bilgiler.push(`Düşük kota (eşik %${esik}${ek}): ${kotaMetni(d.kotalar[d.ajan])}`);
  }
  el('bilgi').textContent = bilgiler.map(cevir).join(' '); el('bilgi').hidden = !bilgiler.length;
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
const TEMALAR = [
  ['sistem', 'Tema: Sistem', 'sistem', ['#f8f7f4', '#101518', '#ff8250']],
  ['acik', 'Tema: Açık', 'gunes', ['#f8f7f4', '#ffffff', '#b23d0d']],
  ['kagit', 'Tema: Kâğıt', 'gunes', ['#f4efe3', '#fbf8f1', '#9c4a1a']],
  ['koyu', 'Tema: Koyu', 'ay', ['#101518', '#161d20', '#ff8250']],
  ['gece', 'Tema: Gece Yarısı', 'ay', ['#0b0d14', '#121521', '#6d7eff']],
  ['nord', 'Tema: Kuzey', 'ay', ['#242933', '#2e3440', '#88c0d0']],
  ['orman', 'Tema: Orman', 'ay', ['#0d1511', '#131f19', '#52d69b']],
  ['lavanta', 'Tema: Lavanta', 'ay', ['#181825', '#1e1e2e', '#cba6f7']],
  ['okyanus', 'Tema: Okyanus', 'ay', ['#0a141f', '#101e2e', '#38bdf8']],
];
const TEMA_ADLARI = new Set(TEMALAR.map(([k]) => k));
const VURGULAR = [
  ['', 'Tema rengi', null],
  ['mercan', 'Mercan', '#ff8250'],
  ['mavi', 'Mavi', '#3b82f6'],
  ['zumrut', 'Zümrüt', '#10b981'],
  ['mor', 'Mor', '#a855f7'],
  ['gul', 'Gül', '#f43f5e'],
  ['kehribar', 'Kehribar', '#f59e0b'],
];
const VURGU_ADLARI = new Set(VURGULAR.map(([k]) => k));
function temaOku() {
  const v = typeof localStorage !== 'undefined' ? localStorage.getItem('tema') : null;
  return TEMA_ADLARI.has(v) ? v : 'sistem';
}
function vurguOku() {
  const v = typeof localStorage !== 'undefined' ? localStorage.getItem('vurgu') : null;
  return VURGU_ADLARI.has(v) ? v : '';
}
function vurguUygula(secim = vurguOku()) {
  const deger = VURGU_ADLARI.has(secim) ? secim : '';
  if (typeof localStorage !== 'undefined') {
    if (deger) localStorage.setItem('vurgu', deger);
    else if (typeof localStorage.removeItem === 'function') localStorage.removeItem('vurgu');
    else localStorage.setItem('vurgu', '');
  }
  const kok = document.documentElement;
  if (kok) {
    if (deger) kok.setAttribute('data-vurgu', deger); else kok.removeAttribute?.('data-vurgu');
  }
}
function temaUygula(secim = temaOku()) {
  const deger = TEMA_ADLARI.has(secim) ? secim : 'sistem';
  if (typeof localStorage !== 'undefined') localStorage.setItem('tema', deger);
  const kok = document.documentElement;
  if (kok) {
    if (deger === 'sistem') kok.removeAttribute?.('data-tema');
    else kok.setAttribute('data-tema', deger);
  }
  vurguUygula();
  const dugme = el('tema');
  if (dugme) {
    const [, etiket, ikon] = TEMALAR.find(([k]) => k === deger) || TEMALAR[0];
    dugme.replaceChildren(simge(ikon), cevir(etiket));
    dugme.setAttribute('aria-label', cevir(etiket));
    dugme.title = cevir(`${etiket} · Değiştirmek için tıkla`);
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
  const calisan = d.testCalisiyor ? 'Testler çalışıyor…' : '';
  const metin = [asistan(d.ajan).baslik, modAdi(d.mod), b.dal, b.sayi != null ? b.sayi + ' değişen dosya' : '',
    calisan || testMetin, ...k.map(x => x.ad + ' %' + Math.max(0, 100 - x.kullanilan) + ' kaldı')].filter(Boolean).join(' · ');
  el('alt').textContent = el('alt').title = cevir(metin);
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
function panelAsistan(a, canli) {
  const isler = canli.filter(s => (s.calisan || s.ajan) === a.ad);
  const olcum = d.yerel_olcum?.[a.ad];
  const durum = olcum?.aktif ? 'Denetliyor' : isler.some(s => s.hal === 'bekliyor') ? 'Onay bekliyor'
    : isler.length ? 'Çalışıyor' : a.kurulu ? 'Kurulu' : 'Kurulu değil';
  const kart = h('div', { class: 'panel-ajan' },
    h('div', { class: 'panel-ad' }, rozet(a.ad), h('strong', {}, ham(a.baslik)),
      h('small', { class: durum === 'Onay bekliyor' ? 'panel-onay' : olcum?.aktif || isler.length ? 'panel-aktif' : 'soluk' }, durum)));
  if (a.yerel) {
    kart.append(h('small', { class: 'soluk' }, d.ayar.yerel_gorev ? 'Görev ve denetim' : 'Yalnızca denetim'));
    const ort = olcum?.tamam ? (olcum.saniye / olcum.tamam).toLocaleString(d.ayar.dil || 'tr', { maximumFractionDigits: 2 }) : '—';
    kart.append(h('div', { class: 'panel-olcum' }, h('span', {}, 'Bu oturum'),
      h('span', {}, (olcum?.tamam || 0) + ' denetim'), h('span', {}, (olcum?.hata || 0) + ' hata'),
      h('strong', {}, 'Ort.', ' ', olcum?.tamam ? ort + ' sn' : ort)));
    return kart;
  }
  const kotalar = d.kotalar[a.ad] || d.son_kotalar?.[a.ad] || [];
  if (!kotalar.length) kart.append(h('small', { class: 'soluk' }, 'Kota bilgisi yok'));
  for (const k of kotalar) {
    const kalan = Math.max(0, Math.min(100, 100 - k.kullanilan));
    const tarih = k.okundu && new Date(k.okundu * 1000).toLocaleString(d.ayar.dil || 'tr', { dateStyle: 'short', timeStyle: 'short' });
    const yenilenme = k.yenilenme && new Date(k.yenilenme * 1000).toLocaleString(d.ayar.dil || 'tr', { dateStyle: 'short', timeStyle: 'short' });
    const guncel = guncelKota(k);
    kart.append(h('div', { class: 'panel-kota', title: kotaMetni([k]) },
      h('small', { class: 'soluk' }, ham(k.ad), tarih && ' · ', tarih || ''),
      h('strong', {}, guncel ? '%' + kalan : 'Yenilenme bekleniyor'),
      guncel && h('progress', { max: 100, value: kalan, 'aria-label': k.ad, class: kalan <= kotaKurali(a.ad).esik ? 'dusuk' : '' }),
      yenilenme && h('small', { class: 'soluk', style: 'grid-column:1/-1' }, 'Yenilenme', ' · ', ham(yenilenme))));
  }
  return kart;
}

// İnce çizgili sabit manzara. Canlı liste yenilendiğinde yolları tekrar hesaplama.
let araziCizimi;
function arazi() {
  if (araziCizimi) return araziCizimi;
  const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', 'arazi');
  svg.setAttribute('viewBox', '0 0 520 200');
  svg.setAttribute('preserveAspectRatio', 'xMaxYMid slice');
  for (let i = 0; i < 34; i++) {
    const yol = document.createElementNS(ns, 'path');
    const d = ['M', -5, 145 + i * 2, 'C', 100, 155 + i * 2, 114, 44 + i * 4, 216, 91 + i * 3,
      'S', 350 - i * 2, -55 + i * 6, 435 - i * 2, 46 + i * 4,
      'S', 517, 41 + i * 5, 560, 66 + i * 5];
    yol.setAttribute('d', d.join(' '));
    svg.append(yol);
  }
  araziCizimi = svg;
  return svg;
}

function panelCiz(kutu, projeler, ac) {
  const canli = d.sohbetler.filter(s => ['bekliyor', 'çalışıyor'].includes(s.hal));
  const onay = canli.filter(s => s.hal === 'bekliyor');
  const kalan = d.sohbetler.filter(s => ACIL.includes(s.hal) && s.hal !== 'bekliyor');
  const kartlar = d.bekleyen?.isler || [];
  const gorev = s => h('button', { class: 'panel-is', type: 'button', onclick: dene(() => sohbetAc(s.no)) },
    rozet(s.calisan || s.ajan), h('span', {}, h('strong', {}, ham(s.baslik)),
      h('small', { class: 'soluk' }, ham(projeAdi(s.yol)), ' · ', HAL[s.hal] || s.hal)),
    h('small', { class: s.hal === 'bekliyor' ? 'panel-onay' : 'panel-aktif' }, s.hal === 'bekliyor' ? 'Onayı incele' : s.hal === 'çalışıyor' ? 'İzle' : 'Devam et'));
  const sayac = (ikon, ad, n, is) => h('button', { type: 'button', onclick: dene(is) },
    simge(ikon), h('strong', {}, n), h('span', {}, ad));
  const bolum = (ad, dugme, ...icerik) => h('section', { class: 'panel-bolum' },
    h('div', { class: 'is-baslik' }, h('h2', {}, ad), dugme), ...icerik);
  const satirlar = [...onay.map(gorev), ...canli.filter(s => s.hal === 'çalışıyor').map(gorev),
    ...kartlar.map(i => h('button', { class: 'panel-is', type: 'button', onclick: dene(() => devralAc(i)) },
      rozet(i.ajan), h('span', {}, h('strong', {}, ham(i.baslik)), h('small', { class: 'soluk' }, ham(i.yol))), h('small', {}, 'Devral'))),
    ...kalan.map(gorev)];
  const dilim = sayfaDilimi(satirlar, d.panelSayfa, 6);
  d.panelSayfa = dilim.sayfa;
  const kuyrukSayfa = sayfalamaCubugu(dilim, s => { d.panelSayfa = s; govdeCiz(); });
  const kuyruk = bolum('Görev kuyruğu', h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: bekleyenYukle }, 'Yenile'),
    satirlar.length ? [dilim.ogeler, kuyrukSayfa] : h('p', { class: 'soluk' }, d.bekleyen ? 'Bekleyen görev yok.' : 'Projelere bakılıyor…'));
  kuyruk.tabIndex = -1;
  const devam = satirlar[canli.length];
  const devamAc = () => {
    if (devam) {
      d.panelSayfa = Math.floor(canli.length / 6) + 1;
      govdeCiz();
    }
    kuyruk.focus();
  };
  kutu.replaceChildren(h('div', { class: 'panel-ust' }, arazi(),
    h('div', { class: 'panel-konum' }, h('small', { class: 'ust-etiket' }, 'Genel bakış'), h('span', {}, '/'),
      h('span', {}, d.yol ? ham(projeAdi(d.yol)) : 'Tüm projeler')),
    h('h2', {}, 'Sırada ne var?'),
    h('div', { class: 'alan' },
      d.yol && h('button', { class: 'dugme ana', type: 'button', onclick: yeni }, simge('arti'), 'Yeni sohbet'),
      h('button', { class: 'dugme', type: 'button', onclick: dene(gorevlerAc) }, simge('gorev'), 'Görevler'),
      h('button', { class: 'dugme', type: 'button', onclick: dene(() => kullanimAc(true)) }, 'Canlı işler'))),
    h('div', { class: 'panel-sayilar' },
      sayac('kalkan', 'Onay bekleyen', onay.length, () => kullanimAc(true, 'bekliyor')),
      sayac('nabiz', 'Çalışan sohbet', canli.length - onay.length, () => kullanimAc(true, 'çalışıyor')),
      sayac('devam', 'Devam edilebilir', kalan.length + kartlar.length, devamAc)),
    h('div', { class: 'panel-grid' },
      h('div', { class: 'panel-kolon' }, kuyruk, bolum('Son projeler', ac, projeler)),
      bolum('Asistanlar', h('div', { class: 'alan' }, yenileDugmesi('panel-yenile'),
        h('button', { class: 'dugme kucuk-dugme', type: 'button', onclick: dene(kullanimAc) }, 'Kullanım')),
        h('small', { class: 'soluk' }, 'Kalan kota · son ölçüm'), kotaBilgi(), d.asistanlar.map(a => panelAsistan(a, canli)))));
}

function ilkAcilis(kutu) {
  el('baslik').textContent = 'Araçlar'; el('alt').textContent = '';
  kutu.className = 'ilk-acilis';
  const son = new Map();
  const bekleyen = new Map();
  for (const s of d.sohbetler) {
    if (!son.has(s.yol)) son.set(s.yol, s.zaman);
    if (ACIL.includes(s.hal)) bekleyen.set(s.yol, (bekleyen.get(s.yol) || 0) + 1);
  }
  const projeler = [...d.projeler].sort((a, b) => (son.get(b.yol) || 0) - (son.get(a.yol) || 0)).slice(0, 5);
  const ac = h('button', { type: 'button', class: projeler.length ? 'dugme' : 'dugme ana', onclick: dene(async () => {
    const secim = await iste('klasor_sec');
    if (secim.yol) await klasorEkle(secim.yol);
  }) }, simge('klasor'), projeler.length ? 'Başka klasör aç' : 'Proje klasörü aç');
  const liste = h('div', { class: 'liste son-projeler' }, projeler.map(p => {
    const sayi = bekleyen.get(p.yol);
    const bilgi = sayi ? cevir('Seni bekleyenler') + ' · ' + sayi : sonZaman(son.get(p.yol));
    return h('button', { type: 'button', class: 'satir', onclick: () => projeSec(p.yol) },
      projeHarfi(p), h('span', {}, h('strong', {}, ham(p.ad)), h('small', { title: p.yol }, ham([p.yol, bilgi].filter(Boolean).join(' · ')))), h('span', {}, '›'));
  }));
  if (projeler.length) return panelCiz(kutu, liste, ac);
  kutu.replaceChildren(h('div', { class: 'panel-ust ilk-proje' }, arazi(),
    h('span', { class: 'amblem', 'aria-hidden': 'true' }), h('h2', {}, 'Hangi projede çalışalım?')),
    h('p', { class: 'soluk' }, 'Bir klasör seçerek ilk sohbetini başlat. Sonraki açılışta projelerini ve bekleyen işlerini burada göreceksin.'),
    h('div', { class: 'alan' }, ac, h('button', { type: 'button', class: 'satir kisayol', onclick: komutAc }, 'Ara ve çalıştır', h('kbd', {}, 'Ctrl+K'))));
}

function govdeCiz(kaydir) {
  el('alinti').hidden = true;
  if (d.oynat && d.oynat.no !== d.no) { oynatDur(); d.oynat = null; }
  const s = d.oynat && d.sohbet ? { ...d.sohbet, turlar: oynatKes(d.sohbet.turlar, d.oynat.adim) } : d.sohbet, kutu = el('icerik'), alttaydi = altta(), ust = el('govde').scrollTop, p = proje();
  const oncekiEkran = kutu.dataset?.ekran;
  kutu.className = { araclar: 'genis arac-katalog', skills: 'genis', 'proje-ekrani': 'proje-kartlari', 'git-analiz': 'genis', kullanim: 'ayar-kartlari rapor', gorevler: 'genis gorevler', rehber: 'rehber-ekrani', ayarlar: 'ayar-kartlari', 'asistan-gecmisi': 'dis-gecmis' }[d.ekran] || '';
  if (kutu.dataset) kutu.dataset.ekran = d.ekran;
  if (oncekiEkran && oncekiEkran !== d.ekran) kutu.classList?.add('ekran-gir');
  el('sil').hidden = d.ekran !== 'sohbet' || !d.no;
  el('bul').hidden = el('aktar').hidden = el('sil').hidden;
  el('devret').hidden = el('sil').hidden || !!d.oynat;
  el('islemler').hidden = !d.yol && d.ekran === 'sohbet';
  el('yan-yana').hidden = !d.sohbetler.length;
  if (el('islemler').hidden) el('sohbet-islemleri').hidePopover?.();
  if (d.ekran === 'panel') return ilkAcilis(kutu);
  if (d.ekran === 'proje-ekrani') return projeCiz();
  if (d.ekran === 'git-analiz') return gitAnalizCiz();
  if (d.ekran === 'araclar') return araclarCiz();
  if (d.ekran === 'skills') return skillsCiz();
  if (d.ekran === 'kullanim') return kullanimCiz();
  if (d.ekran === 'gorevler') return gorevlerCiz();
  if (d.ekran === 'asistan-gecmisi') return disGecmisCiz();
  if (d.ekran === 'ayarlar') return ayarlarCiz();
  if (d.ekran === 'devral') return devralCiz();
  if (d.ekran === 'rehber') return rehberCiz();
  if (!d.no) {
    if (!p) return ilkAcilis(kutu);
    el('baslik').textContent = cevir('Yeni sohbet');
    el('alt').textContent = cevir(d.yol || '');
    kutu.replaceChildren(h('div', { class: 'sohbet-karsila' }, arazi(), projeHarfi(p),
      h('div', {}, h('small', { class: 'ust-etiket' }, ham(p.ad)), h('h2', {}, 'Ne üzerinde çalışalım?'))),
      ...(p ? [h('div', { class: 'ornekler' }, ['Projenin yapısını özetle.', 'Testleri nasıl çalıştırabilirim?'].map(ornek =>
        h('button', { type: 'button', class: 'dugme ornek-dugme', onclick: () => {
          if (el('mesaj').value.trim()) return el('mesaj').focus();
          el('mesaj').value = cevir(ornek); taslakSakla(); boyutla(); el('mesaj').focus();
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
  if (!d.oynat) yeniTurlariSay(d.no, s.turlar.length);
  const oncekiDugme = baslangic > 0 ? [h('button', { type: 'button', class: 'dugme', onclick: () => { d.gorunenSinir = gorunenSinir + 80; govdeCiz(); } }, `Önceki ${baslangic} mesajı göster`)] : [];
  kutu.replaceChildren(...(d.oynat ? [oynatCubugu(d.sohbet)] : atla ? [atla] : []), ...(gecisler.length ? [h('details', {}, h('summary', {}, 'Devir geçmişi · ' + gecisler.length), h('ol', {}, gecisler))] : []), ...oncekiDugme, ...gorunenTurlar.flatMap((t, i) => turCiz(t, baslangic + i === s.turlar.length - 1, baslangic + i + 1)));
  gorulenTur.sinir = Infinity;  // kayma yalnızca bu çizimde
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
// Arka plandan gelen olay ekranı yeniden çizince kullanıcının yazdığı metin, imleç ve açık bölümler kalsın.
const yazilan = new WeakSet();
document.addEventListener('input', e => { if (e.target) yazilan.add(e.target); }, true);
function koruyarak(cizim) {
  const kutu = (d.ayarAcik && el('ayar-icerik')) || el('icerik');
  if (!kutu.querySelectorAll) return cizim();
  const alanlar = () => {
    const sayi = new Map(), sonuc = new Map();
    for (const e of kutu.querySelectorAll('input:not([type=checkbox], [type=radio], [type=file]), textarea, select, details')) {
      const ad = [e.tagName, e.type, e.getAttribute('aria-label'), e.placeholder, e.tagName === 'DETAILS' ? e.querySelector('summary')?.textContent : ''].join('|');
      sayi.set(ad, (sayi.get(ad) || 0) + 1);
      sonuc.set(ad + sayi.get(ad), e);
    }
    return sonuc;
  };
  const eskiler = alanlar(), odak = document.activeElement;
  cizim();
  for (const [ad, yeni] of alanlar()) {
    const eski = eskiler.get(ad);
    if (!eski || eski === yeni) { if (eski && eski === odak) yeni.focus({ preventScroll: true }); continue; }
    if (yeni.tagName === 'DETAILS') { if (eski.open) yeni.open = true; continue; }
    if (yazilan.has(eski) && yeni.value !== eski.value) { yeni.value = eski.value; yeni.dispatchEvent(new Event('input', { bubbles: true })); }
    if (eski === odak) {
      yeni.focus({ preventScroll: true });
      try { yeni.setSelectionRange(eski.selectionStart, eski.selectionEnd); } catch { /* seçimi olmayan alan */ }
    }
  }
}
const ciz = kaydir => { listeCiz(); yazmaCiz(); govdeCiz(kaydir); if (d.ayarAcik) ayarlarCiz(); };

const DURUM = { connected: 'Hazır', ready: 'Hazır', 'hazır': 'Hazır', yok: 'Yok', 'needs-auth': 'Giriş gerekli', notLoggedIn: 'Giriş gerekli', failed: 'Bağlanamadı', pending: 'Bağlanıyor', starting: 'Bağlanıyor', disabled: 'Kapalı' };
function araclarCiz() {
  const v = d.araclar, kutu = el('icerik'), p = proje();
  el('baslik').textContent = cevir('Araçlar');
  el('alt').textContent = cevir(`Asistanların ${p ? p.ad : 'bu'} projesinde kullanabildikleri`);
  if (!v) return kutu.replaceChildren(h('p', { class: 'soluk calisiyor', role: 'status' }, 'Asistanlara soruluyor, birkaç saniye sürebilir.'));
  const st = d.aracSayfa ||= { ara: '', kutuphane: 1, skill: 1, mcp: 1, ortak: 1, eklenti: 1 };
  const q = arama(st.ara || '');
  const eslesir = (ad, aciklama = '') => !q || arama(ad + ' ' + aciklama).includes(q);
  const hucre = x => {
    const ad = x == null ? 'Bilinmiyor' : DURUM[x] || x;
    return h('td', { class: ad === 'Hazır' ? null : 'soluk' }, ad === 'Hazır' ? h('span', { class: 'durum' }, simge('tamam'), ad) : ad);
  };
  const tablo = (baslik, satirlar, anahtar) => {
    const suzulen = satirlar.filter(s => eslesir(s.ad, s.aciklama));
    const dilim = sayfaDilimi(suzulen, st[anahtar], 12);
    st[anahtar] = dilim.sayfa;
    return h('section', {}, h('h2', {}, baslik), suzulen.length ? h('div', { class: 'tablo', tabindex: '0', role: 'group', 'aria-label': baslik }, h('table', {},
      h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Ad'), d.asistanlar.map(a => h('th', { scope: 'col' }, a.baslik)))),
      h('tbody', {}, dilim.ogeler.map(s => h('tr', {}, h('th', { scope: 'row' }, h('strong', {}, s.ad), s.aciklama ? h('details', { class: 'arac-detay' }, h('summary', {}, 'Açıklama'), h('p', {}, ham(s.aciklama))) : null),
        d.asistanlar.map(a => hucre(s.asistanlar[a.ad])))))),
      sayfalamaCubugu(dilim, s => { st[anahtar] = s; araclarCiz(); })) : h('p', { class: 'soluk' }, q ? 'Eşleşme yok.' : 'Bu projede yok.'));
  };
  const kutupSuz = v.kutuphane.filter(s => eslesir(s.ad, s.aciklama));
  const kutupDilim = sayfaDilimi(kutupSuz, st.kutuphane, 12);
  st.kutuphane = kutupDilim.sayfa;
  const kutuphane = v.kutuphane.length ? h('section', {}, h('h2', {}, 'Skill kütüphanem'), h('p', { class: 'soluk kucuk' }, 'Bu projede açık olanlar. Kapatınca kütüphaneden silinmez. Codex ve Antigravity ortak klasör kullanabilir.'),
    kutupSuz.length ? h('div', { class: 'tablo', tabindex: '0', role: 'group', 'aria-label': 'Skill kütüphanem' }, h('table', {}, h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Ad'), d.asistanlar.map(a => h('th', { scope: 'col' }, a.baslik)))),
      h('tbody', {}, kutupDilim.ogeler.map(s => h('tr', {}, h('th', { scope: 'row' }, h('strong', {}, s.ad), s.aciklama ? h('details', { class: 'arac-detay' }, h('summary', {}, 'Açıklama'), h('p', {}, ham(s.aciklama))) : null),
        d.asistanlar.map(a => h('td', {}, a.ad in s.asistanlar ? acKapa(s.asistanlar[a.ad], `${s.ad}, ${a.baslik}`, async acik => { Object.assign(v, await iste('skill_ac', { yol: d.yol, ad: s.ad, ajan: a.ad, acik })); araclarCiz(); }) : '')))))),
      sayfalamaCubugu(kutupDilim, s => { st.kutuphane = s; araclarCiz(); })) : h('p', { class: 'soluk' }, 'Eşleşme yok.')) : null;
  const ortakTum = Object.entries(v.ortak_mcp).filter(([a, m]) => eslesir(a, m.url || ''));
  const ortakDilim = sayfaDilimi(ortakTum, st.ortak, 10);
  st.ortak = ortakDilim.sayfa;
  const ad = h('input', { class: 'girdi', 'aria-label': 'Sunucu adı', placeholder: 'ad' }), url = h('input', { class: 'girdi', 'aria-label': 'Sunucu adresi', placeholder: 'https://…/mcp' });
  const mcpYaz = async veri => { Object.assign(v, await iste('mcp_yaz', veri)); araclarCiz(); };
  const ortakBolum = h('section', { class: 'bolum' }, h('h2', {}, 'Bütün asistanlarda MCP'), h('p', { class: 'soluk kucuk' }, 'Yalnızca bu pencereden açılan sohbetlere bağlanır. Her kullanımı sorulur. Giriş veya anahtar isteyen sunucuyu asistanın kendi ayarından ekle.'),
    h('div', { class: 'liste' }, h('div', { class: 'is' }, h('div', {}, h('strong', {}, 'Tarayıcı'), h('span', { class: 'soluk' }, 'Siteyi ayrı bir profilde açıp dener. Node.js ister, ilk kullanımda indirilir.')), acKapa(d.ayar.tarayici, 'Tarayıcı', tarayiciAc)),
      ortakDilim.ogeler.map(([a, m]) => h('div', { class: 'is' }, h('div', {}, h('strong', {}, a), h('span', { class: 'soluk' }, m.url)), acKapa(m.acik, a, acik => mcpYaz({ ad: a, acik })),
        h('button', { type: 'button', class: 'dugme', onclick: dene(() => mcpYaz({ ad: a, sil: true })) }, 'Kaldır')))),
    sayfalamaCubugu(ortakDilim, s => { st.ortak = s; araclarCiz(); }),
    h('div', { class: 'alan' }, ad, url, h('button', { type: 'button', class: 'dugme', onclick: dene(() => mcpYaz({ ad: ad.value.trim(), url: url.value.trim() })) }, 'Ekle')));
  const skillGit = h('section', { class: 'alan skill-gecis' }, h('strong', {}, 'Skill yönetimi'),
    h('div', {}, h('button', { type: 'button', class: 'dugme', onclick: skillsAc }, 'Skills ekranını aç')));
  const odakta = document.activeElement?.id === 'arac-ara';
  const imlec = odakta ? [document.activeElement.selectionStart, document.activeElement.selectionEnd] : null;
  const araGirdi = h('input', { id: 'arac-ara', class: 'girdi', type: 'search', 'aria-label': 'Araçlarda ara', placeholder: 'Araçlarda ara', value: st.ara,
    oninput: e => { st.ara = e.target.value; st.kutuphane = st.skill = st.mcp = st.ortak = st.eklenti = 1; araclarCiz(); } });
  const ustBar = h('div', { class: 'alan' }, araGirdi,
    h('button', { type: 'button', class: 'dugme', onclick: dene(() => araclarYukle(true)) }, 'Yeniden sor'));
  kutu.replaceChildren(ustBar, ...Object.entries(v.hatalar).map(([a, m]) => h('p', { class: 'hata' }, `${asistan(a).baslik}: ${m}`)), tablo('Asistanların gördüğü skill’ler', v.skill, 'skill'), tablo('Asistanların kendi MCP sunucuları', v.mcp, 'mcp'),
    skillGit, kutuphane || '', eklentiBolumu(st) || '', ortakBolum);
  if (odakta) { araGirdi.focus({ preventScroll: true }); if (imlec) araGirdi.setSelectionRange?.(...imlec); }
}
const acKapa = (acik, ad, is) => h('button', { type: 'button', class: 'anahtar', role: 'switch', 'aria-checked': String(!!acik), 'aria-label': ad, onclick: dene(() => is(!acik)) }, acik ? 'Açık' : 'Kapalı');
async function tarayiciAc(acik) { d.ayar = await iste('ayar_yaz', { tarayici: acik }); ciz(); }

// --- skill kütüphanesi ---
async function skillYukle() { d.sk = { ...(d.sk || {}), yol: d.yol, t: await iste('skill_tablosu', { yol: d.yol }) }; skillCizYeniden(); }
function skillCizYeniden() { if (d.ekran === 'skills') skillsCiz(); else if (d.ekran === 'araclar') araclarCiz(); }
async function skillDegisti() { d.araclar = null; if (d.ekran === 'skills' && d.skl) d.skl.v = await iste('skill_konumlari', { yol: d.yol || '' }); }
const etkilenenMetni = l => l.length ? `Bu skill’leri kullanan projeler: ${l.map(p => p.proje).join(', ')}. Yeni sürümü almaları için o projelerde yeniden kur.` : 'Kurulu olduğu proje yok.';
function skillBolumu() {
  const k = d.sk?.yol === d.yol ? d.sk : null;
  const kutu = h('details', { class: 'bolum', open: !!k?.acik }, h('summary', {}, 'Kütüphane, paketler ve karşılaştırma'));
  kutu.ontoggle = dene(async () => {
    if (!kutu.open) { if (d.sk) d.sk.acik = false; return; }
    if (!k?.t) { d.sk = { yol: d.yol, acik: true }; await skillYukle(); } else k.acik = true;
  });
  if (!k?.t) { if (k) kutu.append(h('p', { class: 'soluk calisiyor' }, 'Okunuyor…')); return kutu; }
  const t = k.t, dugme = (ad, is, ek = {}) => h('button', { type: 'button', class: 'dugme', onclick: dene(is), ...ek }, ad);
  if (k.ileti) kutu.append(h('p', { role: 'status' }, k.ileti));
  // Yeni skill ya da düzenleme
  if (k.form) {
    const f = k.form, girdi = (ad, alan, ek = {}) => h('input', { class: 'girdi', 'aria-label': ad, placeholder: ad, value: f[alan] || '', oninput: e => { f[alan] = e.target.value; }, ...ek });
    const metin = h('textarea', { class: 'girdi', rows: '8', 'aria-label': 'Talimat', placeholder: 'Talimatı ya da bir SKILL.md dosyasının içeriğini yapıştır', oninput: e => { f.metin = e.target.value; } });
    metin.value = f.metin || '';
    kutu.append(h('div', { class: 'bilgi-alani' }, h('strong', {}, f.eski ? `${f.eski} skill’ini düzenle` : 'Yeni skill'), metin,
      f.eski ? null : h('div', {}, dugme('Taslak hazırla', async () => { Object.assign(f, await iste('skill_taslak', { metin: f.metin || '', ad: f.ad || '' })); skillCizYeniden(); })),
      girdi('Kısa ad, ör. test-yaz', 'ad', { disabled: !!f.eski }), girdi('Ne zaman kullanılsın?', 'aciklama'), girdi('Kategori', 'kategori'),
      h('div', { class: 'alan' }, Object.entries(t.asistanlar).map(([a, b]) => h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: f.ajanlar.includes(a),
        onchange: e => { f.ajanlar = e.target.checked ? [...f.ajanlar, a] : f.ajanlar.filter(x => x !== a); } }), b))),
      h('div', { class: 'alan' }, dugme('Kaydet', async () => {
        const y = await iste('skill_kaydet', { ad: f.eski || (f.ad || '').trim(), aciklama: f.aciklama || '', metin: f.metin || '', kategori: f.kategori || '', ajanlar: f.ajanlar, yeni: !f.eski });
        k.form = null; k.ileti = f.eski ? `${f.eski} güncellendi. ${etkilenenMetni(y.etkilenen)}` : `${f.ad} kütüphaneye eklendi.`;
        await skillDegisti(); await skillYukle();
      }), dugme('Vazgeç', () => { k.form = null; skillCizYeniden(); }))));
    return kutu;
  }
  kutu.append(h('div', { class: 'alan' }, dugme('Kütüphaneye yeni skill', () => { k.form = { ajanlar: Object.keys(t.asistanlar) }; k.ileti = ''; skillCizYeniden(); })));
  // Paketler
  const adlar = Object.keys(t.kutuphane);
  if (adlar.length) {
    const paket = k.paket in t.paketler ? k.paket : '', secili = k.secili ||= new Set(t.paketler[paket] || []);
    const sec = h('select', { 'aria-label': 'Paket', onchange: e => { k.paket = e.target.value; k.secili = new Set(t.paketler[k.paket] || []); k.plan = null; skillCizYeniden(); } },
      h('option', { value: '' }, 'Paket seçilmedi'), Object.keys(t.paketler).map(p => h('option', { value: p, selected: p === paket }, p + (p === t.varsayilan ? ' (yeni projelere kurulur)' : ''))));
    const yeniAd = h('input', { class: 'girdi', 'aria-label': 'Yeni paketin adı', placeholder: 'Yeni paketin adı' });
    const plan = (liste, uygula) => async () => {
      const y = await iste('skill_kur', { yol: d.yol, adlar: liste, uygula });
      const diger = uygula && k.plan ? k.plan.sonuclar.filter(s => !liste.includes(s.ad)) : [];
      k.plan = { uygula, sonuclar: [...diger, ...y.sonuclar] };
      if (uygula) await skillDegisti();
      skillCizYeniden();
    };
    const kalan = k.plan?.uygula ? k.plan.sonuclar.filter(s => !s.basarili).map(s => s.ad) : [];
    kutu.append(h('h3', {}, 'Paketler'), h('p', { class: 'soluk kucuk' }, 'Birlikte kurduğun skill’leri bir pakette topla. Kurulum yalnızca bu bilgisayarda kalır, git’e girmez.'), h('div', { class: 'alan' }, sec),
      h('div', { class: 'alan' }, adlar.map(a => h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: secili.has(a), onchange: e => { if (e.target.checked) secili.add(a); else secili.delete(a); k.plan = null; skillCizYeniden(); } }), a))),
      h('div', { class: 'alan' }, dugme('Kurulumu önizle', plan([...secili], false), { disabled: !secili.size || !d.yol, title: d.yol ? null : cevir('Kurmak için önce bir proje seç.') }),
        paket ? dugme('Paketi kaydet', async () => { const y = await iste('skill_paket_yaz', { ad: paket, skiller: [...secili] }); k.ileti = `${paket} kaydedildi. ${etkilenenMetni(y.etkilenen)}`; await skillYukle(); }, { disabled: !secili.size }) : null,
        yeniAd, dugme(paket ? 'Kopyasını oluştur' : 'Paket oluştur', async () => {
          const ad = yeniAd.value.trim(); await iste('skill_paket_yaz', { ad, skiller: [...secili], kaynak: paket || undefined }); k.paket = ad; k.ileti = `${ad} oluşturuldu.`; await skillYukle();
        }, { disabled: !secili.size })),
      k.plan ? h('div', {}, h('ul', { class: 'sade' }, k.plan.sonuclar.map(s => h('li', { class: s.basarili ? null : 'sorun' }, `${s.ad}: ${s.basarili ? s.satirlar.join(', ') : s.neden}${s.not ? ' ' + s.not : ''}`))),
        h('div', { class: 'alan' }, !k.plan.uygula ? dugme('Bu projeye kur', plan(k.plan.sonuclar.filter(s => s.basarili).map(s => s.ad), true), { disabled: !k.plan.sonuclar.some(s => s.basarili) })
          : kalan.length ? dugme('Yalnızca kurulamayanları yeniden dene', plan(kalan, true)) : h('span', { role: 'status' }, 'Kuruldu.'))) : null);
  }
  // Tek tablo
  const s = k.suz ||= { ara: '', ajan: '', kategori: '', kaynak: '', sayfa: 1 };
  const suz = (alan, ad, secenekler) => h('select', { 'aria-label': ad, onchange: e => { s[alan] = e.target.value; s.sayfa = 1; listele(); } }, h('option', { value: '' }, ad), secenekler.map(([v, a]) => h('option', { value: v, selected: v === s[alan] }, a)));
  const ayri = alan => [...new Set(t.satirlar.map(x => x[alan]))].sort((a, b) => a.localeCompare(b, 'tr')).map(x => [x, x]);
  const liste = h('div', { class: 'liste' });
  const listele = () => {
    const uyan = t.satirlar.filter(x => (!s.ajan || x.ajanlar.includes(s.ajan)) && (!s.kategori || x.kategori === s.kategori) && (!s.kaynak || x.kaynak === s.kaynak) && arama(x.ad + ' ' + x.kategori).includes(arama(s.ara)));
    const dilim = sayfaDilimi(uyan, s.sayfa, 15);
    s.sayfa = dilim.sayfa;
    const sayfalama = sayfalamaCubugu(dilim, sy => { s.sayfa = sy; listele(); });
    liste.replaceChildren(...dilim.ogeler.map(x => {
      const diger = h('select', { 'aria-label': `${x.ad} ile karşılaştır` }, x.digerleri.map(n => h('option', { value: String(n) }, `${t.satirlar[n].kaynak} · ${t.satirlar[n].ajanlar.map(a => t.asistanlar[a]).join(', ')}`)));
      const kayitli = x.kaynak === 'Kütüphane' ? t.kutuphane[x.ad] : null;
      return h('div', { class: 'is' }, h('div', {}, h('strong', {}, x.ad), h('span', { class: 'soluk', title: x.dosya }, [x.kategori, x.kaynak, x.ajanlar.map(a => t.asistanlar[a]).join(', ')].join(' · ')),
        k.fark?.no === x.no ? (k.fark.ayni ? h('p', { class: 'soluk' }, 'İçerikleri aynı.') : farkGoster({ fark: k.fark.satirlar.flatMap(r => r.farkli ? [[r.no, '-', r.a], [r.no, '+', r.b]] : [[r.no, ' ', r.a]]) }, { yanYana: true })) : null,
        h('div', { class: 'alan' }, kayitli ? dugme('Düzenle', () => { k.form = { ...kayitli, ad: x.ad, eski: x.ad, ajanlar: [...kayitli.ajanlar] }; k.ileti = ''; skillCizYeniden(); }) : null,
          kayitli?.onceki ? dugme('Önceki sürüme dön', async () => { const y = await iste('skill_onceki', { ad: x.ad }); k.ileti = `${x.ad} önceki sürümüne döndü. ${etkilenenMetni(y.etkilenen)}`; await skillYukle(); }) : null,
          x.digerleri.length ? [diger, dugme('Karşılaştır', async () => { k.fark = { no: x.no, ...await iste('skill_karsilastir', { yol: d.yol, a: x.no, b: Number(diger.value) }) }; listele(); })] : null)));
    }), ...(uyan.length ? [] : [h('p', { class: 'soluk' }, 'Eşleşen skill yok.')]), ...(sayfalama ? [sayfalama] : []));
  };
  listele();
  kutu.append(h('h3', {}, 'Bütün skill’ler'), h('div', { class: 'alan' }, h('input', { class: 'girdi', type: 'search', 'aria-label': 'Skill ara', placeholder: 'Skill ara', value: s.ara, oninput: e => { s.ara = e.target.value; s.sayfa = 1; listele(); } }),
    suz('ajan', 'Bütün asistanlar', Object.entries(t.asistanlar)), suz('kategori', 'Bütün kategoriler', ayri('kategori')), suz('kaynak', 'Bütün kaynaklar', ayri('kaynak'))), liste);
  return kutu;
}

// --- Skills ekranı: hangi asistanda hangi skill var; oluştur, düzenle, kopyala, sil ---
const skillsAc = dene(async () => {
  taslakSakla(); d.ekran = 'skills'; document.body.classList.remove('yan-acik');
  if (d.skl?.yol !== (d.yol || '')) d.skl = { yol: d.yol || '', ara: '', sekme: d.skl?.sekme || 'beceriler' };
  ciz(); el('govde').scrollTop = 0;
  await Promise.all([skillsYukle(), talimatYukle()]);
});
async function talimatYukle() {
  try {
    const v = await iste('talimat_sablonlari_oku');
    d.talimatlar = { ...(d.talimatlar || {}), v };
    if (d.ekran === 'skills' && d.skl?.sekme === 'talimatlar') skillsCiz();
  } catch {}
}
function talimatlarSekmeCiz(kutu, sekmeler) {
  const st = d.talimatlar ||= { sayfa: 1, form: null, sonuc: null, hedefYol: d.yol || '' };
  if (!st.v) {
    talimatYukle();
    return kutu.replaceChildren(sekmeler, h('p', { class: 'soluk calisiyor', role: 'status' }, 'Yükleniyor…'));
  }
  const { sablonlar, ayar } = st.v;
  const dugme = (ad, is, ek = {}) => h('button', { type: 'button', class: 'dugme', onclick: dene(is), ...ek }, ad);
  const ayarYaz = async veri => { st.v = await iste('talimat_ayar_yaz', veri); skillsCiz(); };
  const ayarKart = h('section', { class: 'talimat-ayar' },
    h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: !!ayar.oto_kur, onchange: dene(e => ayarYaz({ oto_kur: e.target.checked })) }), 'Yeni proje eklendiğinde aktif şablonları otomatik kur'),
    h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: !!ayar.yerel, onchange: dene(e => ayarYaz({ yerel: e.target.checked })) }), 'Git\'e sokma (.git/info/exclude ile yerel tut)'),
    h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: !!ayar.uzerine_yaz, onchange: dene(e => ayarYaz({ uzerine_yaz: e.target.checked })) }), 'Mevcut dosyanın üzerine yaz'));

  const projeler = [...(proje() ? [proje()] : []), ...d.projeler.filter(x => x.yol !== d.yol)];
  if (!st.hedefYol || !projeler.some(x => x.yol === st.hedefYol)) st.hedefYol = d.yol || projeler[0]?.yol || '';
  const projeSecici = h('select', { 'aria-label': 'Hedef proje', onchange: e => { st.hedefYol = e.target.value; st.sonuc = null; skillsCiz(); } },
    projeler.length ? projeler.map(x => h('option', { value: x.yol, selected: x.yol === st.hedefYol }, ham(projeEtiketi(x))))
      : h('option', { value: '' }, 'Proje seçilmedi'));
  const kurCalistir = uygula => async () => {
    if (!st.hedefYol) throw new Error('Önce bir proje seç.');
    st.sonuc = await iste('talimat_projeye_kur', { yol: st.hedefYol, uygula });
    if (uygula) tost(st.sonuc.yazilan.length ? cevir('Otomatik kuruldu: ' + st.sonuc.yazilan.map(x => x.yol).join(', ')) : 'Kurulacak yeni dosya yok.');
    skillsCiz();
  };
  const kurBar = h('div', { class: 'talimat-kur-bar' },
    projeSecici,
    dugme('Önizle', kurCalistir(false), { disabled: !st.hedefYol }),
    dugme('Projeye kur', kurCalistir(true), { class: 'dugme ana', disabled: !st.hedefYol }),
    dugme('Yeni şablon', () => { st.form = { ad: '', yol: '', aciklama: '', icerik: '', aktif: true, eski_yol: '' }; skillsCiz(); }));

  const sonucKart = st.sonuc ? h('div', { class: 'talimat-sonuc', role: 'status' },
    h('strong', {}, st.sonuc.uygula ? 'Kurulum sonucu' : 'Kurulum önizlemesi'),
    st.sonuc.yazilan.length ? h('div', {}, 'Yazılan: ', ham(st.sonuc.yazilan.map(x => `${x.yol} (${x.durum})`).join(', '))) : h('div', { class: 'soluk' }, 'Yazılacak yeni dosya yok.'),
    st.sonuc.atlanan.length ? h('div', { class: 'soluk' }, 'Atlanan: ', ham(st.sonuc.atlanan.map(x => `${x.yol} (${x.neden})`).join(', '))) : null,
    st.sonuc.yerel_dislanan?.length ? h('div', { class: 'soluk' }, '.git/info/exclude: ', ham(st.sonuc.yerel_dislanan.join(', '))) : null) : null;

  let formKart = null;
  if (st.form) {
    const f = st.form;
    const girdi = (ad, alan) => h('input', { class: 'girdi', 'aria-label': ad, placeholder: ad, value: f[alan] || '', oninput: e => { f[alan] = e.target.value; } });
    const metin = h('textarea', { class: 'girdi', rows: '10', 'aria-label': 'Talimat', placeholder: '# AGENTS.md\n\nKurallar…', spellcheck: 'false', oninput: e => { f.icerik = e.target.value; } });
    metin.value = f.icerik || '';
    const alanSatir = (etiket, icerik) => h('div', { class: 'form-alan' }, h('span', {}, etiket), icerik);
    formKart = h('section', { class: 'bilgi-alani skill-form' },
      h('strong', {}, f.eski_yol ? `${f.eski_yol} şablonunu düzenle` : 'Yeni şablon'),
      alanSatir('Şablon adı', girdi('Şablon adı', 'ad')),
      alanSatir('Dosya yolu', girdi('Dosya yolu (ör. CLAUDE.md)', 'yol')),
      alanSatir('Açıklama', girdi('Açıklama', 'aciklama')),
      alanSatir('Talimat', metin),
      h('div', { class: 'alan' },
        dugme('Kaydet', async () => {
          st.v = await iste('talimat_sablon_yaz', { ad: f.ad, yol: f.yol, aciklama: f.aciklama, icerik: f.icerik, aktif: f.aktif, eski_yol: f.eski_yol || null });
          st.form = null; tost('Kaydedildi'); skillsCiz();
        }, { class: 'dugme ana' }),
        dugme('Vazgeç', () => { st.form = null; skillsCiz(); })));
  }

  const dilim = sayfaDilimi(sablonlar, st.sayfa, 8);
  st.sayfa = dilim.sayfa;
  const liste = h('div', { class: 'liste' }, dilim.ogeler.map(s => h('article', { class: 'talimat-kart' },
    h('div', { class: 'talimat-kart-ust' },
      h('div', { class: 'alan' }, h('strong', {}, ham(s.ad)), h('span', { class: 'talimat-yol' }, ham(s.yol))),
      h('div', { class: 'alan' },
        acKapa(s.aktif, s.ad, async aktif => { st.v = await iste('talimat_sablon_yaz', { ...s, aktif, eski_yol: s.yol }); skillsCiz(); }),
        dugme('Düzenle', () => { st.form = { ...s, eski_yol: s.yol }; skillsCiz(); }, { class: 'dugme kucuk-dugme' }),
        dugme('Sil', async () => {
          if (!(await onayla(`${s.yol} şablonu silinsin mi?`))) return;
          st.v = await iste('talimat_sablon_sil', { yol: s.yol }); skillsCiz();
        }, { class: 'dugme kucuk-dugme' }))),
    s.aciklama ? h('span', { class: 'soluk kucuk' }, ham(s.aciklama)) : null,
    h('details', {}, h('summary', {}, 'Önizle'), h('pre', { class: 'sar' }, ham(s.icerik))))));
  const sayfalama = sayfalamaCubugu(dilim, s => { st.sayfa = s; skillsCiz(); });
  kutu.replaceChildren(sekmeler, h('p', { class: 'soluk kucuk' }, 'CLAUDE.md, AGENTS.md ve özel talimat dosyalarını tek yerden yönetip seçtiğin projelere kurabilirsin.'),
    ayarKart, kurBar, sonucKart || '', formKart || '', liste, sayfalama || '');
}
async function skillsYukle() {
  const yol = d.yol || '', v = await iste('skill_konumlari', { yol });
  if ((d.yol || '') !== yol || !d.skl) return;
  d.skl.v = v;
  if (d.ekran === 'skills') skillsCiz();
}
const konumKimlik = k => `${k.kapsam}:${k.goreli}`;
function skillsCiz() {
  const k = d.skl ||= { yol: d.yol || '', ara: '', sekme: 'beceriler' }, kutu = el('icerik'), p = proje();
  el('baslik').textContent = cevir('Skills');
  el('alt').textContent = p ? cevir(`Kullanıcı klasörün ve ${p.ad} projesi`) : cevir('Kullanıcı klasörün. Proje skill’leri için bir proje seç.');
  const sekmeler = h('nav', { class: 'rapor-sekme', 'aria-label': 'Skills' },
    [['beceriler', 'Beceriler'], ['talimatlar', 'Proje talimatları']].map(([kod, ad]) =>
      h('button', { type: 'button', 'aria-pressed': String((k.sekme || 'beceriler') === kod),
        onclick: () => { k.sekme = kod; skillsCiz(); } }, ad)));
  if (k.sekme === 'talimatlar') return talimatlarSekmeCiz(kutu, sekmeler);
  if (!k.v) return kutu.replaceChildren(sekmeler, h('p', { class: 'soluk calisiyor', role: 'status' }, 'Skill klasörleri okunuyor…'));
  const v = k.v, ajanlar = Object.entries(v.asistanlar), kapsamAdi = x => v.kapsamlar[x] || x;
  const dugme = (ad, is, ek = {}) => h('button', { type: 'button', class: 'dugme', onclick: dene(is), ...ek }, ad);
  const sonuc = async (y, ileti) => { if (y) k.v = { ...k.v, ...y }; k.ileti = ileti; d.araclar = null; if (d.sk) { d.sk.t = null; if (d.sk.acik) skillYukle(); } skillsCiz(); };
  const ajanSec = (secili, ad) => h('div', { class: 'alan', role: 'group', 'aria-label': ad }, ajanlar.map(([a, b]) => h('label', { class: 'secenek' },
    h('input', { type: 'checkbox', checked: secili.includes(a), onchange: e => { const i = secili.indexOf(a); if (e.target.checked && i < 0) secili.push(a); if (!e.target.checked && i >= 0) secili.splice(i, 1); } }), b)));
  const kapsamSec = (nesne, alan, yolAlani) => {
    const projeler = [...(p ? [p] : []), ...d.projeler.filter(x => x.yol !== d.yol)];
    const seciliDeger = nesne[alan] === 'proje' ? 'proje:' + (nesne[yolAlani] || d.yol || projeler[0]?.yol || '') : 'kullanici';
    return h('select', { 'aria-label': 'Nereye', onchange: e => {
      const val = e.target.value;
      if (val.startsWith('proje:')) { nesne[alan] = 'proje'; nesne[yolAlani] = val.slice(6); }
      else { nesne[alan] = 'kullanici'; nesne[yolAlani] = ''; }
    } },
      h('option', { value: 'kullanici', selected: seciliDeger === 'kullanici' }, `${kapsamAdi('kullanici')} (bütün projeler)`),
      projeler.map(x => h('option', { value: 'proje:' + x.yol, selected: seciliDeger === 'proje:' + x.yol }, cevir(`Proje: ${projeEtiketi(x)}`))));
  };
  const ust = [];
  if (k.ileti) ust.push(h('p', { role: 'status' }, k.ileti));
  // Yeni skill
  if (k.form) {
    const f = k.form, girdi = (ad, alan) => h('input', { class: 'girdi', 'aria-label': ad, placeholder: ad, value: f[alan] || '', oninput: e => { f[alan] = e.target.value; } });
    const metin = h('textarea', { class: 'girdi', rows: '6', 'aria-label': 'Talimat', placeholder: 'Asistan bu skill’i kullanınca ne yapsın?', oninput: e => { f.metin = e.target.value; } });
    metin.value = f.metin || '';
    const alanSatir = (etiket, icerik) => h('div', { class: 'form-alan' }, h('span', {}, etiket), icerik);
    ust.push(h('section', { class: 'bilgi-alani skill-form' }, h('strong', {}, 'Yeni skill'),
      alanSatir('Ad', girdi('Kısa ad, ör. test-yaz', 'ad')),
      alanSatir('Açıklama', girdi('Ne zaman kullanılsın?', 'aciklama')),
      alanSatir('Talimat', metin),
      alanSatir('Konum', h('div', { class: 'alan' }, kapsamSec(f, 'kapsam', 'projeYol'))),
      alanSatir('Asistanlar', ajanSec(f.ajanlar, 'Asistanlar')),
      h('div', { class: 'alan' }, dugme('Oluştur', async () => {
        const hedefYol = f.kapsam === 'proje' ? (f.projeYol || d.yol || '') : (d.yol || '');
        const y = await iste('skill_olustur', { ad: f.ad || '', aciklama: f.aciklama || '', metin: f.metin || '', kapsam: f.kapsam, ajanlar: f.ajanlar, yol: hedefYol });
        k.form = null; k.acik = (f.ad || '').trim();
        await sonuc(hedefYol === (d.yol || '') ? y : null, `${k.acik} oluşturuldu.`);
      }, { class: 'dugme ana' }), dugme('Vazgeç', () => { k.form = null; skillsCiz(); }))));
  }
  ust.push(h('div', { class: 'alan' }, h('input', { class: 'girdi', type: 'search', 'aria-label': 'Skill ara', placeholder: 'Skill ara', value: k.ara, oninput: e => { k.ara = e.target.value; k.sayfa = 1; tabloCiz(); } }),
    k.form ? null : dugme('Yeni skill', () => { k.form = { kapsam: 'kullanici', ajanlar: ajanlar.map(([a]) => a) }; k.ileti = ''; skillsCiz(); }),
    dugme('Yenile', async () => { k.v = null; skillsCiz(); await skillsYukle(); })));
  // Ad başına bir satır, asistan başına bir sütun
  const gruplar = new Map();
  for (const x of v.konumlar) { if (!gruplar.has(x.ad)) gruplar.set(x.ad, []); gruplar.get(x.ad).push(x); }
  const tablo = h('div', { class: 'tablo', tabindex: '0', role: 'group', 'aria-label': 'Skill’ler ve asistanlar' });
  const ayrinti = (ad, liste) => h('td', { colspan: String(ajanlar.length + 1) }, h('div', { class: 'liste' }, liste.map(x => {
    const kimlik = konumKimlik(x), dosya = k.dosya?.kimlik === kimlik ? k.dosya : null, kopya = k.kopya?.kimlik === kimlik ? k.kopya : null;
    const satir = h('div', { class: 'is skill-konum' }, h('div', {}, h('strong', {}, `${x.ajanlar.map(a => v.asistanlar[a]).join(', ')} · ${kapsamAdi(x.kapsam)}`), h('span', { class: 'soluk', title: x.yol }, x.yol)),
      h('div', { class: 'alan' },
        dugme(dosya ? 'Kapat' : x.salt_okunur ? 'Göster' : 'Aç ve düzenle', async () => {
          if (dosya) k.dosya = null; else { const y = await iste('skill_dosya', { kapsam: x.kapsam, goreli: x.goreli, yol: d.yol || '' }); k.dosya = { kimlik, ...y }; }
          skillsCiz();
        }),
        dugme('Kopyala', () => { k.kopya = kopya ? null : { kimlik, hedef: 'kullanici', ajanlar: ajanlar.map(([a]) => a).filter(a => !x.ajanlar.includes(a)), ad: '', uzerine: false }; skillsCiz(); }),
        v.kutuphane.includes(x.ad) ? null : dugme('Kütüphaneye al', async () => { const y = await iste('skill_kutuphaneye_al', { kapsam: x.kapsam, goreli: x.goreli, yol: d.yol || '' });
          v.kutuphane = [...v.kutuphane, y.ad]; await sonuc(null, `${y.ad} kütüphaneye alındı.` + (y.ekler.length ? ' ' + cevir(`Ek dosyalar (${y.ekler.length}) kütüphaneye girmez.`) : '')); },
          { title: 'Skill’i Araçlar kütüphanesine kaydeder; paketlere ekleyip diğer projelere tek tıkla kurabilirsin.' }),
        x.salt_okunur ? null : dugme('Sil', async () => {
          if (!(await onayla(`${x.ad} skill’i ${x.ajanlar.map(a => v.asistanlar[a]).join(', ')} için silinsin mi? Klasör skill çöpüne taşınır.`))) return;
          const y = await iste('skill_sil', { kapsam: x.kapsam, goreli: x.goreli, yol: d.yol || '' }); k.dosya = null; await sonuc(y, cevir(`${x.ad} silindi. Geri almak için: ${y.cop}`));
        })));
    const ek = [];
    if (kopya) {
      const yeniAd = h('input', { class: 'girdi', 'aria-label': 'Yeni ad (boşsa aynı ad)', placeholder: 'Yeni ad (boşsa aynı ad)', value: kopya.ad, oninput: e => { kopya.ad = e.target.value; } });
      ek.push(h('div', { class: 'bilgi-alani skill-ek' }, h('strong', {}, 'Nereye kopyalansın?'), h('div', { class: 'alan' }, kapsamSec(kopya, 'hedef', 'hedefYol'), yeniAd), ajanSec(kopya.ajanlar, 'Asistanlar'),
        h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: kopya.uzerine, onchange: e => { kopya.uzerine = e.target.checked; } }), 'Aynı adlı skill varsa üzerine yaz (eskisi çöpe gider)'),
        h('div', { class: 'alan' }, dugme('Kopyala', async () => {
          const y = await iste('skill_kopyala', { kapsam: x.kapsam, goreli: x.goreli, hedef_kapsam: kopya.hedef, ajanlar: kopya.ajanlar, yeni_ad: kopya.ad, uzerine: kopya.uzerine, yol: d.yol || '', hedef_yol: kopya.hedef === 'proje' ? (kopya.hedefYol || d.yol || '') : '' });
          k.kopya = null; if (kopya.ad.trim()) k.acik = kopya.ad.trim(); await sonuc(y, cevir(`Kopyalandı: ${y.yazilan.join(', ')}`));
        }, { class: 'dugme ana' }), dugme('Vazgeç', () => { k.kopya = null; skillsCiz(); }))));
    }
    if (dosya) {
      const alan = h('textarea', { class: 'girdi', rows: '16', 'aria-label': `${x.ad} SKILL.md`, readonly: x.salt_okunur ? '' : null, spellcheck: 'false', oninput: e => { dosya.metin = e.target.value; } });
      alan.value = dosya.metin;
      ek.push(h('div', { class: 'bilgi-alani skill-ek' }, alan, dosya.ekler.length ? h('p', { class: 'soluk kucuk' }, cevir(`Klasördeki diğer dosyalar: ${dosya.ekler.join(', ')}`)) : null,
        x.salt_okunur ? h('p', { class: 'soluk kucuk' }, 'Eklentiyle geldi, burada değiştirilemez. Düzenlemek için kopyala.') :
          h('div', { class: 'alan' }, dugme('Kaydet', async () => {
            const y = await iste('skill_dosya_yaz', { kapsam: x.kapsam, goreli: x.goreli, metin: dosya.metin, yol: d.yol || '' }); k.dosya = null; await sonuc(y, `${x.ad} kaydedildi.`);
          }))));
    }
    return [satir, ...ek];
  })));
  const tabloCiz = () => {
    const ara = arama(k.ara || '');
    const adlar = [...gruplar.keys()].filter(ad => !ara || arama(ad + ' ' + gruplar.get(ad).map(x => x.aciklama).join(' ')).includes(ara));
    if (!adlar.length) return tablo.replaceChildren(h('p', { class: 'soluk' }, gruplar.size ? 'Eşleşen skill yok.' : 'Hiç skill bulunamadı. Yeni skill ile başla.'));
    const dilim = sayfaDilimi(adlar, k.sayfa, 15);
    k.sayfa = dilim.sayfa;
    const sayfalama = sayfalamaCubugu(dilim, s => { k.sayfa = s; tabloCiz(); el('govde').scrollTop = 0; });
    tablo.replaceChildren(h('table', {}, h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Ad'), ajanlar.map(([, b]) => h('th', { scope: 'col' }, b)))),
      h('tbody', {}, dilim.ogeler.flatMap(ad => {
        const liste = gruplar.get(ad), acik = k.acik === ad, aciklama = liste.find(x => x.aciklama)?.aciklama || '';
        const satir = h('tr', {}, h('th', { scope: 'row' }, h('button', { type: 'button', class: 'baglanti', 'aria-expanded': String(acik), onclick: () => { k.acik = acik ? null : ad; k.dosya = k.kopya = null; tabloCiz(); } }, h('strong', {}, ad)),
            h('span', { class: 'aciklama', title: aciklama }, aciklama)),
          ajanlar.map(([a]) => { const yer = [...new Set(liste.filter(x => x.ajanlar.includes(a)).map(x => kapsamAdi(x.kapsam)))];
            return h('td', { class: yer.length ? null : 'soluk' }, yer.length ? h('span', { class: 'durum' }, simge('tamam'), yer.join(' · ')) : '—'); }));
        return acik ? [satir, h('tr', {}, ayrinti(ad, liste))] : [satir];
      }))),
      ...(sayfalama ? [sayfalama] : []));
  };
  tabloCiz();
  const bilgi = h('p', { class: 'soluk kucuk' }, 'Codex ve Antigravity projede .agents/skills klasörünü ortak okur. Kullanıcı skill’leri bütün projelerde, proje skill’leri yalnızca o projede görünür. Silinen skill çöpe taşınır.');
  kutu.replaceChildren(sekmeler, ...ust, bilgi, tablo, skillBolumu());
}

// --- proje ekranı ---
function mesajaYaz(metin) {
  yeni();
  const m = el('mesaj');
  m.value = (m.value ? m.value.trimEnd() + '\n\n' : '') + metin;
  taslakSakla(); boyutla(); m.focus();
}
const projeEkraniAc = dene(async () => {
  if (!d.yol) throw new Error('Önce bir proje seç.');
  taslakSakla(); Object.assign(d, { ekran: 'proje-ekrani', pe: null, peSonuc: null }); document.body.classList.remove('yan-acik'); ciz(); el('govde').scrollTop = 0;
  await projeYukle();
});
async function projeYukle() {
  const yol = d.yol, v = await iste('proje_ekrani', { yol });
  if (d.yol !== yol || d.ekran !== 'proje-ekrani') return;
  d.pe = v; projeCiz();
  if (v.git) planYukle(v.yol).catch(() => {});
}
// Her satır bir kayıt: "ad: açıklama". Adreslerdeki iki nokta bozulmasın diye yalnızca ilk ": " ayırır.
const satirlaraBol = (metin, a, b) => metin.split('\n').map(s => s.trim()).filter(Boolean).map(s => {
  const i = s.indexOf(': ');
  return { [a]: i < 0 ? s : s.slice(0, i), [b]: i < 0 ? '' : s.slice(i + 2) };
});
const satirYaz = (liste, a, b) => liste.map(x => x[b] ? `${x[a]}: ${x[b]}` : x[a]).join('\n');
const GIT_ISLERI = [
  ['commit_mesaji', 'Commit mesajı öner', v => v.metin], ['pr_taslagi', 'PR taslağı', v => v.metin], ['dal_adi', 'Dal adı öner', v => v.dal],
  ['commit_oncesi', 'Commit öncesi denetle', v => [...v.uyarilar, ...v.bicim.map(b => `Biçim · ${b.dosya}: ${b.sorunlar.join(', ')}`)].join('\n') || 'Sorun bulunamadı.'],
  ['surum_notlari', 'Sürüm notları', v => v.metin],
  ['sir_tara', 'Sırları tara', v => v.bulgular.map(b => `${b.dosya}: ${b.sayi} olası sır`).join('\n') || 'Bilinen kalıplara uyan sır bulunamadı.'],
  ['cakisma', 'Çakışmalara yardım', v => v.dosyalar.length ? 'Şu birleştirme çakışmalarını incele, iki tarafın amacını koruyan çözümü öner. Onaylamadan dosya değiştirme.\n\n' +
    v.dosyalar.map(x => `${x.dosya}\n` + x.bloklar.map(b => `Bizim taraf:\n${b.bizim}Diğer taraf:\n${b.diger}`).join('\n')).join('\n\n') : 'Çakışma işareti bulunamadı.'],
  ['bagimlilik', 'Bağımlılıkları güncelle', v => v.paketler.length ? 'Şu bağımlılıkların güncel sürümlerini ve kırıcı değişikliklerini araştır, güvenli bir güncelleme planı çıkar:\n' +
    v.paketler.map(p => `- ${p.ekosistem} · ${p.ad} (${p.surum})`).join('\n') : 'Bağımlılık dosyası bulunamadı.'],
];
const SORULUR = ['cakisma', 'bagimlilik', 'commit_oncesi', 'sir_tara'];
function projeCiz() {
  const v = d.pe, p = proje(), kutu = el('icerik');
  el('baslik').textContent = cevir('Proje'); el('alt').textContent = cevir(p ? `${p.ad} · ${p.yol}` : d.yol || '');
  if (!v) return kutu.replaceChildren(iskelet(['kisa', 4], ['uzun'], ['orta']));
  const st = d.peSayfa ||= { kopya: 1, bugun: 1, isler: 1, temizlik: 1, rapor: 1 };
  const bolum = (ad, ...ic) => h('section', { class: 'bolum' }, h('h2', {}, ad), ic);
  const liste = (satirlar, yok) => satirlar.length ? h('ul', { class: 'sade' }, satirlar.map(s => h('li', {}, s))) : yok ? h('p', { class: 'soluk' }, yok) : null;
  const pr = v.profil;
  el('alt').textContent = [p?.ad, pr.diller[0], v.dal].filter(Boolean).join(' · ');
  el('alt').title = v.yol;

  // Sade kimlik çipleri
  const cipler = [
    pr.diller.length && ['Dil', pr.diller.join(', ')],
    v.dal && ['Dal', v.dal],
    pr.giris_noktalari.length && ['Giriş', pr.giris_noktalari.slice(0, 2).join(', ')],
    pr.test_komutlari.length && ['Test', pr.test_komutlari[0]],
    pr.derleme_komutlari.length && ['Derleme', pr.derleme_komutlari[0]],
  ].filter(Boolean);
  const kimlikSerit = cipler.length ? h('div', { class: 'proje-kimlik' },
    cipler.map(([etiket, deger]) => h('span', { class: 'kimlik-cip' }, h('small', {}, etiket), h('strong', {}, ham(deger)))),
    v.git ? h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: gitAnalizAc }, simge('git'), 'Git Analizi') : null,
    v.git ? h('button', { type: 'button', class: 'dugme kucuk-dugme', title: cevir('Terminalde lazygit açar'), onclick: lazygitAc }, 'lazygit') : null) : null;

  // Gruplanmış, okunabilir uyarılar
  const cakismalar = [
    ...v.ortak.map(o => ({ baslik: o.kart, ozet: `${o.dosyalar.length} ortak dosya`, ayrinti: o.dosyalar.join(', ') })),
    ...(v.dal_cakismasi.cakisan.length ? [{ baslik: `Dal (${v.dal_cakismasi.hedef})`, ozet: `${v.dal_cakismasi.cakisan.length} ortak dosya`, ayrinti: v.dal_cakismasi.cakisan.join(', ') }] : []),
  ];
  const bosKopyalar = v.kopyalar.filter(k => k.uyari);
  const aktifAjanlar = v.kilitler;
  const uyariSayisi = cakismalar.length + bosKopyalar.length + v.talimat.length;
  const uyariGrup = (ad, adet, satirlar, bilgi = false) => adet ? h('div', { class: 'uyari-kart' + (bilgi ? ' bilgi' : '') },
    h('div', { class: 'uyari-kart-ust' }, h('strong', {}, ad), h('span', { class: 'uyari-rozet' }, String(adet))),
    h('div', { class: 'uyari-satirlar' }, satirlar)) : null;
  const uyariKartlari = uyariSayisi || aktifAjanlar.length ? h('div', { class: 'uyari-gruplar' },
    uyariGrup('Dosya çakışmaları', cakismalar.length, cakismalar.map(x =>
      h('details', {}, h('summary', {}, h('strong', {}, ham(x.baslik)), ' · ', x.ozet), h('p', { class: 'soluk kucuk' }, ham(x.ayrinti))))),
    uyariGrup('Kaydedilmemiş kopyalar', bosKopyalar.length, bosKopyalar.slice(0, 6).map(k =>
      h('div', { class: 'uyari-satir' }, h('strong', {}, ham(k.dal || k.yol)), h('span', {}, 'kimse çalışmıyor')))),
    uyariGrup('Aktif asistanlar', aktifAjanlar.length, aktifAjanlar.map(k =>
      h('details', {}, h('summary', {}, h('strong', {}, ham(k.ajan)), ' · ', `${k.alan.length} alan`), h('p', { class: 'soluk kucuk' }, ham(k.alan.join(', '))))), true)) : null;

  // Sayfalı çalışma kopyaları ve bugünkü değişiklikler
  const kopyaDilim = sayfaDilimi(v.kopyalar, st.kopya, 8);
  st.kopya = kopyaDilim.sayfa;
  const bugunTum = [...v.bugun.commitler, ...v.bugun.acik_dosyalar];
  const bugunDilim = sayfaDilimi(bugunTum, st.bugun, 10);
  st.bugun = bugunDilim.sayfa;

  const ozet = bolum(uyariSayisi ? 'Dikkat gerekenler' : 'Proje durumu',
    uyariKartlari,
    v.talimat.length ? h('div', { class: 'is' }, h('div', {}, h('strong', {}, 'Claude ortak talimatı görmüyor'), h('span', { class: 'soluk' }, 'CLAUDE.md dosyasına @AGENTS.md satırı eklenir, içeriği değişmez.')),
      h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { await iste('talimat_esitle', { yol: v.yol }); await projeYukle(); }) }, 'Bağla')) : null,
    v.kopyalar.length ? h('details', { open: !!d.peAcik?.kopya, ontoggle: e => { (d.peAcik ||= {}).kopya = e.target.open; } },
      h('summary', {}, `${v.kopyalar.length} çalışma kopyası`),
      liste(kopyaDilim.ogeler.map(k => `${k.dal || 'dal yok'} · ${k.yol}${k.kullanimda ? ' · kullanılıyor' : ''}${k.kayitsiz ? ' · commit edilmemiş iş var' : ''}`)),
      sayfalamaCubugu(kopyaDilim, s => { st.kopya = s; (d.peAcik ||= {}).kopya = true; projeCiz(); })) : null,
    v.git ? h('details', { open: !!d.peAcik?.bugun, ontoggle: e => { (d.peAcik ||= {}).bugun = e.target.open; } },
      h('summary', {}, 'Bugünkü commitler ve açık dosyalar'),
      liste(bugunDilim.ogeler, 'Bugün değişiklik yok.'),
      sayfalamaCubugu(bugunDilim, s => { st.bugun = s; (d.peAcik ||= {}).bugun = true; projeCiz(); }))
      : h('div', { class: 'alan' }, h('p', { class: 'soluk' }, 'Git deposu değil ya da henüz commit yok. İş kartları ve git yardımı kapalı.'),
        !v.depo ? h('button', { type: 'button', class: 'dugme', title: cevir('git init -b main; dosyalara dokunmaz, commit atmaz'), onclick: dene(async () => {
          if (!(await onayla('Bu klasör Git deposu yapılsın mı? Yalnızca git init çalışır; dosyalara dokunulmaz, commit atılmaz.'))) return;
          await iste('depo_yap', { yol: v.yol }); tost(cevir('Git deposu oluşturuldu.')); await projeYukle();
        }) }, 'Git deposu yap') : null));
  const sonuc = d.peSonuc;
  const gitAciklama = {
    commit_mesaji: 'Değişikliklerden kısa bir mesaj yazar',
    commit_oncesi: 'Sır, büyük dosya ve biçim kontrolü',
    pr_taslagi: 'Dalın farkından başlık ve açıklama',
    cakisma: 'Çakışan dosyaları bulur',
    surum_notlari: 'Son etiketten bu yana neler değişti'
  };
  const gitSira = ['commit_mesaji', 'commit_oncesi', 'pr_taslagi', 'cakisma', 'surum_notlari'];
  const sirali = [...gitSira.map(ad => GIT_ISLERI.find(([k]) => k === ad)), ...GIT_ISLERI.filter(([k]) => !gitSira.includes(k))];
  const gitSatirlari = sirali.map(([islem, ad, yaz]) => h('button', { type: 'button', class: 'satir', 'aria-pressed': String(sonuc?.islem === islem), onclick: dene(async () => {
      const yol = d.yol, is = d.sohbetler.find(s => s.yol === yol)?.baslik || '', y = await iste('git_yardimci', { yol, islem, gorev: ['dal_adi', 'commit_mesaji', 'pr_taslagi'].includes(islem) ? is : '' });
      if (d.yol !== yol || d.ekran !== 'proje-ekrani') return;
      d.peSonuc = { islem, metin: yaz(y) }; projeCiz();
    }) }, h('span', {}, ad, gitAciklama[islem] ? h('small', {}, gitAciklama[islem]) : null), h('span', { 'aria-hidden': 'true' }, '›')));
  const gitBolumu = v.git ? bolum('Git yardımı', h('p', { class: 'soluk kucuk' }, 'Yalnızca metin hazırlar, dosya değiştirmez ve commit atmaz.'),
    h('div', { class: 'git-satirlari' }, gitSatirlari.slice(0, 5),
      h('details', { open: sirali.slice(5).some(([ad]) => ad === sonuc?.islem) }, h('summary', {}, 'Diğer işlemler'), gitSatirlari.slice(5))),
    sonuc ? sonucKutusu(sonuc.metin, null, SORULUR.includes(sonuc.islem)) : null) : null;
  const alan = (ad, aciklama, deger, kaydet, rows = 3) => {
    const t = h('textarea', { class: 'girdi', rows: String(rows), 'aria-label': ad }); t.value = deger;
    const dugme = h('button', { type: 'button', class: 'dugme', disabled: true, onclick: dene(async () => { await kaydet(t.value); dugme.disabled = true; dugme.textContent = cevir('Kaydedildi'); }) }, 'Kaydet');
    t.oninput = () => { dugme.disabled = false; dugme.textContent = cevir('Kaydet'); };
    return h('div', { class: 'bilgi-alani' }, h('strong', {}, ad), h('span', { class: 'soluk kucuk' }, aciklama), t, h('div', {}, dugme));
  };
  const b = v.bilgi, yaz = async veri => { v.bilgi = await iste('proje_bilgi_yaz', { yol: v.yol, ...veri }); };
  const bilgi = bolum('Asistanlar için notlar', h('p', { class: 'soluk kucuk' }, 'Bu projede yazdığın her mesaja eklenir. Parola ve anahtar yazma.'),
    v.git ? ortakNotAlani(v) : null,
    h('details', { open: !!(b.sabit_dosyalar.length || b.kararlar.length || b.baglantilar.length || b.terimler.length || b.referanslar?.length) }, h('summary', {}, 'Dosyalar, kararlar, bağlantılar ve terimler'),
      alan('Sabit dosyalar', 'Her satıra bir dosya yolu.', b.sabit_dosyalar.join('\n'), m => yaz({ sabit_dosyalar: m.split('\n') })),
      alan('Kararlar', 'Karar: gerekçe', satirYaz(b.kararlar, 'baslik', 'gerekce'), m => yaz({ kararlar: satirlaraBol(m, 'baslik', 'gerekce').map(k => ({ ...k, tarih: v.bilgi.kararlar.find(e => e.baslik === k.baslik)?.tarih })) })),
      alan('Bağlantılar', 'Ad: adres', satirYaz(b.baglantilar, 'ad', 'url'), m => yaz({ baglantilar: satirlaraBol(m, 'ad', 'url') })),
      alan('Terimler', 'Terim: açıklama', satirYaz(b.terimler, 'terim', 'aciklama'), m => yaz({ terimler: satirlaraBol(m, 'terim', 'aciklama') })),
      alan('Referanslar', 'ad: klasör yolu. Mesajda @ad klasörü, @ad/dosya o dosyayı ekler.', satirYaz(b.referanslar || [], 'ad', 'yol'), m => yaz({ referanslar: satirlaraBol(m, 'ad', 'yol') }))));
  const kartYap = async (kart, eylem, ek = {}) => { await iste('kart_islem', { yol: v.yol, ajan: kart, eylem, ...ek }); await projeYukle(); };
  const eski = new Map(v.eski.map(e => [e.ajan, e]));
  const HALLER = { aktif: 'sürüyor', beklemede: 'bekliyor', bitti: 'bitti' };
  // devir birak: kart boşa çıkar, tuttuğu dosya alanları serbest kalır
  const birak = i => h('button', { type: 'button', class: 'dugme', title: cevir('Kart boşa çıkar, tuttuğu dosya alanları serbest kalır'), onclick: dene(async () => {
    if (!(await onayla(`${i.kart} kartı boşa çıkarılsın mı? Tuttuğu dosya alanları bırakılır.`))) return;
    await iste('devir_birak', { yol: v.yol, ajan: i.kart }); v.devir = null; await projeYukle();
  }) }, 'Bırak');
  const isDilim = sayfaDilimi(v.isler || [], st.isler, 8);
  st.isler = isDilim.sayfa;
  const isler = v.git ? bolum('İşler', v.isler.length ? h('div', {}, h('div', { class: 'liste' }, isDilim.ogeler.map(i => {
    const e = eski.get(i.kart);
    const kime = h('select', { 'aria-label': 'Devredilecek asistan' }, gorevAjanlari().filter(a => a.ad !== i.kart.split('-')[0]).map(a => h('option', { value: a.ad }, a.baslik)));
    return h('div', { class: 'is' }, rozet(i.kart.split('-')[0]), h('div', {}, h('strong', {}, i.gorev || '(görev yazılmamış)'),
      h('span', { class: 'soluk' }, [i.kart, HALLER[i.durum] || i.durum, i.turlar ? `${i.turlar} istek` : '', `devir bilgisi %${i.kalite}`].filter(Boolean).join(' · ')),
      e ? h('div', {}, h('p', { class: 'sorun kucuk' }, `${Math.floor(e.gun)} gündür ilerlemedi.`), h('div', { class: 'alan' },
        h('button', { type: 'button', class: 'dugme', onclick: dene(() => kartYap(i.kart, 'kapat')) }, 'Kapat'), h('button', { type: 'button', class: 'dugme', onclick: dene(() => kartYap(i.kart, 'ertele')) }, '2 gün ertele'),
        kime, h('button', { type: 'button', class: 'dugme', onclick: dene(() => kartYap(i.kart, 'devret', { hedef_ajan: kime.value })) }, 'Devret'), birak(i))) : null,
      !e && ['aktif', 'beklemede'].includes(i.durum) ? h('details', {}, h('summary', {}, 'Devret ya da bırak'), h('div', { class: 'alan' },
        kime, h('button', { type: 'button', class: 'dugme', onclick: dene(() => kartYap(i.kart, 'devret', { hedef_ajan: kime.value })) }, 'Devret'), birak(i),
        h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { if (await onayla(`${i.kart} işi bitti olarak kapatılsın mı?`)) await kartYap(i.kart, 'kapat'); }) }, 'Kapat'))) : null,
      h('details', {}, h('summary', {}, 'Ayrıntı'), liste([i.sonraki && 'Sıradaki: ' + i.sonraki, ...i.eksikler.map(x => 'Eksik: ' + x), ...i.commitler.map(c => 'Commit: ' + c)].filter(Boolean), 'Ek bilgi yok.'),
        i.ders ? h('button', { type: 'button', class: 'dugme', onclick: dene(async () => {
          const not = v.notAlani.querySelector('textarea');
          not.value = (not.value.trimEnd() + '\n- ' + i.ders).trim();
          not.oninput();
          not.focus();
        }) }, 'Dersi ortak nota ekle') : null)));
  })), sayfalamaCubugu(isDilim, s => { st.isler = s; projeCiz(); })) : h('p', { class: 'soluk' }, 'Henüz iş kartı yok.')) : null;
  const test = testBolumu(v), plan = v.git ? planBolumu(v) : null;
  const temizlik = bolum('Temizlik', temizlikCiz(v));
  const devirKaydi = v.git ? bolum('Devir mesajları', devirBolumu(v)) : null;
  const raporDilim = d.peGenel?.rapor ? sayfaDilimi(d.peGenel.rapor.projeler, st.rapor, 10) : null;
  if (raporDilim) st.rapor = raporDilim.sayfa;
  const izinKurallari = bolum('İzin kuralları', izinKurallariCiz(v));
  const tumu = bolum('Bütün projeler', h('div', { class: 'alan' },
    h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { st.rapor = 1; d.peGenel = { rapor: await iste('rapor') }; projeCiz(); }) }, 'Son 7 gün'),
    h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { d.peGenel = { pano: await iste('pano_gorunumu') }; projeCiz(); }) }, 'İş panosu'),
    h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { d.peGenel = { kopyalar: (await iste('tum_kopyalar')).projeler }; projeCiz(); }) }, 'Çalışma kopyaları'),
    h('button', { type: 'button', class: 'dugme', onclick: () => { d.peGenel = { tara: { klasor: v.yol.replace(/[\\/][^\\/]+$/, '') } }; projeCiz(); } }, 'Depoları bul'),
    h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { d.peGenel = { gizli: (await iste('gizli_projeler')).gizli }; projeCiz(); }) }, 'Gizli projeler'),
    h('button', { type: 'button', class: 'dugme', onclick: projeGizle }, 'Bu projeyi listeden gizle')),
    panoAraclari(),
    raporDilim ? h('div', {}, h('div', { class: 'liste' }, raporDilim.ogeler.map(x => h('div', { class: 'is' }, h('div', {}, h('strong', {}, x.proje),
      h('span', { class: 'soluk' }, [`${x.haftalik_commit_sayisi} commit`, `${x.aktif_kartlar.length} süren iş`, x.bugun_biten.length ? 'bugün biten: ' + x.bugun_biten.join(', ') : ''].filter(Boolean).join(' · ')))))),
      sayfalamaCubugu(raporDilim, s => { st.rapor = s; projeCiz(); })) : null,
    d.peGenel?.pano ? h('div', { class: 'pano' }, [['aktif', 'Sürüyor'], ['beklemede', 'Bekliyor'], ['bitti', 'Son bitenler']].map(([k, ad]) => h('div', {}, h('h3', {}, `${ad} · ${d.peGenel.pano[k].length}`),
      d.peGenel.pano[k].map(x => h('div', { class: 'pano-kart' }, h('strong', {}, x.gorev || x.ajan), h('span', { class: 'soluk kucuk' }, `${x.proje} · ${x.ajan}`)))))) : null);
  const ust = el('govde').scrollTop;
  const metrik = (ad, deger) => h('div', {}, h('span', { class: 'soluk kucuk' }, ad), h('strong', {}, deger));
  const acik = d.sohbetler.filter(s => s.yol === v.yol && s.hal !== 'bitti').length;
  const sonTest = h('strong', { role: 'status' });
  v.testGoster = () => {
    sonTest.textContent = cevir(v.test_calisiyor ? 'Testler çalışıyor…' : { basarili: 'Geçti', basarisiz: 'Başarısız' }[v.son_test] || 'Henüz yok');
    sonTest.className = v.test_calisiyor ? '' : v.son_test || '';
    v.calistir.disabled = !v.bilgi.test_komutu || v.test_calisiyor;
  };
  v.testGoster();
  const sayilar = h('div', { class: 'metrikler' },
    metrik('Bugün', v.git ? v.bugun.commitler.length + ' commit' : '—'),
    metrik('Commit edilmemiş', v.git ? v.bugun.acik_dosyalar.length + ' ' + cevir('dosya') : '—'),
    h('div', {}, h('span', { class: 'soluk kucuk' }, 'Son test'), sonTest),
    metrik('Açık iş', acik + ' ' + cevir('sohbet')));
  const ana = h('div', { class: 'proje-ana' }, gitBolumu, h('div', { class: 'proje-sag' }, test, bilgi));
  kutu.replaceChildren(...[kimlikSerit, sayilar, uyariSayisi ? ozet : null, ana, !uyariSayisi ? ozet : null, plan, isler, devirKaydi, izinKurallari, temizlik, tumu].filter(Boolean));
  el('govde').scrollTop = ust;
}

const KURAL_TURU = { komut: 'Komut', dosya: 'Dosya', arac: 'Araç' };
// Projeye özel "hep izin ver" kuralları ve hiçbir asistanın aşamayacağı yasaklar (pencere/kurallar.py).
function izinKurallariCiz(v) {
  if (!v.kurallar) {
    iste('izin_kurallari', { yol: v.yol }).then(k => { v.kurallar = k; if (d.pe === v && d.ekran === 'proje-ekrani') koruyarak(projeCiz); }).catch(() => {});
    return h('p', { class: 'soluk' }, 'Yükleniyor…');
  }
  const k = v.kurallar, yenile = async yanit => { v.kurallar = { ...k, ...yanit }; projeCiz(); };
  const satir = (x, sil) => h('div', { class: 'is' }, h('div', {}, h('strong', {}, x.desen), h('span', { class: 'soluk' }, [cevir(KURAL_TURU[x.tur]), x.neden].filter(Boolean).join(' · '))),
    sil ? h('button', { type: 'button', class: 'dugme', onclick: dene(sil) }, 'Kaldır') : null);
  const tur = h('select', { 'aria-label': 'Yasak türü' }, Object.entries(KURAL_TURU).map(([a, b]) => h('option', { value: a }, b)));
  const desen = h('input', { class: 'girdi', 'aria-label': 'Yasak deseni', placeholder: 'ör. docker * ya da secrets/*' });
  const neden = h('input', { class: 'girdi', 'aria-label': 'Yasağın nedeni', placeholder: 'Neden (isteğe bağlı)' });
  return [
    h('p', { class: 'soluk kucuk' }, 'Onay kartındaki “Bu projede hep izin ver” buraya kural ekler. Eşleşen istek sorulmadan geçer; silme, proje dışı ve push gibi adımlar yine sorulur. * her şeyle eşleşir.'),
    k.proje.length ? h('div', { class: 'liste' }, k.proje.map(x => satir(x, async () => yenile(await iste('izin_kurali_yaz', { yol: v.yol, tur: x.tur, desen: x.desen, sil: true }))))) : h('p', { class: 'soluk' }, 'Bu projede kural yok.'),
    h('h3', {}, 'Yasaklar'),
    h('p', { class: 'soluk kucuk' }, 'Bütün projelerde, her asistanda ve her modda sormadan reddedilir. Proje kuralı yasağı aşamaz.'),
    k.yasaklar.length ? h('div', { class: 'liste' }, k.yasaklar.map(x => satir(x, async () => yenile(await iste('yasak_yaz', { tur: x.tur, desen: x.desen, sil: true }))))) : null,
    h('div', { class: 'alan' }, tur, desen, neden, h('button', { type: 'button', class: 'dugme', onclick: dene(async () => {
      yenile(await iste('yasak_yaz', { tur: tur.value, desen: desen.value, neden: neden.value }));
    }) }, 'Yasak ekle')),
    h('details', {}, h('summary', {}, `${k.yerlesik.length} yerleşik yasak`), h('div', { class: 'liste' }, k.yerlesik.map(x => satir(x))))];
}

function ortakNotAlani(v) {
  if (v.notAlani) return v.notAlani;
  const not = h('textarea', { class: 'girdi', rows: '4', maxlength: '8000', 'aria-label': 'Ortak not' });
  const durum = h('small', { class: 'soluk', role: 'status' }, 'Yazdıkça kaydedilir.');
  not.value = v.taslakNot ?? v.not;
  const kaydet = async () => {
    clearTimeout(v.notZamani);
    if (v.kaydediyor || v.taslakNot == null) return;
    const metin = v.taslakNot;
    v.kaydediyor = true;
    try {
      v.not = (await iste('ortak_not_yaz', { yol: v.yol, metin })).metin;
      if (v.taslakNot === metin) {
        delete v.taslakNot;
        durum.textContent = cevir('Kaydedildi');
      }
    } catch (e) {
      durum.textContent = e.message;
      uyar(e.message);
    } finally {
      v.kaydediyor = false;
      if (v.taslakNot != null && v.taslakNot !== metin) kaydet();
    }
  };
  not.oninput = () => {
    v.taslakNot = not.value;
    durum.textContent = cevir('Kaydediliyor…');
    clearTimeout(v.notZamani);
    v.notZamani = setTimeout(kaydet, 450);
  };
  not.onblur = kaydet;
  v.notAlani = h('div', { class: 'bilgi-alani' }, h('span', { class: 'soluk kucuk' }, 'Terminaldeki asistanlar da devir kaydında görür.'), not, durum);
  return v.notAlani;
}

// --- test ve iş planı (Proje ekranı) ---
function testBolumu(v) {
  const yol = v.yol, komut = h('input', { class: 'girdi', 'aria-label': 'Test komutu', placeholder: v.profil.test_komutlari[0] || 'ör. npm test', value: v.bilgi.test_komutu });
  const t = d.test?.yol === yol ? d.test : d.test = { yol }, v2 = t.kapsam, s = t.sinama;
  const dosya = h('select', { 'aria-label': 'Sınanacak dosya' }, (t.aday?.dosyalar || []).map(y => h('option', { value: y }, ham(y))));
  const calistir = h('button', { type: 'button', class: 'dugme ana', disabled: !v.bilgi.test_komutu || v.test_calisiyor,
    onclick: dene(async () => {
      calistir.disabled = true;
      try { await iste('test_calistir', { yol }); }
      catch (e) { calistir.disabled = false; throw e; }
    }) }, 'Çalıştır');
  v.calistir = calistir;
  const kaydet = h('button', { type: 'button', class: 'dugme', hidden: true, onclick: dene(async () => {
    v.bilgi = await iste('proje_bilgi_yaz', { yol, test_komutu: komut.value });
    t.ileti = v.bilgi.test_komutu ? 'Kaydedildi.' : 'Kendiliğinden test kapatıldı.';
    if (d.pe === v && d.ekran === 'proje-ekrani') projeCiz();
  }) }, 'Kaydet');
  komut.oninput = () => {
    v.komutTaslak = komut.value;
    kaydet.hidden = komut.value === (v.bilgi.test_komutu || '');
    calistir.hidden = !kaydet.hidden;
  };
  if (v.komutTaslak != null) { komut.value = v.komutTaslak; komut.oninput(); }
  return h('section', { class: 'bolum' }, h('h2', {}, 'Test komutu'), h('p', { class: 'soluk kucuk' }, 'Bir yanıt dosya değiştirince bu komut kendiliğinden çalışır, sonucu sohbetin üstünde görünür. Boş bırakırsan çalışmaz.'),
    h('div', { class: 'alan' }, komut, kaydet, calistir),
    t.ileti ? h('p', { role: 'status' }, t.ileti) : null,
    h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: !!v.bilgi.bicimle, onchange: dene(async e => {
      v.bilgi = await iste('proje_bilgi_yaz', { yol, bicimle: e.target.checked });
      tost(v.bilgi.bicimle ? 'Değişen dosyalar yanıttan sonra biçimlendirilecek' : 'Biçimlendirme kapatıldı');
    }) }), ' ', 'Yanıttan sonra değişen dosyaları projenin biçimlendiricisiyle düzelt (Prettier, Ruff, Black, gofmt, rustfmt…)'),
    v.git ? h('details', { open: !!(v2 || t.aday) }, h('summary', {}, 'Test kalitesini ölç'),
      h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { t.kapsam = await iste('kapsam', { yol }); projeCiz(); }) }, 'Değişen satırların kapsamı'),
      v.bilgi.test_komutu ? h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { t.aday = await iste('sinanabilir', { yol }); t.sinama = null; projeCiz(); }) }, 'Testler hatayı yakalıyor mu?') : null) : null,
    v2 ? (v2.rapor == null ? h('p', { class: 'soluk' }, 'Kapsam raporu yok. Testlerini coverage.json, coverage.xml ya da lcov.info üretecek biçimde çalıştır, sonra yeniden dene.')
      : h('div', {}, h('p', {}, v2.toplam ? `Değişen ${v2.toplam} satırın ${v2.calisan} tanesini testler çalıştırdı.` : 'Değişen satırlar raporda yok.'), v2.eski ? h('p', { class: 'sorun' }, `${v2.rapor} dosyalardan eski. Testleri yeniden çalıştır.`) : null,
        h('ul', { class: 'sade' }, v2.dosyalar.filter(x => x.eksik.length).map(x => h('li', {}, ham(`${x.dosya}: ${x.eksik.join(', ')}`)))))) : null,
    t.aday ? (t.aday.dosyalar.length ? h('div', {}, h('p', { class: 'soluk kucuk' }, 'Geçici bir kopyada seçtiğin dosyaya en çok 5 küçük hata konur ve her biri için testler çalıştırılır. Projen değişmez.'),
      h('div', { class: 'alan' }, dosya, h('button', { type: 'button', class: 'dugme', disabled: !!t.sinaniyor, onclick: dene(async () => { await iste('testi_sina', { yol, dosya: dosya.value }); Object.assign(t, { sinaniyor: true, sinama: null }); projeCiz(); }) }, 'Sına'),
        t.sinaniyor ? [h('span', { class: 'soluk calisiyor', role: 'status' }, 'Testler çalışıyor…'), h('button', { type: 'button', class: 'dugme', onclick: dene(() => iste('sinamayi_durdur', { yol })) }, 'Durdur')] : null)) : h('p', { class: 'soluk' }, 'Sınanacak değişmiş kod dosyası yok.')) : null,
    s ? s.hata ? h('p', { class: 'hata' }, s.hata) : h('div', {}, h('p', { role: 'status' }, s.toplam ? `${s.toplam} hatanın ${s.yakalanan} tanesini testler yakaladı.` : 'Bu dosyanın değişen satırlarında denenecek yer bulunamadı.'),
      h('ul', { class: 'sade' }, s.sonuclar.filter(x => !x.yakalandi).map(x => h('li', { class: 'sorun' }, `Yakalanmadı · satır ${x.satir}: `, h('code', {}, ham(x.metin)), ` (${x.mutasyon})`)))) : null);
}
async function planYukle(yol) { const y = await iste('is_planlari', { yol }); d.planlar = { yol, liste: y.planlar }; if (d.ekran === 'proje-ekrani' && d.pe?.yol === yol) koruyarak(projeCiz); }
function planBolumu(v) {
  const p = d.planlar?.yol === v.yol ? d.planlar : null, f = d.planForm?.kok === v.yol ? d.planForm : null;
  const dugme = (ad, is, ek = {}) => h('button', { type: 'button', class: 'dugme', onclick: dene(is), ...ek }, ad);
  const ic = [h('p', { class: 'soluk kucuk' }, 'Büyük işi parçalara ayır. Her parça ayrı çalışma kopyasında kendi sohbetinde ilerler, parçalar farklı projelerde olabilir.')];
  for (const plan of p?.liste || []) ic.push(h('div', { class: 'plan' }, h('div', { class: 'alan' }, h('strong', {}, ham(plan.hedef)), dugme('Planı kaldır', async () => {
    if (!(await onayla('Plan kaldırılsın mı? Sohbetler ve çalışma kopyaları kalır.'))) return;
    await iste('is_plani_sil', { plan: plan.no }); await planYukle(v.yol);
  })), h('div', { class: 'liste' }, plan.parcalar.map((x, i) => {
    const kim = h('select', { 'aria-label': 'Parçayı yapacak asistan' }, gorevAjanlari().filter(a => a.kurulu).map(a => h('option', { value: a.ad, selected: a.ad === d.ajan }, a.baslik)));
    return h('div', { class: 'is' }, h('div', {}, h('strong', {}, ham(`${i + 1}. ${x.gorev}`)), h('span', { class: 'soluk' }, [x.proje, x.durum, x.bekledigi.length ? `önce ${x.bekledigi.join(', ')}. parça` : '', x.alan.join(', ')].filter(Boolean).join(' · '))),
      x.durum === 'hazır' ? [kim, dugme('Başlat', async () => {
        const y = await onayliIste('is_parcasi_basla', { plan: plan.no, parca: i, ajan: kim.value });
        if (!y) return;
        d.projeler = (await iste('acilis')).projeler; Object.assign(d, await iste('liste')); await sohbetAc(y.no);
      })] : null,
      x.sohbet ? dugme('Sohbeti aç', () => sohbetAc(x.sohbet)) : null,
      x.sohbet || x.durum === 'bitti' ? dugme(x.durum === 'bitti' ? 'Yeniden aç' : 'Bitti', async () => { await iste('is_parcasi_bitti', { plan: plan.no, parca: i, bitti: x.durum !== 'bitti' }); await planYukle(v.yol); },
        { title: 'Sonraki parça bu işe dayanıyorsa önce değişiklikleri birleştir' }) : null);
  })), h('p', { class: 'soluk kucuk' }, ham(plan.depolar.map(x => `${x.ad}${x.dal ? ' · ' + x.dal : ''}${x.degisen ? ` · ${x.degisen} değişen dosya` : ''}`).join(' — ')))));
  if (!f) {
    const hedef = h('input', { class: 'girdi', 'aria-label': 'Bölünecek iş', placeholder: 'Bölünecek iş' });
    const sayi = h('select', { 'aria-label': 'Parça sayısı' }, [2, 3, 4].map(n => h('option', { value: String(n) }, `${n} parça`)));
    ic.push(h('div', { class: 'alan' }, hedef, sayi, dugme('İşi böl', async () => {
      const y = await iste('is_bol', { yol: v.yol, hedef: hedef.value, sayi: Number(sayi.value) });
      d.planForm = { kok: v.yol, hedef: hedef.value, parcalar: y.parcalar }; projeCiz();
    })));
  } else ic.push(h('div', { class: 'plan' }, h('strong', {}, ham(f.hedef)), h('p', { class: 'soluk kucuk' }, 'Görevleri kendi sözlerinle yaz. Kopyalara yalnızca commit edilmiş dosyalar gider.'),
    f.parcalar.map((x, i) => {
      const gorev = h('textarea', { class: 'girdi', rows: '2', 'aria-label': `${i + 1}. parçanın görevi`, oninput: e => { x.gorev = e.target.value; } }); gorev.value = x.gorev;
      return h('div', { class: 'bilgi-alani' }, h('strong', {}, `${i + 1}. parça`), gorev, h('div', { class: 'alan' },
        h('select', { 'aria-label': 'Proje', onchange: e => { x.yol = e.target.value; } }, d.projeler.map(k => h('option', { value: k.yol, selected: k.yol === x.yol }, ham(projeEtiketi(k))))),
        h('input', { class: 'girdi', 'aria-label': 'Dosya alanları', placeholder: 'ör. api/**, web/**', value: x.alan.join(', '), oninput: e => { x.alan = e.target.value.split(',').map(s => s.trim()).filter(Boolean); } }),
        f.parcalar.length > 1 ? dugme('Parçayı çıkar', () => { f.parcalar.splice(i, 1); for (const k of f.parcalar) k.once = k.once.filter(n => n !== i).map(n => n > i ? n - 1 : n); projeCiz(); }) : null),
        f.parcalar.length > 1 ? h('div', { class: 'alan' }, h('span', { class: 'soluk kucuk' }, 'Önce bitmesi gereken:'), f.parcalar.map((_, n) => n === i ? null : h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: x.once.includes(n),
          onchange: e => { x.once = e.target.checked ? [...x.once, n] : x.once.filter(k => k !== n); } }), `${n + 1}. parça`))) : null);
    }), h('div', { class: 'alan' }, dugme('Parça ekle', () => { f.parcalar.push({ gorev: '', yol: v.yol, alan: [], once: [] }); projeCiz(); }),
      dugme('Planı kaydet', async () => { await iste('is_plani_kaydet', { hedef: f.hedef, parcalar: f.parcalar }); d.planForm = null; await planYukle(v.yol); }), dugme('Vazgeç', () => { d.planForm = null; projeCiz(); }))));
  return h('section', { class: 'bolum' }, h('h2', {}, 'İş planı'), ic);
}

// --- panel eklentileri: kendi yalıtılmış çerçevesinde çalışır, yalnızca izin verilen veriyi alır ---
function eklentiBolumu(st = null) {
  const liste = d.eklentiler || [];
  if (!liste.length) return null;
  const izin = { okuma: 'proje adı ve değişen dosyalar', sohbet_ozeti: 'sohbet başlıkları', proje_bilgi: 'proje notları' };
  const q = arama(st?.ara || '');
  const suzulen = liste.filter(e => !q || arama(e.baslik + ' ' + (e.aciklama || '')).includes(q));
  const dilim = sayfaDilimi(suzulen, st?.eklenti || 1, 8);
  if (st) st.eklenti = dilim.sayfa;
  return h('section', { class: 'bolum' }, h('h2', {}, 'Panel eklentileri'), h('p', { class: 'soluk kucuk' }, 'Eklenti internete bağlanamaz ve mesajlarını okuyamaz. Yalnızca güvendiğin eklentiyi aç.'),
    suzulen.length ? [dilim.ogeler.map(e => {
      const cerceve = e.acik ? h('iframe', { class: 'eklenti', sandbox: 'allow-scripts', src: '/eklenti/' + e.id, title: e.baslik }) : null;
      if (cerceve) cerceve.onload = async () => { try { cerceve.contentWindow.postMessage({ tur: 'veri', veri: await iste('eklenti_verisi', { kimlik: e.id, yol: d.yol, no: d.no }) }, '*'); } catch (hata) { uyar(hata.message); } };
      return h('div', {}, h('div', { class: 'is' }, h('div', {}, h('strong', {}, ham(`${e.baslik} ${e.surum}`)), h('span', { class: 'soluk' }, ham(e.aciklama)),
        h('span', { class: 'soluk' }, e.izinler.length ? 'Görebildiği: ' + e.izinler.map(i => cevir(izin[i])).join(', ') : 'Hiçbir veriyi göremez')),
        acKapa(e.acik, e.baslik, async acik => { d.eklentiler = (await iste('eklenti_ac', { kimlik: e.id, acik })).eklentiler; araclarCiz(); })), cerceve);
    }), sayfalamaCubugu(dilim, s => { if (st) st.eklenti = s; araclarCiz(); })] : h('p', { class: 'soluk' }, 'Eşleşme yok.'));
}

// --- Git Analizi ekranı ---
const gitAnalizAc = dene(async (sekme = null) => {
  if (!d.yol) throw new Error('Önce bir proje seç.');
  taslakSakla();
  d.ekran = 'git-analiz';
  if (d.ga?.yol !== d.yol) d.ga = { yol: d.yol, dal: '', gun: 90, sekme: 'graf', ara: '', sayfa: { commit: 1, dal: 1, dosya: 1, degisen: 1, kopya: 1 }, acikHash: null, detay: {}, v: null };
  if (typeof sekme === 'string') Object.assign(d.ga, { sekme, ara: '', acikHash: null });
  document.body.classList.remove('yan-acik');
  ciz(); el('govde').scrollTop = 0;
  await gitAnalizYukle();
});
async function gitAnalizYukle(fetchYap = false) {
  const g = d.ga;
  if (!g) return;
  const yol = d.yol;
  const sira = g.sira = (g.sira || 0) + 1;
  g.yukleniyor = true;
  g.dosyaGecmisi = null;
  g.dosyaFark = Object.create(null);
  g.acikDosya = null;
  if (d.ekran === 'git-analiz') gitAnalizCiz();
  try {
    let v;
    if (fetchYap) v = await iste('git_analiz_fetch', { yol });
    if (!v || g.dal || g.gun !== 90) {
      v = await iste('git_analiz', { yol, dal: g.dal || '', gun: g.gun || 90 });
    }
    if (d.yol !== yol || d.ga !== g || sira !== g.sira) return;
    g.v = v;
    g.dal = v.secili_dal || '';
    if (fetchYap) tost('Güncellendi');
  } finally {
    if (sira === g.sira) {
      g.yukleniyor = false;
      if (d.ekran === 'git-analiz' && d.ga === g) gitAnalizCiz();
    }
  }
}
const GIT_SAYFA = 12;

async function gitCommitAc(g, c, odakla = false) {
  g.acikHash = c?.hash || null;
  const ciz = () => {
    if (d.ga !== g || d.ekran !== 'git-analiz' || g.sekme !== 'commitler') return;
    gitAnalizCiz();
    if (odakla) {
      const satir = el('icerik').querySelector('.git-graf-oge.acik .git-graf-satir-btn');
      satir?.focus({ preventScroll: true });
      satir?.scrollIntoView({ block: 'nearest' });
    }
  };
  ciz();
  if (!c || g.detay[c.hash]) return;
  try {
    g.detay[c.hash] = await iste('git_analiz_commit', { yol: g.yol, hash: c.hash });
  } catch (hata) {
    if (g.acikHash === c.hash) { g.acikHash = null; ciz(); }
    throw hata;
  }
  if (g.acikHash === c.hash) {
    odakla = document.activeElement?.classList?.contains('git-graf-satir-btn');
    ciz();
  }
}

function gitDosyaDugmesi(g, dosya) {
  return h('button', { type: 'button', class: 'dugme kucuk-dugme', disabled: g.yukleniyor,
    title: dosya, onclick: dene(async () => {
      const once = { sekme: g.sekme, ara: g.ara, sayfa: g.sayfa.commit, hash: g.acikHash };
      const gecmis = g.dosyaGecmisi = { dosya, once };
      Object.assign(g, { sekme: 'commitler', ara: '', acikHash: null });
      g.sayfa.commit = 1;
      gitAnalizCiz();
      try {
        const v = await iste('git_dosya_gecmisi', { yol: g.yol, dosya, dal: g.dal });
        gecmis.commitler = v.commitler;
      } catch (hata) {
        gecmis.hata = hata.message;
      }
      if (d.ga === g && d.ekran === 'git-analiz' && g.dosyaGecmisi === gecmis) {
        gitAnalizCiz();
        el('ga-ara').focus();
      }
    }) }, 'Dosya geçmişi');
}

function gitFarkCiz(f) {
  return h('div', { class: 'git-dosya-fark' }, f.fark.split('\n').map(sat =>
    h('div', { class: sat.startsWith('+') && !sat.startsWith('+++') ? 'ekle' : sat.startsWith('-') && !sat.startsWith('---') ? 'cikar' : sat.startsWith('@@') ? 'baslik-satir' : null }, ham(sat))),
    f.kalan ? h('div', { class: 'soluk' }, `… ${f.kalan} satır daha`) : null);
}
function gitAnalizCiz() {
  const g = d.ga, kutu = el('icerik'), p = proje();
  el('baslik').textContent = cevir('Git Analizi');
  el('alt').textContent = cevir(p ? `${p.ad} · ${g?.v?.dal || p.yol}` : 'Seçili projenin dal, commit, sıcak dosya ve değişiklik analizi');
  if (!g?.v) return kutu.replaceChildren(iskelet(['kisa', 4], ['uzun'], ['orta']));
  const v = g.v;
  if (!v.git) return kutu.replaceChildren(h('section', { class: 'bolum' }, h('h2', {}, 'Git Analizi'), h('p', { class: 'soluk' }, 'Bu klasör bir Git deposu değil.')));
  const dil = d.ayar.dil === 'en' ? 'en' : 'tr';
  const say = n => (n || 0).toLocaleString(dil);
  const odakta = document.activeElement?.id === 'ga-ara';
  const imlec = odakta ? [document.activeElement.selectionStart, document.activeElement.selectionEnd] : null;

  const dalSec = h('select', { 'aria-label': 'Dal', onchange: dene(async e => { g.dal = e.target.value; g.sayfa.commit = 1; await gitAnalizYukle(); }) },
    h('option', { value: '', selected: !g.dal }, 'Tüm dallar'),
    (v.dallar || []).map(x => h('option', { value: x.ad, selected: g.dal === x.ad }, ham(x.ad + (x.aktif ? ' *' : '')))));
  const gunSec = h('select', { 'aria-label': 'Dönem', onchange: dene(async e => { g.gun = Number(e.target.value); await gitAnalizYukle(); }) },
    [[30, 'Son 30 gün'], [90, 'Son 90 gün'], [180, 'Son 180 gün']].map(([n, ad]) => h('option', { value: String(n), selected: g.gun === n }, ad)));
  const ustBar = h('div', { class: 'git-ust-bar' },
    h('div', { class: 'alan' }, dalSec, gunSec),
    h('div', { class: 'alan' },
      h('button', { type: 'button', class: 'dugme', title: cevir('Terminalde lazygit açar'), onclick: lazygitAc }, 'lazygit'),
      h('button', { type: 'button', class: 'dugme', disabled: !!g.yukleniyor, onclick: dene(() => gitAnalizYukle(true)) }, 'Fetch (uzakları güncelle)'),
      h('button', { type: 'button', class: 'dugme', disabled: !!g.yukleniyor, onclick: dene(() => gitAnalizYukle(false)) }, g.yukleniyor ? 'Yenileniyor…' : 'Yenile')));

  const o = v.ozet || {};
  const uzakMetin = v.uzak?.var ? `↑${v.uzak.onde} ↓${v.uzak.geride}` : 'Uzak yok';
  const metrik = (ad, deger, alt = '') => h('div', {}, h('span', { class: 'soluk kucuk' }, ad), h('strong', {}, deger), alt ? h('small', { class: 'soluk kucuk' }, alt) : null);
  const metrikler = h('div', { class: 'metrikler' },
    metrik('Toplam commit', say(o.toplam_commit), v.secili_dal || v.dal),
    metrik('Dallar', say(o.dal_sayisi), o.birlesmis_dal ? `${o.birlesmis_dal} ${cevir('Birleşmiş').toLowerCase()}` : v.ana_dal),
    metrik('Bekleyen değişiklik', say(o.degisen_sayisi), `${o.hazirlanan_sayisi || 0} ${cevir('Hazır').toLowerCase()} · ${o.izlenmeyen_sayisi || 0} ?`),
    metrik('Uzak ve kopyalar', uzakMetin, `${o.kopya_sayisi || 1} kopya · ${o.stash_sayisi || 0} stash`));

  // 30 günlük aktivite grafiği
  const gunler = v.gunluk || [];
  const tepe = Math.max(0, ...gunler.map(x => x.sayi));
  const gunAdi = t => new Date(t + 'T12:00:00').toLocaleDateString(dil, { month: 'short', day: 'numeric' });
  const grafikKart = gunler.length ? h('section', { class: 'bolum' },
    h('h2', {}, 'Son 30 günlük commit aktivitesi'),
    h('div', { class: 'git-cubuklar' }, gunler.map(x => {
      const bilgi = `${gunAdi(x.tarih)} · ${say(x.sayi)} commit`;
      const cubuk = h('span', { role: 'img', title: bilgi, 'aria-label': bilgi, class: x.sayi ? null : 'bos-gun' });
      cubuk.style.height = Math.max(4, x.sayi / (tepe || 1) * 100) + '%';
      return cubuk;
    })),
    h('div', { class: 'eksen' }, gunAdi(gunler[0].tarih), h('span', {}, 'Zirve', ' · ', say(tepe)), gunAdi(gunler.at(-1).tarih))) : null;

  const sekmeler = h('nav', { class: 'rapor-sekme', 'aria-label': 'Git Analizi' },
    [['graf', 'Dal grafiği'], ['commitler', `Commitler (${(v.commitler || []).length})`],
     ['dallar', `Dallar ve kopyalar (${(v.dallar || []).length})`],
     ['sicak', `Sıcak dosyalar ve yazarlar (${(v.sicak_dosyalar || []).length})`],
     ['degisenler', `Değişiklikler (${(v.degisenler || []).length})`]].map(([kod, ad]) =>
      h('button', { type: 'button', 'aria-pressed': String(g.sekme === kod), onclick: () => { g.sekme = kod; g.ara = ''; g.dosyaGecmisi = null; gitAnalizCiz(); } }, ad)));

  const araYer = { commitler: 'Commit ara', dallar: 'Dal ara', sicak: 'Dosya ara', degisenler: 'Dosya ara' }[g.sekme] || 'Ara';
  const araGirdi = h('input', { id: 'ga-ara', type: 'search', class: 'girdi', 'aria-label': araYer, placeholder: araYer, value: g.ara || '',
    oninput: e => { g.ara = e.target.value; g.sayfa = { commit: 1, dal: 1, dosya: 1, degisen: 1, kopya: 1 }; gitAnalizCiz(); } });
  const q = arama(g.ara || '');

  let icerik = null;
  if (g.sekme === 'graf') {
    icerik = gitDalGrafigi(v.commitler || [], dene(async (c, i) => {
      g.sekme = 'commitler';
      g.ara = '';
      g.sayfa.commit = Math.floor(i / GIT_SAYFA) + 1;
      await gitCommitAc(g, c, true);
    }));
  } else if (g.sekme === 'commitler') {
    const gecmis = g.dosyaGecmisi;
    const kaynak = gecmis ? gecmis.commitler : v.commitler;
    const suz = (kaynak || []).filter(c => !q || arama(`${c.hash} ${c.kisa} ${c.konu} ${c.yazar} ${(c.dallar || []).join(' ')}`).includes(q));
    const dilim = sayfaDilimi(suz, g.sayfa.commit, GIT_SAYFA);
    g.sayfa.commit = dilim.sayfa;
    icerik = h('section', { class: 'bolum' },
      gecmis ? h('div', { class: 'alan dosya-gecmis-baslik' },
        h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => {
          const { sekme, ara, sayfa, hash } = gecmis.once;
          Object.assign(g, { sekme, ara, acikHash: hash, dosyaGecmisi: null });
          g.sayfa.commit = sayfa;
          gitAnalizCiz();
        } }, 'Geri'),
        h('strong', {}, 'Dosya geçmişi'), h('code', {}, ham(gecmis.dosya)),
        h('small', { class: 'soluk' }, 'Son 60 commit')) : null,
      h('div', { class: 'alan' }, araGirdi),
      gecmis && !kaynak ? h('p', { role: 'status' }, gecmis.hata ? ham(gecmis.hata) : 'Okunuyor…') :
      dilim.ogeler.length ? h('div', { class: 'git-graf-liste' }, dilim.ogeler.map(c => {
        const acik = g.acikHash === c.hash, det = g.detay[c.hash];
        const tikla = dene(() => gitCommitAc(g, acik ? null : c));
        const rozetler = (c.dallar || []).slice(0, 4).map(dl => {
          const head = dl.startsWith('HEAD');
          const tag = dl.startsWith('tag:');
          const uzak = !head && !tag && dl.includes('/');
          const sinif = head ? 'git-ref head' : tag ? 'git-ref tag' : uzak ? 'git-ref uzak' : 'git-ref dal';
          return h('span', { class: sinif }, ham(dl.replace(/^HEAD -> /, 'HEAD · ')));
        });
        return h('div', { class: 'git-graf-oge' + (acik ? ' acik' : '') },
          h('button', { type: 'button', class: 'git-graf-satir-btn', 'aria-expanded': String(acik), onclick: tikla },
            h('span', { class: 'git-graf-metin' },
              ...rozetler,
              h('strong', { class: 'git-graf-konu', title: c.konu }, ham(c.konu)),
              c.birlestirme ? h('span', { class: 'git-rozet birlesmis' }, 'Birleştirme') : null),
            h('span', { class: 'git-graf-sag' },
              c.eklenen ? h('span', { class: 'git-fark-ekle' }, `+${c.eklenen}`) : null,
              c.silinen ? h('span', { class: 'git-fark-cikar' }, `-${c.silinen}`) : null,
              h('span', { class: 'git-graf-yazar' }, ham(c.yazar)),
              h('span', { class: 'git-graf-tarih' }, ham(c.tarih)),
              h('span', { class: 'git-hash' }, ham(c.kisa)))),
          acik ? h('div', { class: 'git-commit-detay' },
            !det ? h('span', { class: 'soluk kucuk' }, 'Okunuyor…') : [
              det.govde ? h('p', { class: 'soluk kucuk sar' }, ham(det.govde)) : null,
              det.dosyalar?.length ? h('div', { class: 'alan' }, det.dosyalar.slice(0, 15).map(df =>
                h('span', { class: 'git-rozet' }, ham(df.dosya), ' ', h('span', { class: 'git-fark-ekle' }, `+${df.eklenen}`), ' ', h('span', { class: 'git-fark-cikar' }, `-${df.silinen}`)))) : null,
              det.fark ? gitFarkCiz(det) : null,
              h('button', { type: 'button', class: 'dugme kucuk-dugme hash-kopyala', onclick: dene(async () => {
                await navigator.clipboard.writeText(c.hash);
                tost('Commit kimliği kopyalandı.');
              }) }, simge('kopyala'), 'Kimliği kopyala'),
              h('div', { class: 'alan' }, h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => mesajaYaz(`\`${c.kisa}\` commit'ini (${c.konu}) incele ve olası riskleri özetle.`) }, 'Asistana sor'))]) : null);
      })) : h('p', { class: 'soluk' }, 'Eşleşme yok.'),
      sayfalamaCubugu(dilim, s => { g.sayfa.commit = s; gitAnalizCiz(); el('govde').scrollTop = 0; }));
  } else if (g.sekme === 'dallar') {
    const suz = (v.dallar || []).filter(x => !q || arama(`${x.ad} ${x.konu} ${x.kopya}`).includes(q));
    const dilim = sayfaDilimi(suz, g.sayfa.dal, 12);
    g.sayfa.dal = dilim.sayfa;
    const kopyaDilim = sayfaDilimi(v.kopyalar || [], g.sayfa.kopya, 8);
    g.sayfa.kopya = kopyaDilim.sayfa;
    icerik = h('div', { class: 'liste' },
      h('section', { class: 'bolum' }, h('h2', {}, 'Dallar'), h('div', { class: 'alan' }, araGirdi),
        dilim.ogeler.length ? h('div', { class: 'liste' }, dilim.ogeler.map(x => h('div', { class: 'is' },
          h('div', {},
            h('div', { class: 'alan' }, h('strong', {}, ham(x.ad)),
              x.aktif ? h('span', { class: 'git-rozet aktif' }, 'Aktif') : null,
              x.ana ? h('span', { class: 'git-rozet' }, 'Ana dal') : null,
              x.birlesmis ? h('span', { class: 'git-rozet birlesmis' }, 'Birleşmiş') : null,
              (x.onde || x.geride) ? h('span', { class: 'git-rozet' }, `↑${x.onde} ↓${x.geride}`) : null),
            h('span', { class: 'soluk' }, ham([x.tarih, x.konu, x.kopya ? 'kopya: ' + x.kopya : ''].filter(Boolean).join(' · ')))),
          x.birlesmis && !x.aktif && !x.ana && !x.kopya ? h('button', { type: 'button', class: 'dugme kucuk-dugme tehlike', onclick: dene(async () => {
            if (!(await onayla(`${x.ad} birleşmiş dalı silinsin mi? (--force kullanılmaz)`))) return;
            g.v = await iste('git_analiz_dal_sil', { yol: d.yol, dal: x.ad });
            tost(cevir(`Dal silindi: ${x.ad}`));
            gitAnalizCiz();
          }) }, 'Sil') : null)))
          : h('p', { class: 'soluk' }, 'Eşleşme yok.'),
        sayfalamaCubugu(dilim, s => { g.sayfa.dal = s; gitAnalizCiz(); })),
      h('div', { class: 'git-grid-2' },
        h('section', { class: 'bolum' }, h('h2', {}, 'Çalışma kopyaları'),
          kopyaDilim.ogeler.length ? h('div', { class: 'liste' }, kopyaDilim.ogeler.map(k => h('div', { class: 'is' },
            h('div', {}, h('strong', {}, ham(k.dal || '—')), h('span', { class: 'soluk', title: k.yol }, ham(k.yol))),
            k.ana ? h('span', { class: 'git-rozet aktif' }, 'Ana') : null))) : h('p', { class: 'soluk' }, 'Kopya yok.'),
          sayfalamaCubugu(kopyaDilim, s => { g.sayfa.kopya = s; gitAnalizCiz(); })),
        h('section', { class: 'bolum' }, h('h2', {}, 'Stash listesi'),
          (v.stashler || []).length ? h('div', { class: 'liste' }, v.stashler.map(st => h('div', { class: 'is' },
            h('div', {}, h('strong', {}, ham(st.ref)), h('span', { class: 'soluk' }, ham(`${st.zaman} · ${st.mesaj}`))))))
            : h('p', { class: 'soluk' }, 'Stash yok.'))));
  } else if (g.sekme === 'sicak') {
    const suz = (v.sicak_dosyalar || []).filter(x => !q || arama(x.dosya).includes(q));
    const dilim = sayfaDilimi(suz, g.sayfa.dosya, 12);
    g.sayfa.dosya = dilim.sayfa;
    const maxDosya = Math.max(1, ...(v.sicak_dosyalar || []).map(x => x.sayi));
    icerik = h('div', { class: 'git-grid-2' },
      h('section', { class: 'bolum' }, h('h2', {}, 'En çok değişen dosyalar'), h('div', { class: 'alan' }, araGirdi),
        dilim.ogeler.length ? h('div', { class: 'liste' }, dilim.ogeler.map(x => h('div', { class: 'git-sicak-satir' },
          h('div', { class: 'git-sicak-ad' }, h('code', { title: x.dosya }, ham(x.dosya)), gitDosyaDugmesi(g, x.dosya)),
          h('strong', {}, `${x.sayi}×`),
          h('progress', { value: x.sayi, max: maxDosya, 'aria-label': x.dosya }),
          h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => mesajaYaz(`\`${x.dosya}\` son dönemde ${x.sayi} kez değişti. Karmaşıklık, borç veya bölünmesi gereken parçalar açısından incele.`) }, 'İncele'))))
          : h('p', { class: 'soluk' }, 'Eşleşme yok.'),
        sayfalamaCubugu(dilim, s => { g.sayfa.dosya = s; gitAnalizCiz(); })),
      h('section', { class: 'bolum' }, h('h2', {}, 'Katkıda bulunanlar'),
        (v.yazarlar || []).length ? h('div', { class: 'liste' }, v.yazarlar.map(y => h('div', { class: 'pay' },
          ham(y.yazar), h('strong', {}, `${say(y.sayi)} (%${y.oran})`), h('progress', { value: y.oran, max: 100, 'aria-label': y.yazar }))))
          : h('p', { class: 'soluk' }, 'Kayıt yok.')));
  } else {
    const suz = (v.degisenler || []).filter(x => !q || arama(`${x.dosya} ${x.etiket}`).includes(q));
    const dilim = sayfaDilimi(suz, g.sayfa.degisen, 15);
    g.sayfa.degisen = dilim.sayfa;
    g.dosyaFark ||= Object.create(null);
    icerik = h('section', { class: 'bolum' },
      h('div', { class: 'alan' }, araGirdi,
        (v.degisenler || []).length ? h('button', { type: 'button', class: 'dugme', onclick: () => mesajaYaz('Bu projedeki bekleyen değişiklikleri incele ve uygun commit mesajı öner.') }, 'Commit mesajı öner') : null),
      dilim.ogeler.length ? h('div', { class: 'liste' }, dilim.ogeler.map(x => {
        const acik = g.acikDosya === x.dosya, f = g.dosyaFark[x.dosya];
        const dosyaTikla = dene(async () => {
          g.acikDosya = acik ? null : x.dosya;
          gitAnalizCiz();
          if (!acik && !g.dosyaFark[x.dosya]) {
            const onbellek = g.dosyaFark;
            try {
              onbellek[x.dosya] = await iste('git_analiz_dosya_fark', { yol: d.yol, dosya: x.dosya });
            } catch (hata) {
              onbellek[x.dosya] = { fark: hata.message };
            }
            if (onbellek !== g.dosyaFark) return;
            if (d.ekran === 'git-analiz' && d.ga === g) gitAnalizCiz();
          }
        });
        return h('div', { class: 'is' },
          h('div', {},
            h('button', { type: 'button', class: 'git-dosya-btn', 'aria-expanded': String(acik), onclick: dosyaTikla },
              h('div', {}, h('strong', {}, ham(x.dosya)), h('span', { class: 'soluk' }, x.hazir ? 'Hazır (staged)' : 'Çalışma ağacı')),
              h('span', { class: 'git-rozet ' + (x.durum === 'U' ? 'hata' : x.durum === '?' ? 'uyari' : x.hazir ? 'birlesmis' : 'aktif') }, x.etiket)),
            acik ? (!f ? h('p', { class: 'soluk kucuk' }, 'Okunuyor…')
              : f.fark ? gitFarkCiz(f)
                : h('p', { class: 'soluk kucuk' }, 'Fark yok.')) : null,
            acik && x.durum !== '?' ? gitDosyaDugmesi(g, x.dosya) : null));
      }))
        : h('p', { class: 'soluk' }, q ? 'Eşleşme yok.' : 'Çalışma ağacı temiz.'),
      sayfalamaCubugu(dilim, s => { g.sayfa.degisen = s; gitAnalizCiz(); }));
  }

  kutu.replaceChildren(ustBar, metrikler, grafikKart || '', sekmeler, icerik);
  if (odakta) { araGirdi.focus({ preventScroll: true }); if (imlec) araGirdi.setSelectionRange?.(...imlec); }
}

// --- VS Code tarzı çok şeritli Git commit/dal/birleşme grafiği ---
const GIT_GRAF_RENKLER = ['#3b82f6', '#f97316', '#10b981', '#a855f7', '#ec4899', '#06b6d4', '#eab308'];
function gitGrafHesapla(commitler) {
  const sutunlar = [];  // her şerit: { hash, renk } | null
  let renkSayac = 0;
  const yeniRenk = () => GIT_GRAF_RENKLER[renkSayac++ % GIT_GRAF_RENKLER.length];
  const bosSlot = () => { const i = sutunlar.findIndex(x => !x); return i >= 0 ? i : sutunlar.length; };
  const satirlar = [];
  for (let i = 0; i < commitler.length; i++) {
    const c = commitler[i];
    const eslesen = [];
    for (let k = 0; k < sutunlar.length; k++) if (sutunlar[k]?.hash === c.hash) eslesen.push(k);
    let col;
    if (eslesen.length) col = eslesen[0];
    else { col = bosSlot(); sutunlar[col] = { hash: c.hash, renk: yeniRenk() }; }
    const renk = sutunlar[col].renk;
    // Üst yarıdan gelen dikey şeritler (bu satır başlamadan önce aktif olanlar)
    const giris = [];
    const gelen = [];
    for (let k = 0; k < sutunlar.length; k++) {
      if (!sutunlar[k]) continue;
      if (eslesen.includes(k) && k !== col) {
        gelen.push({ kaynak: k, hedef: col, renk: sutunlar[k].renk });
        sutunlar[k] = null;
      } else if (k === col && eslesen.length) {
        giris.push({ s: k, renk: sutunlar[k].renk });
      } else if (k !== col) {
        giris.push({ s: k, renk: sutunlar[k].renk });
      }
    }
    const ebeveynler = Array.isArray(c.ebeveynler) ? c.ebeveynler : [];
    const giden = [];
    if (!ebeveynler.length) {
      sutunlar[col] = null;
    } else {
      const p0 = ebeveynler[0];
      const p0Var = sutunlar.findIndex((x, k) => k !== col && x?.hash === p0);
      if (p0Var >= 0) {
        giden.push({ kaynak: col, hedef: p0Var, renk });
        sutunlar[col] = null;
      } else {
        sutunlar[col] = { hash: p0, renk };
      }
      for (let m = 1; m < ebeveynler.length; m++) {
        const pm = ebeveynler[m];
        const pmVar = sutunlar.findIndex(x => x?.hash === pm);
        if (pmVar >= 0) {
          giden.push({ kaynak: col, hedef: pmVar, renk: sutunlar[pmVar].renk });
        } else {
          const ySlot = bosSlot();
          const yRenk = yeniRenk();
          sutunlar[ySlot] = { hash: pm, renk: yRenk };
          giden.push({ kaynak: col, hedef: ySlot, renk: yRenk });
        }
      }
    }
    while (sutunlar.length && !sutunlar[sutunlar.length - 1]) sutunlar.pop();
    const cikis = [];
    const gidenHedefler = new Set(giden.map(x => x.hedef));
    for (let k = 0; k < sutunlar.length; k++) {
      if (sutunlar[k] && !(gidenHedefler.has(k) && k !== col && !giris.some(g => g.s === k))) {
        cikis.push({ s: k, renk: sutunlar[k].renk });
      }
    }
    const genislik = Math.max(col + 1, sutunlar.length, ...giris.map(x => x.s + 1), ...gelen.map(x => x.kaynak + 1), ...giden.map(x => x.hedef + 1));
    satirlar.push({ col, renk, giris, gelen, cikis, giden, genislik });
  }
  return { satirlar };
}
function gitGrafEslesmeleri(commitler, sorgu, birlesme) {
  const kelimeler = arama(sorgu).trim().split(/\s+/).filter(Boolean);
  const sonuc = [];
  commitler.forEach((c, i) => {
    if (birlesme && !c.birlestirme) return;
    const bilgi = arama([c.hash, c.kisa, c.konu, c.yazar, ...(c.dallar || [])].join(' '));
    if (kelimeler.every(k => bilgi.includes(k))) sonuc.push(i);
  });
  return sonuc;
}

function gitDalGrafigi(commitler, ayrinti) {
  if (!commitler.length) return h('p', { class: 'soluk' }, 'Commit bulunamadı.');
  const { satirlar } = gitGrafHesapla(commitler);
  // Dikey çizim: her commit bir satır (y), her şerit bir sütun (x). Noktalar ve çizgiler aynı boyda, aralar sıkı.
  const adim = 26, serit = 20, y = i => 16 + i * adim, x = k => 16 + k * serit;
  const metinX = x(Math.max(...satirlar.map(r => r.genislik)) - 1) + 18;
  const genislik = metinX + 440;
  const yukseklik = y(commitler.length - 1) + 16;
  const sekil = (ad, nitelikler) => {
    const e = document.createElementNS('http://www.w3.org/2000/svg', ad);
    for (const [k, v] of Object.entries(nitelikler)) e.setAttribute(k, String(v));
    return e;
  };
  const svg = sekil('svg', { class: 'dal-cizim', width: genislik, height: yukseklik,
    viewBox: `0 0 ${genislik} ${yukseklik}`, role: 'group', 'aria-label': cevir('Dal grafiği') });
  const ipucu = h('div', { class: 'dal-ipucu', hidden: true, role: 'tooltip' });
  const gizle = () => { ipucu.hidden = true; };
  const kaydir = h('div', { class: 'dal-kaydir', onscroll: gizle }, svg);
  const kutu = h('section', { class: 'dal-kutu' }, kaydir, ipucu);
  // Bir şeritteki düz bölümleri birleştir, dallanma yerlerinde eğri çiz.
  const yollar = new Map();
  function bagla(a, b, bas, son, renk) {
    const orta = (a + b) / 2;
    const parca = bas === son ? `V${b}` : `C${x(bas)} ${orta} ${x(son)} ${orta} ${x(son)} ${b}`;
    yollar.set(renk, (yollar.get(renk) || '') + `M${x(bas)} ${a}${parca}`);
  }
  satirlar.forEach((r, i) => {
    const ust = y(i) - adim / 2, alt = y(i) + adim / 2;
    for (const g of r.giris) bagla(ust, y(i), g.s, g.s, g.renk);
    for (const g of r.cikis) bagla(y(i), alt, g.s, g.s, g.renk);
    for (const g of r.gelen) bagla(ust, y(i), g.kaynak, g.hedef, g.renk);
    for (const g of r.giden) bagla(y(i), alt, g.kaynak, g.hedef, g.renk);
  });
  for (const [renk, yol] of yollar) svg.append(sekil('path', { d: yol, stroke: renk, 'stroke-width': 2.5, fill: 'none' }));
  const ipuclari = [];
  const noktalar = commitler.map((c, i) => {
    const r = satirlar[i], dallar = c.dallar || [];
    const bas = dallar.some(ad => /^HEAD(?: |$)/.test(ad));
    const bilgi = [c.yazar, c.tarih, c.kisa, c.birlestirme && cevir('Birleştirme')].filter(Boolean).join(' · ');
    const fark = `+${c.eklenen || 0}  −${c.silinen || 0}`;
    const etiket = sekil('text', { class: 'dal-etiket', x: metinX, y: y(i), 'dominant-baseline': 'central', 'aria-hidden': 'true' });
    const konu = c.konu || c.kisa || '';
    etiket.textContent = konu.length > 64 ? konu.slice(0, 63) + '…' : konu;
    svg.append(etiket);
    const nokta = sekil('g', { class: 'dal-nokta', transform: `translate(${x(r.col)} ${y(i)})`,
      tabindex: i ? -1 : 0, role: 'button', 'aria-label': [c.konu, bilgi, ...dallar, fark].join(' · ') });
    nokta.append(sekil('circle', { r: 12, fill: 'transparent', stroke: 'none' }),
      sekil('circle', { class: 'dal-hale', r: 10, fill: r.renk, opacity: bas ? .32 : 0, stroke: 'none' }),
      sekil('circle', { r: bas || c.birlestirme ? 6.5 : 5, fill: c.birlestirme ? 'var(--zemin-ust)' : r.renk,
        stroke: c.birlestirme ? r.renk : 'var(--zemin-ust)', 'stroke-width': 2.5 }));
    function goster() {
      ipucu.replaceChildren(h('strong', {}, ham(c.konu)), h('small', {}, ham(bilgi)),
        h('small', {}, ham([...dallar, fark].join(' · '))));
      ipucu.hidden = false;
      const sinir = kutu.getBoundingClientRect(), yer = nokta.getBoundingClientRect();
      // İpucu noktanın sağında, çerçevenin içinde kalır.
      ipucu.style.left = Math.max(6, Math.min(sinir.width - ipucu.offsetWidth - 8, yer.right - sinir.left + 8)) + 'px';
      ipucu.style.top = Math.max(6, Math.min(sinir.height - ipucu.offsetHeight - 6,
        yer.top + yer.height / 2 - sinir.top - ipucu.offsetHeight / 2)) + 'px';
    }
    ipuclari.push(goster);
    nokta.addEventListener('click', () => ayrinti(c, i));
    for (const olay of ['mouseenter', 'focus']) nokta.addEventListener(olay, goster);
    for (const olay of ['mouseleave', 'blur']) nokta.addEventListener(olay, gizle);
    nokta.addEventListener('keydown', e => {
      if (e.key === 'Escape') { hareket++; return gizle(); }  // bekleyen çizim ipucunu yeniden açmasın
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); return ayrinti(c, i); }
      const hedef = { ArrowUp: i - 1, ArrowDown: i + 1, Home: 0, End: commitler.length - 1 }[e.key];
      if (!noktalar[hedef]) return;
      e.preventDefault();
      odakla(hedef);
    });
    return nokta;
  });
  svg.append(...noktalar);

  let odak = 0, eslesen = [], sira = -1, hareket = 0;
  const durum = h('span', { class: 'soluk kucuk', role: 'status' });
  function odakla(hedef, ara = false) {
    noktalar[odak].setAttribute('tabindex', '-1');
    odak = hedef;
    const yeni = noktalar[hedef];
    yeni.setAttribute('tabindex', '0');
    if (!ara) yeni.focus({ preventScroll: true });
    yeni.scrollIntoView({ block: ara ? 'center' : 'nearest', inline: 'nearest', behavior: 'instant' });
    const no = ++hareket;
    requestAnimationFrame(() => {
      if (hareket === no && (ara || document.activeElement === yeni)) ipuclari[hedef]();
    });
  }
  function git(adim) {
    if (!eslesen.length) return;
    sira = (sira + adim + eslesen.length) % eslesen.length;
    durum.textContent = (sira + 1) + ' / ' + eslesen.length;
    odakla(eslesen[sira], true);
  }
  const onceki = h('button', { type: 'button', class: 'dugme kucuk-dugme', 'aria-label': 'Önceki eşleşme', disabled: true, onclick: () => git(-1) }, '←');
  const sonraki = h('button', { type: 'button', class: 'dugme kucuk-dugme', 'aria-label': 'Sonraki eşleşme', disabled: true, onclick: () => git(1) }, '→');
  const birlesme = h('input', { type: 'checkbox', onchange: bul });
  const aramaAlani = h('input', { type: 'search', class: 'girdi', 'aria-label': 'Grafikte ara',
    placeholder: 'Başlık, yazar, dal veya commit kimliği', oninput: bul,
    onkeydown: e => {
      if (e.key === 'Enter' && !e.isComposing && eslesen.length) {
        e.preventDefault();
        if (e.ctrlKey || e.metaKey) return ayrinti(commitler[eslesen[sira]], eslesen[sira]);
        git(e.shiftKey ? -1 : 1);
      }
    } });
  function bul() {
    hareket++;
    gizle();
    const etkin = aramaAlani.value.trim() || birlesme.checked;
    eslesen = etkin ? gitGrafEslesmeleri(commitler, aramaAlani.value, birlesme.checked) : [];
    const bulunan = new Set(eslesen);
    noktalar.forEach((n, i) => n.classList.toggle('eslesen-nokta', bulunan.has(i)));
    sira = -1;
    onceki.disabled = sonraki.disabled = eslesen.length < 2;
    if (eslesen.length) git(1);
    else durum.textContent = etkin ? cevir('Eşleşme yok.') : '';
  }
  const araclar = h('div', { class: 'alan dal-arama' }, aramaAlani,
    h('label', {}, birlesme, 'Birleşmeler'), durum, onceki, sonraki);
  return h('div', { class: 'dal-panel' }, araclar, kutu);

}

const boyutMetni = b => b >= 1073741824 ? `${(b / 1073741824).toFixed(2)} GB` : b >= 1048576 ? `${Math.round(b / 1048576)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`;
const MALIYET = { dusuk: 'kolayca yeniden oluşur', orta: 'yeniden derlenmesi biraz sürer', yuksek: 'yeniden indirilmesi ya da derlenmesi uzun sürer' };
function temizlikCiz(v) {
  const t = d.tm?.yol === v.yol ? d.tm : null;
  const ara = h('button', { type: 'button', class: 'dugme', onclick: dene(async () => {
    const is = d.tm = { yol: v.yol, adaylar: [], secili: new Set(), araniyor: true }; projeCiz();
    try { const y = await iste('temizlik_tara', { yol: v.yol }); Object.assign(is, y, { araniyor: false }); }
    finally { is.araniyor = false; if (d.ekran === 'proje-ekrani' && d.pe) projeCiz(); }
  }) }, t && !t.araniyor ? 'Yeniden tara' : 'Tara');
  const ic = [h('p', { class: 'soluk kucuk' }, 'Yeniden indirilebilen ya da derlenebilen klasörleri arar. Seçtiklerin çöpe taşınır, kalıcı silinmez.')];
  if (!t) return [...ic, h('div', {}, ara)];
  if (t.araniyor) ic.push(h('div', { class: 'alan' }, h('span', { class: 'soluk calisiyor', role: 'status' }, `Aranıyor… ${t.adaylar.length} klasör bulundu`),
    h('button', { type: 'button', class: 'dugme', onclick: dene(() => iste('temizlik_durdur')) }, 'Durdur')));
  const ad = y => y.slice(v.yol.length + 1) || y;
  const secili = t.adaylar.filter(a => t.secili.has(a.yol));
  if (t.adaylar.length) {
    const tDilim = sayfaDilimi(t.adaylar, t.sayfa, 10);
    t.sayfa = tDilim.sayfa;
    ic.push(h('div', { class: 'liste' }, tDilim.ogeler.map(a => h('label', { class: 'is' },
      h('input', { type: 'checkbox', checked: t.secili.has(a.yol), disabled: !!a.engel || t.araniyor, onchange: e => { if (e.target.checked) t.secili.add(a.yol); else t.secili.delete(a.yol); projeCiz(); } }),
      h('div', {}, h('strong', {}, `${ad(a.yol)} · ${boyutMetni(a.boyut)}`), h('span', { class: a.engel || a.neden ? 'sorun' : 'soluk' }, a.engel ? 'Korunuyor: ' + a.engel : a.neden ? 'Taşınamadı: ' + a.neden : MALIYET[a.maliyet]))))),
      sayfalamaCubugu(tDilim, s => { t.sayfa = s; projeCiz(); }));
  }
  if (t.araniyor) return ic;
  if (!t.adaylar.length) ic.push(h('p', { class: 'soluk' }, 'Temizlenecek klasör bulunamadı.'));
  if (t.durduruldu) ic.push(h('p', { class: 'soluk' }, 'Tarama durduruldu, liste eksik olabilir.'));
  if (t.ozet) ic.push(h('p', { role: 'status' }, t.ozet));
  const tasi = yollar => dene(async () => {
    const y = await iste('temizlik_yap', { yollar });
    const kalan = new Map(y.sonuclar.filter(s => !s.basarili).map(s => [s.yol, s]));
    t.adaylar = t.adaylar.filter(a => !yollar.includes(a.yol) || kalan.has(a.yol)).map(a => ({ ...a, neden: kalan.get(a.yol)?.neden }));
    t.secili = new Set(kalan.keys()); t.ozet = `${boyutMetni(y.tasinan)} çöpe taşındı. Diskte yer açmak için terminalde “bakim sistem cop” çalıştır.`; projeCiz();
  });
  const basarisiz = t.adaylar.filter(a => a.neden).map(a => a.yol);
  ic.push(h('div', { class: 'alan' }, t.adaylar.length ? h('button', { type: 'button', class: 'dugme', disabled: !secili.length, onclick: tasi(secili.map(a => a.yol)) },
    secili.length ? `${secili.length} klasörü çöpe taşı (${boyutMetni(secili.reduce((n, a) => n + a.boyut, 0))})` : 'Seçilenleri çöpe taşı') : null,
    basarisiz.length ? h('button', { type: 'button', class: 'dugme', onclick: tasi(basarisiz) }, 'Yalnızca taşınamayanları yeniden dene') : null, ara));
  if (t.korunan?.length) ic.push(h('details', {}, h('summary', {}, 'Dokunulmayan klasörler'), h('ul', { class: 'sade' }, t.korunan.map(k => h('li', {}, `${k.klasor}: ${k.neden}`)))));
  return ic;
}

// --- Terminal araçlarının pencere karşılıkları (pencere/araclar_ek.py) ---
// Bakım Merkezi: eylem önce soruları yanıtsız çalışır, hiçbir şeyi değiştirmez; seçtiklerinle yeniden çalışır.
const BAKIM_EYLEM = { durum: 'Durum', temizle: 'Temizle', path: 'PATH girişleri', baslangic: 'Başlangıç programları', cop: 'Çöpü boşalt' };
const bakimCiz = () => { if (d.ayarAcik || d.ekran === 'ayarlar') ayarYenile(); };
async function bakimCalistir(arac, eylem, yanitlar = []) {
  const b = d.bakim;
  b.sonuc = { arac, eylem, calisiyor: true, secim: {} }; bakimCiz();
  try {
    const y = await iste('bakim_calistir', { arac, eylem, yanitlar });
    b.sonuc = { ...y, uygulandi: yanitlar.length > 0, secim: {} };
  } catch (e) { b.sonuc = null; throw e; } finally { bakimCiz(); }
}
function bakimSonucu(b) {
  const s = b.sonuc;
  if (!s) return null;
  const arac = b.liste.araclar.find(a => a.ad === s.arac);
  const baslik = h('strong', {}, ham(arac?.baslik || s.arac), ' · ', BAKIM_EYLEM[s.eylem] || ham(s.eylem));
  if (s.calisiyor) return h('div', { class: 'sonuc' }, baslik, h('div', { class: 'alan' }, h('span', { class: 'soluk calisiyor', role: 'status' }, 'Çalışıyor…'),
    h('button', { type: 'button', class: 'dugme', onclick: dene(() => iste('bakim_durdur')) }, 'Durdur')));
  const sorular = s.sorular.filter(q => !q.yanitlandi && (q.tur !== 'sec' || q.ogeler.length));
  const soruKutusu = sorular.map((q, i) => {
    const sec = s.secim[i] ||= new Set();
    if (q.tur === 'onay') return h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: sec.has(true), onchange: e => { if (e.target.checked) sec.add(true); else sec.delete(true); } }), ham(q.soru));
    return h('fieldset', { class: 'bakim-soru' }, h('legend', {}, ham(q.soru)),
      h('div', { class: 'liste' }, q.ogeler.map(o => h('label', { class: 'is' },
        h('input', { type: 'checkbox', checked: sec.has(o), onchange: e => { if (e.target.checked) sec.add(o); else sec.delete(o); } }), h('code', {}, ham(o))))),
      q.ogeler.length > 1 ? h('div', { class: 'alan' },
        h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => { q.ogeler.forEach(o => sec.add(o)); bakimCiz(); } }, 'Hepsini seç'),
        h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => { sec.clear(); bakimCiz(); } }, 'Seçimi kaldır')) : null);
  });
  const uygula = h('button', { type: 'button', class: 'dugme ana', onclick: dene(async () => {
    const yanitlar = sorular.map((q, i) => ({ soru: q.soru, yanit: q.tur === 'onay' ? s.secim[i].has(true) : q.ogeler.filter(o => s.secim[i].has(o)) }))
      .filter(y => y.yanit === true || (Array.isArray(y.yanit) && y.yanit.length));
    if (!yanitlar.length) return uyar('Önce uygulanacakları seç.');
    if (!(await onayla('Seçtiklerin uygulansın mı? Çöpe taşınanlar geri alınabilir, kalıcı silinenler geri gelmez.'))) return;
    await bakimCalistir(s.arac, s.eylem, yanitlar);
  }) }, 'Seçtiklerimi uygula');
  return h('div', { class: 'sonuc' }, baslik,
    s.durduruldu ? h('p', { class: 'sorun kucuk' }, 'Durduruldu, çıktı eksik olabilir.') : s.kod ? h('p', { class: 'sorun kucuk' }, 'Hatayla bitti.') : s.uygulandi ? h('p', { class: 'kucuk', role: 'status' }, 'Uygulandı.') : null,
    s.cikti ? h('pre', { class: 'sar bakim-cikti' }, ham(s.cikti)) : null,
    soruKutusu.length ? [h('p', { class: 'soluk kucuk' }, 'Seçmeden hiçbir şey değişmez.'), soruKutusu, h('div', { class: 'alan' }, uygula,
      h('button', { type: 'button', class: 'dugme', onclick: () => { b.sonuc = null; bakimCiz(); } }, 'Vazgeç'))] : null);
}
function bakimBolumu() {
  const b = d.bakim ||= {};
  const ic = [h('p', { class: 'soluk kucuk' }, 'Önbellekleri, birleşmiş dalları, eski devir kartlarını ve Windows klasörlerini temizler. Her araç önce tarar; sen seçmeden hiçbir şey silinmez.')];
  if (!b.liste) {
    ic.push(h('div', {}, h('button', { type: 'button', class: 'dugme', disabled: !!b.yukleniyor, onclick: dene(async () => {
      b.yukleniyor = true; bakimCiz();
      try { b.liste = await iste('bakim_liste'); } finally { b.yukleniyor = false; bakimCiz(); }
    }) }, b.yukleniyor ? 'Yükleniyor…' : 'Bakım araçlarını göster')));
  } else {
    const calisiyor = !!b.sonuc?.calisiyor;
    ic.push(h('div', { class: 'liste' }, b.liste.araclar.filter(a => !a.kapali).map(a => {
      const pencerede = a.eylemler.filter(e => e.pencerede), terminalde = a.eylemler.filter(e => !e.pencerede);
      return h('div', { class: 'is bakim-arac' }, h('div', {}, h('strong', {}, ham(a.baslik)),
        h('span', { class: a.engel ? 'sorun' : 'soluk' }, a.engel ? cevir('Kullanılamaz: ') + a.engel : ham(a.aciklama.replace(/\s*\([^)]*--[^)]*\)/g, ''))),
        terminalde.length ? h('small', { class: 'soluk' }, cevir('Terminalde: '), terminalde.map(e => h('code', {}, ham(`bakim ${a.ad} ${e.ad}`)))) : null),
        h('div', { class: 'bakim-eylemler' }, pencerede.map(e => h('button', { type: 'button', class: 'dugme kucuk-dugme', title: e.aciklama, disabled: !!a.engel || calisiyor,
          'aria-pressed': String(b.sonuc?.arac === a.ad && b.sonuc?.eylem === e.ad), onclick: dene(() => bakimCalistir(a.ad, e.ad)) }, BAKIM_EYLEM[e.ad] || ham(e.ad)))));
    })), bakimSonucu(b));
    if (b.liste.hatalar.length) ic.push(h('details', {}, h('summary', {}, 'Yüklenemeyen eklentiler'), h('ul', { class: 'sade' }, b.liste.hatalar.map(x => h('li', {}, ham(x))))));
    ic.push(h('p', { class: 'soluk kucuk' }, 'Kendi bakım aracını eklemek için terminalde ', h('code', {}, 'bakim yeni AD'), '.'));
  }
  return h('section', { class: 'bolum', 'data-grup': 'Sistem' }, h('h2', {}, 'Bakım'), ic);
}

// Sürüm ve kurulum (kur.py durum / gerial)
function guncellemeKutusu() {
  const g = d.guncelleme ||= {};
  const denetle = async () => {
    g.islem = 'GitHub kontrol ediliyor…'; g.hata = ''; g.bilgi = null; g.dosya = '';
    ayarYenile();
    try { g.bilgi = await iste('surum_kontrol'); }
    catch (e) { g.hata = e.message; }
    finally { g.islem = ''; ayarYenile(); }
  };
  const b = g.bilgi;
  const uygula = async () => {
    if (b.yerinde && !await onayla('Araçlar v' + b.son + ' yüklensin mi? Mevcut sürüm yedeklenecek. Sonrasında uygulamayı yeniden aç.', { onay: 'Güncelle' })) return;
    g.islem = b.yerinde ? 'İndiriliyor, doğrulanıyor ve yükleniyor…' : 'ZIP indiriliyor ve doğrulanıyor…';
    g.hata = ''; ayarYenile();
    try {
      const sonuc = await iste('surum_guncelle', { surum: b.son });
      if (sonuc.dosya) g.dosya = sonuc.dosya;
      else { g.yuklendi = sonuc.surum; d.kurulum = null; }
    } catch (e) { g.hata = e.message; }
    finally { g.islem = ''; ayarYenile(); }
  };
  const metin = g.yuklendi ? 'Araçlar v' + g.yuklendi + ' yüklendi. Yeni sürümü kullanmak için Araçlar’ı yeniden aç.' :
    g.islem || g.hata || (g.dosya ? 'ZIP doğrulandı ve kaydedildi.' : !b ? 'Son kararlı sürüm GitHub’dan kontrol edilir.' :
      b.yeni ? 'Yeni sürüm var · v' + b.son : 'Araçlar güncel.');
  return h('div', { class: 'ayar-liste' }, h('div', { class: 'ayar-satir dikey' },
    h('strong', {}, 'Güncellemeler'),
    h('span', { role: 'status', class: g.hata ? 'sorun' : 'soluk' }, metin),
    g.dosya && h('code', { style: 'overflow-wrap:anywhere' }, ham(g.dosya)),
    b && !b.yerinde && !g.dosya && h('small', { class: 'soluk' }, 'Bu kopyayı değiştirmeden ZIP’i İndirilenler klasörüne alabilirsin.'),
    !g.yuklendi && h('div', { class: 'alan' },
      h('button', { type: 'button', class: 'dugme', disabled: !!g.islem, onclick: denetle }, 'Güncellemeleri denetle'),
      b && (b.yeni || !b.yerinde) && !g.dosya && h('button', { type: 'button', class: 'dugme ana', disabled: !!g.islem, onclick: uygula },
        b.yerinde ? 'İndir ve güncelle' : 'ZIP indir'))));
}

function kurulumBolumu() {
  const k = d.kurulum;
  if (!k && !d.kurulumYukleniyor) {
    d.kurulumYukleniyor = true;
    iste('kurulum_bilgisi').then(y => { d.kurulum = y; }).catch(() => { d.kurulum = { hata: cevir('Kurulum bilgisi okunamadı.') }; })
      .finally(() => { d.kurulumYukleniyor = false; ayarYenile(); });
  }
  const satir = (ad, deger, sorun = false) => h('div', { class: 'ayar-satir' }, h('span', {}, ad), h('span', { class: sorun ? 'sorun' : 'soluk' }, deger));
  const ic = [];
  if (!k) ic.push(iskelet(['kisa'], ['orta']));
  else {
    ic.push(guncellemeKutusu());
    if (k.yeni_surum) ic.push(h('p', { class: 'sorun kucuk' }, ham(k.yeni_surum)));
    if (k.surum) ic.push(h('div', { class: 'ayar-liste' },
      satir('Sürüm', ham('v' + k.surum)),
      satir('Çalıştığı yer', ham(k.kok + (k.depodan ? cevir(' (depodan)') : ''))),
      k.klasor ? satir('Kurulum klasörü', k.kurulu ? ham(k.klasor) : cevir('Kurulu değil'), !k.kurulu && !k.depodan) : null,
      k.kurulu && (k.satirlar || []).length ? satir('Komutlar', ham(k.satirlar.map(x => `${x.ad} ${x.durum ? '✓' : '✗'}`).join(' · ')), k.kurulu && k.satirlar.some(x => !x.durum)) : null,
      k.lazygit ? (/bulunamad/.test(k.lazygit) ? h('div', { class: 'ayar-satir dikey' }, h('span', {}, 'lazygit'), h('span', { class: 'soluk kucuk' }, ham(k.lazygit)))
        : satir('lazygit', ham(k.lazygit))) : null));
    if (k.hata) ic.push(h('p', { class: 'sorun kucuk' }, ham(k.hata)));
  }
  ic.push(h('div', { class: 'alan' },
    h('button', { type: 'button', class: 'dugme', onclick: rehberAc }, 'Kullanım kılavuzu'),
    h('button', { type: 'button', class: 'dugme', disabled: !k?.onceki || !!d.guncelleme?.islem, title: k?.onceki ? null : cevir('Önceki sürüm yedeği yok'), onclick: dene(async () => {
      if (!(await onayla('Bir önceki çalışan sürüme dönülsün mü? Sohbetler ve ayarlar kalır. Ardından Araçlar\'ı kapatıp yeniden aç.'))) return;
      const y = await iste('kurulum_gerial'); d.kurulum = null; d.guncelleme = null; tost(y.metin || cevir('Önceki sürüme dönüldü. Araçlar\'ı yeniden aç.')); ayarYenile();
    }) }, 'Önceki sürüme dön')),
    h('p', { class: 'soluk kucuk' }, 'Terminalden güncellemek için ', h('code', {}, 'araclar guncelle'), ', kaldırmak için ', h('code', {}, 'python kur.py kaldir'), ' kullan.'));
  return h('section', { class: 'bolum', 'data-grup': 'Sistem' }, h('h2', {}, 'Sürüm ve kurulum'), ic);
}

// Kullanım kılavuzu (REHBER.md)
const rehberAc = dene(async () => {
  taslakSakla(); ayarlarKapat(); document.body.classList.remove('yan-acik');
  d.ekran = 'rehber'; ciz(); el('govde').scrollTop = 0;
  if (!d.rehber) { d.rehber = (await iste('rehber')).metin; if (d.ekran === 'rehber') ciz(); }
});
function rehberCiz() {
  el('baslik').textContent = cevir('Kullanım kılavuzu'); el('alt').textContent = 'REHBER.md';
  const kutu = el('icerik');
  if (!d.rehber) return kutu.replaceChildren(iskelet(['kisa', 4], ['uzun'], ['orta']));
  const govde = bicimle(d.rehber);
  // Kılavuzun metni çevrilmez; bicimle metni zaten ham ekler.
  const seviye = ['h1', 'h2', 'h3', 'h4'].find(t => (govde.querySelectorAll?.(t) || []).length > 2);
  const basliklar = seviye ? [...govde.querySelectorAll(seviye)] : [];
  basliklar.forEach((b, i) => { b.id = 'rehber-' + i; });
  kutu.replaceChildren(h('article', { class: 'bolum rehber' },
    basliklar.length > 2 ? h('nav', { class: 'rehber-icindekiler', 'aria-label': 'İçindekiler' }, basliklar.map(b => h('a', { href: '#' + b.id, onclick: e => { e.preventDefault(); b.scrollIntoView({ block: 'start' }); } }, ham(b.textContent)))) : null,
    govde));
}

// Pano: bütün projelerin çalışma kopyaları, klasörde depo arama, gizli projeler
function panoAraclari() {
  const g = d.peGenel || {};
  const ic = [];
  if (g.kopyalar) {
    const dolu = g.kopyalar.filter(p => p.kopyalar.length > 1 || p.kopyalar.some(k => k.uyari || k.kayitsiz));
    ic.push(dolu.length ? h('div', { class: 'liste' }, dolu.map(p => h('div', { class: 'is' }, h('div', {}, h('strong', {}, ham(p.proje)),
      h('ul', { class: 'sade' }, p.kopyalar.map(k => h('li', { class: k.uyari ? 'sorun' : null }, ham(`${k.dal || cevir('dal yok')} · ${k.yol}`),
        k.kullanimda ? cevir(' · kullanılıyor') : '', k.kayitsiz ? cevir(' · commit edilmemiş iş var') : '', k.uyari ? cevir(' · kimse çalışmıyor') : '')))))))
      : h('p', { class: 'soluk' }, 'Ek çalışma kopyası ya da kaydedilmemiş iş yok.'));
  }
  if (g.tara) {
    const t = g.tara;
    const klasor = h('input', { class: 'girdi', 'aria-label': 'Taranacak klasör', placeholder: 'Taranacak klasör, ör. C:\\Users\\ad\\Documents', value: t.klasor || '' });
    const yeni = (t.depolar || []).filter(x => !x.kayitli);
    ic.push(h('div', { class: 'bilgi-alani' }, h('strong', {}, 'Klasördeki depoları bul'), h('span', { class: 'soluk kucuk' }, 'Alt klasörlerdeki Git depolarını arar (3 kat). Eklediğin depolar proje listesine girer.'),
      h('div', { class: 'alan' }, klasor, h('button', { type: 'button', class: 'dugme', onclick: dene(async () => {
        t.klasor = klasor.value.trim(); Object.assign(t, await iste('proje_tara', { klasor: t.klasor })); t.secili = new Set(t.depolar.filter(x => !x.kayitli).map(x => x.yol)); projeCiz();
      }) }, 'Tara')),
      t.depolar ? (t.depolar.length ? h('div', { class: 'liste' }, t.depolar.map(x => h('label', { class: 'is' },
        h('input', { type: 'checkbox', disabled: x.kayitli, checked: x.kayitli || t.secili.has(x.yol), onchange: e => { if (e.target.checked) t.secili.add(x.yol); else t.secili.delete(x.yol); } }),
        h('div', {}, h('strong', {}, ham(x.yol.split(/[\\/]/).pop())), h('span', { class: 'soluk' }, ham(x.yol), x.kayitli ? cevir(' · listede') : '')))))
        : h('p', { class: 'soluk' }, 'Bu klasörde Git deposu bulunamadı.')) : null,
      yeni.length ? h('div', {}, h('button', { type: 'button', class: 'dugme ana', onclick: dene(async () => {
        const secilen = [...t.secili];
        if (!secilen.length) return uyar('Eklenecek depo seç.');
        for (const yol of secilen) d.projeler = (await iste('klasor_ekle', { yol })).projeler;
        Object.assign(t, await iste('proje_tara', { klasor: t.klasor })); t.secili = new Set(); tost(cevir(`${secilen.length} proje eklendi.`)); ciz();
      }) }, 'Seçilenleri projelere ekle')) : null));
  }
  if (g.gizli) {
    ic.push(g.gizli.length ? h('div', { class: 'liste' }, g.gizli.map(x => h('div', { class: 'is' }, h('div', {}, h('strong', {}, ham(x.ad)), h('span', { class: x.var ? 'soluk' : 'sorun' }, ham(x.yol), x.var ? '' : cevir(' · klasör yok'))),
      h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: dene(async () => {
        const y = await iste('proje_gizle', { yol: x.yol, gizle: false }); d.projeler = y.projeler; g.gizli = y.gizli; ciz();
      }) }, 'Listeye geri getir'))))
      : h('p', { class: 'soluk' }, 'Gizlenmiş proje yok.'));
  }
  return ic;
}
const projeGizle = dene(async () => {
  const p = proje();
  if (!p || !(await onayla(`${p.ad} proje listesinden gizlensin mi? Dosyalara ve sohbetlere dokunulmaz; Proje → Bütün projeler → Gizli projeler'den geri getirebilirsin.`))) return;
  const y = await iste('proje_gizle', { yol: p.yol, gizle: true });
  d.projeler = y.projeler; d.peGenel = null; Object.assign(d, { yol: null, no: null, sohbet: null, pe: null, ekran: 'sohbet' }); ciz();
  tost(cevir('Proje gizlendi.'));
});
const lazygitAc = dene(async () => { await iste('lazygit_ac', { yol: d.yol }); tost(cevir('lazygit yeni bir terminalde açıldı.')); });

// Devir mesajları: asistanların ve kullanıcının devir kaydına bıraktığı notlar
async function devirYukle(v) { v.devir = await iste('devir_kayitlari', { yol: v.yol }); if (d.ekran === 'proje-ekrani' && d.pe === v) projeCiz(); }
function devirBolumu(v) {
  if (!v.devir) { if (!v.devirYukleniyor) { v.devirYukleniyor = true; devirYukle(v).catch(() => {}); } return iskelet(['kisa'], ['orta']); }
  const k = v.devir, st = d.peSayfa;
  const kime = h('select', { 'aria-label': 'Alıcı' }, h('option', { value: 'hepsi' }, 'Bütün asistanlar'),
    [...new Set([...gorevAjanlari().map(a => a.ad), ...k.kartlar.map(x => x.ajan)])].map(a => h('option', { value: a }, ham(asistan(a)?.baslik || a))));
  const metin = h('textarea', { class: 'girdi', rows: '2', 'aria-label': 'Mesaj', placeholder: 'Asistan devir kaydını okuyunca görür' });
  const mesajDilim = sayfaDilimi(k.mesajlar, st.devirMesaj, 8);
  st.devirMesaj = mesajDilim.sayfa;
  return [h('p', { class: 'soluk kucuk' }, 'Asistanların birbirine ve senin onlara bıraktığın notlar (.git/devir). Terminalde ', h('code', {}, 'devir mesaj'), ' ile aynı.'),
    h('div', { class: 'bilgi-alani' }, h('div', { class: 'alan' }, kime), metin, h('div', {}, h('button', { type: 'button', class: 'dugme', onclick: dene(async () => {
      if (!metin.value.trim()) return uyar('Mesaj boş.');
      v.devir = await iste('devir_mesaj', { yol: v.yol, kime: kime.value, metin: metin.value }); st.devirMesaj = 1; projeCiz();
    }) }, 'Mesaj bırak'))),
    k.mesajlar.length ? [h('div', { class: 'liste' }, mesajDilim.ogeler.map(m => h('div', { class: 'is' }, h('div', {},
      h('strong', {}, ham(`${m.kimden === 'kullanici' ? cevir('Sen') : m.kimden} → ${m.kime === 'hepsi' ? cevir('hepsi') : m.kime}`)),
      h('span', { class: 'soluk kucuk' }, ham((m.zaman || '').replace('T', ' ').slice(0, 16))), h('p', {}, ham(m.metin)))))),
      sayfalamaCubugu(mesajDilim, s => { st.devirMesaj = s; projeCiz(); })] : h('p', { class: 'soluk' }, 'Henüz mesaj yok.')];
}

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
  else if (!b) sonuc.push(iskelet(['kisa'], ['kisa']));
  return sonuc;
}
let bekleyenIstek = false;
async function bekleyenYukle() {
  if (bekleyenIstek) return;
  bekleyenIstek = true;
  try { d.bekleyen = await iste('bekleyenler'); } catch { d.bekleyen = d.bekleyen || { isler: [], projeler: [] }; } finally { bekleyenIstek = false; }
  if (d.ekran === 'panel' || (d.ekran === 'sohbet' && !d.no)) govdeCiz();
}
async function devralAc(is) {
  const o = await iste('devral_onizle', { yol: is.yol, kart: is.kart });
  taslakSakla();
  const uygun = gorevAjanlari().filter(a => a.kurulu);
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
  el('baslik').textContent = cevir('İşi devral'); el('alt').textContent = cevir(`${projeAdi(v.yol)} · ${v.dal}`);
  el('icerik').replaceChildren(h('h2', {}, v.baslik), v.uyari ? h('p', { class: 'sorun' }, v.uyari) : '',
    h('section', { class: 'bolum' }, h('h2', {}, 'Kim devam etsin?'), h('div', { class: 'alan', role: 'group', 'aria-label': 'Asistan' }, gorevAjanlari().map(a => h('button', { type: 'button', class: 'dugme' + (a.ad === v.ajan ? ' ana' : ''), 'aria-pressed': String(a.ad === v.ajan), disabled: !a.kurulu, onclick: () => { v.ajan = a.ad; devralCiz(); } }, a.baslik)))),
    h('section', { class: 'bolum' }, h('h2', {}, 'Bunları bilerek başlayacak (düzenlenebilir)'), metinKutu,
      v.yollar.length ? h('details', { open: v.gizle.size > 0 }, h('summary', {}, 'Özetten dosya yolu çıkar'),
        v.yollar.map(yol => h('div', {}, h('label', {}, h('input', { type: 'checkbox', checked: v.gizle.has(yol),
          onchange: e => { v.duzenlenen = null; if (e.target.checked) v.gizle.add(yol); else v.gizle.delete(yol); devralCiz(); } }), ' ' + yol)))) : null),
    h('div', { class: 'bolum' }, h('label', { for: 'devir-ek' }, h('strong', {}, 'Eklemek istediğin not')), ek),
    h('div', { class: 'alan' }, h('button', { type: 'button', class: 'dugme ana', onclick: dene(async () => {
      const s = await onayliIste('devral', { yol: v.yol, kart: v.kart, ajan: v.ajan, mod: d.ayar.mod, ek: v.ek, gizle: [...v.gizle], onizleme: v.metin, metin: v.duzenlenen });
      if (!s) return;
      d.projeler = (await iste('acilis')).projeler; d.yol = v.yol; d.bekleyen = null; await sohbetAc(s.no);
    }) }, `${asistan(v.ajan).baslik} devralsın`), h('button', { type: 'button', class: 'dugme', onclick: yeni }, 'Vazgeç')));
}

// --- asistan geçmişi: Claude Code, Codex, Antigravity'nin kendi kayıtları ---
let disSira = 0, disZamanlayici = null;
const DIS_TARIHLER = [['', 'Her zaman'], ['bugun', 'Bugün'], ['7', 'Son 7 gün'], ['30', 'Son 30 gün'], ['90', 'Son 3 ay'],
  ['eski', '3 aydan eski'], ['ozel', 'Tarih aralığı']];
// Seçili tarih süzgecini yerel gün başlarına göre saniye aralığına çevirir: [baslangic, bitis).
function disTarihAraligi(g, simdi = new Date()) {
  const gun = n => new Date(simdi.getFullYear(), simdi.getMonth(), simdi.getDate() - n).getTime() / 1000;
  const yerel = (t, ek = 0) => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(t || ''); return m ? new Date(+m[1], m[2] - 1, +m[3] + ek).getTime() / 1000 : null; };
  if (g.tarih === 'ozel') {
    const [bas, son] = g.bas && g.son && g.bas > g.son ? [g.son, g.bas] : [g.bas, g.son];
    return { baslangic: yerel(bas), bitis: yerel(son, 1) };
  }
  return { bugun: { baslangic: gun(0), bitis: null }, 7: { baslangic: gun(6), bitis: null }, 30: { baslangic: gun(29), bitis: null },
    90: { baslangic: gun(89), bitis: null }, eski: { baslangic: null, bitis: gun(89) } }[g.tarih] || { baslangic: null, bitis: null };
}
// Listede gün başlıkları: Bugün, Dün, Son 7 gün, Son 30 gün, sonra ay ve yıl (ay adı yerelden gelir, çevrilmez).
const DIS_GRUPLAR = ['Bugün', 'Dün', 'Son 7 gün', 'Son 30 gün', 'Tarihi bilinmiyor'];
function disGunGrubu(sn, dil = 'tr', simdi = new Date()) {
  if (!sn) return 'Tarihi bilinmiyor';
  const gun = n => new Date(simdi.getFullYear(), simdi.getMonth(), simdi.getDate() - n).getTime() / 1000;
  if (sn >= gun(0)) return 'Bugün';
  if (sn >= gun(1)) return 'Dün';
  if (sn >= gun(6)) return 'Son 7 gün';
  if (sn >= gun(29)) return 'Son 30 gün';
  return new Date(sn * 1000).toLocaleDateString(dil, { month: 'long', year: 'numeric' });
}
const disSuzulu = g => !!(g.ara.trim() || g.ajan || g.yol || (g.tarih && (g.tarih !== 'ozel' || g.bas || g.son)));
async function disGecmisAc() {
  ayarlarKapat();
  taslakSakla();
  // Süzgeçler pencere açık kaldıkça korunur; liste her açılışta yeniden taranır.
  const o = d.dg || {};
  Object.assign(d, { ekran: 'asistan-gecmisi', dg: { ara: o.ara || '', ajan: o.ajan || '', yol: o.yol || '', tarih: o.tarih || '', bas: o.bas || '', son: o.son || '',
    sayfa: 1, v: null, acik: null, onizleme: {}, yukleniyor: true } });
  document.body.classList.remove('yan-acik');
  ciz(); el('govde').scrollTop = 0;
  await disGecmisYukle();
}
async function disGecmisYukle() {
  const g = d.dg, sira = ++disSira;
  g.yukleniyor = true; g.sayfa = 1; if (d.ekran === 'asistan-gecmisi') disGecmisListe();
  try {
    const v = await iste('dis_sohbetler', { ara: g.ara, ajan: g.ajan || null, yol: g.yol || null, ...disTarihAraligi(g) });
    if (sira === disSira) g.v = v;
  } finally { if (sira === disSira) { g.yukleniyor = false; if (d.ekran === 'asistan-gecmisi' && d.dg === g) disGecmisListe(); } }
}
function disProjeSecenekleri() {
  const g = d.dg, sec = el('dis-proje');
  if (!sec?.replaceChildren) return;
  const gruplar = g.v?.projeler || [], sayi = yol => gruplar.find(p => p.yol === yol)?.sayi;
  const secenekler = [['', ham(cevir('Tüm projeler'))]];
  const ekle = (yol, ad, n) => { if (yol && !secenekler.some(([y]) => y === yol)) secenekler.push([yol, ham(ad + (n != null ? ` (${n})` : ''))]); };
  if (d.yol) ekle(d.yol, cevir(`Bu proje: ${projeAdi(d.yol)}`), sayi(d.yol) ?? (g.v ? 0 : null));
  gruplar.forEach(p => ekle(p.yol, p.ad, p.sayi));
  if (g.yol) ekle(g.yol, projeAdi(g.yol), g.v ? 0 : null);
  sec.replaceChildren(...secenekler.map(([yol, ad]) => h('option', { value: yol, selected: yol === g.yol }, ad)));
  sec.value = g.yol;
}
function disGecmisCiz() {
  const g = d.dg;
  el('baslik').textContent = cevir('Asistan geçmişi');
  el('alt').textContent = cevir('Asistanların bu bilgisayarda sakladığı sohbetler');
  const ara = h('input', { type: 'search', class: 'girdi', id: 'dis-ara', placeholder: 'Başlıkta ve mesajlarda ara', 'aria-label': 'Sohbetlerde ara' });
  ara.value = g.ara;
  ara.oninput = () => { g.ara = ara.value; clearTimeout(disZamanlayici); disZamanlayici = setTimeout(dene(disGecmisYukle), 350); };
  const asistanlar = g.v?.asistanlar || gorevAjanlari().map(a => ({ ad: a.ad, baslik: a.baslik }));
  const secim = h('div', { class: 'alan', role: 'group', 'aria-label': 'Asistan' },
    [{ ad: '', baslik: cevir('Hepsi') }, ...asistanlar].map(a => h('button', { type: 'button', class: 'dugme' + (a.ad === g.ajan ? ' ana' : ''),
      'aria-pressed': String(a.ad === g.ajan), onclick: dene(async () => { g.ajan = a.ad; disGecmisCiz(); await disGecmisYukle(); }) }, ham(a.baslik))));
  const proje = h('select', { id: 'dis-proje', 'aria-label': 'Proje', onchange: dene(async e => { g.yol = e.target.value; disGecmisCiz(); await disGecmisYukle(); }) });
  const tarih = h('select', { id: 'dis-tarih', 'aria-label': 'Tarih', onchange: dene(async e => { g.tarih = e.target.value; disGecmisCiz(); await disGecmisYukle(); }) },
    DIS_TARIHLER.map(([k, ad]) => h('option', { value: k, selected: k === g.tarih }, ad)));
  const gun = (alan, etiket) => h('input', { type: 'date', class: 'girdi', id: 'dis-' + alan, 'aria-label': etiket, value: g[alan] || null,
    onchange: dene(async e => { g[alan] = e.target.value; disGecmisCiz(); await disGecmisYukle(); }) });
  const ozel = g.tarih === 'ozel' ? h('span', { class: 'dis-aralik' }, gun('bas', 'Başlangıç tarihi'), '–', gun('son', 'Bitiş tarihi')) : null;
  el('icerik').replaceChildren(
    h('p', { class: 'soluk kucuk' }, 'Aldığın sohbet aynı oturumda sürer. Yeni mesajlar asistanın geçmişine de kaydedilir.'),
    h('div', { class: 'dis-filtre' }, ara, secim),
    h('div', { class: 'dis-filtre' }, proje, tarih, ozel, h('span', { id: 'dis-temizle' })), h('div', { id: 'dis-liste', 'aria-live': 'polite' }));
  disProjeSecenekleri();
  disGecmisListe();
}
async function disSuzgecTemizle() {
  Object.assign(d.dg, { ara: '', ajan: '', yol: '', tarih: '', bas: '', son: '' });
  clearTimeout(disZamanlayici);
  disGecmisCiz();
  el('dis-ara').focus?.();
  await disGecmisYukle();
}
function sohbetOzeti(metin) {
  return (metin || '').replace(/<system-reminder>[\s\S]*?(?:<\/system-reminder>|$)/gi, ' ')
    .replace(/(?:Analyzed|Edited|Editing)\s+[^\s\\]+(?:\\\s*|$)/g, ' ')
    .replace(/\s+/g, ' ').trim();
}
function disGecmisListe() {
  const g = d.dg, kutu = el('dis-liste');
  if (!kutu) return;
  if (!g.v) return kutu.replaceChildren(h('p', { class: 'soluk' }, 'Asistanların kayıtları taranıyor…'));
  const dil = d.ayar.dil === 'en' ? 'en' : 'tr', v = g.v;
  const tarih = sn => sn ? new Date(sn * 1000).toLocaleString(dil, { dateStyle: 'medium', timeStyle: 'short' }) : '';
  const hatalar = Object.entries(v.hatalar || {}).map(([a, m]) => h('p', { class: 'sorun' }, ham(asistan(a).baslik), ': ', ham(m)));
  const satir = s => {
    const anahtar = s.ajan + ':' + s.kimlik, acik = g.acik === anahtar, on = g.onizleme[anahtar];
    const al = dene(async () => {
      const y = await iste('dis_sohbet_al', { ajan: s.ajan, kimlik: s.kimlik });
      Object.assign(d, await iste('liste')); d.projeler = (await iste('acilis')).projeler;
      await sohbetAc(y.no);
    });
    const onizle = dene(async () => {
      g.acik = acik ? null : anahtar; disGecmisListe();
      if (!acik && !g.onizleme[anahtar]) {
        try { g.onizleme[anahtar] = await iste('dis_sohbet_oku', { ajan: s.ajan, kimlik: s.kimlik }); }
        catch (e) { g.onizleme[anahtar] = { hata: e.message }; }
        if (d.dg === g) disGecmisListe();
      }
    });
    const govde = !acik ? null : !on ? h('div', { class: 'metin soluk' }, 'Okunuyor…') : on.hata ? h('div', { class: 'metin sorun' }, ham(on.hata)) :
      h('div', { class: 'metin dis-turlar' }, on.toplam > on.turlar.length ? h('p', { class: 'soluk' }, cevir(`Son ${on.turlar.length} tur gösteriliyor, toplam ${on.toplam}.`)) : null,
        on.turlar.map(([m, y]) => [h('p', {}, h('strong', {}, 'Sen: '), ham(m)), y ? h('p', {}, h('strong', {}, ham(asistan(s.ajan).baslik + ': ')), ham(y)) : null]));
    const ozet = sohbetOzeti(s.onizleme);
    return h('article', { class: 'kart dis-sohbet' + (acik ? ' acik' : '') },
      h('div', { class: 'kart-ust' }, h('strong', { title: s.baslik }, ham(s.baslik)),
        h('span', { class: 'soluk' }, ham([asistan(s.ajan).baslik, tarih(s.zaman)].filter(Boolean).join(' · ')))),
      ozet && ozet !== s.baslik && !acik ? h('div', { class: 'metin soluk dis-ozet' }, ham(ozet)) : null,
      govde,
      h('div', { class: 'kart-alt' }, h('span', { class: 'konum', title: s.klasor }, ham(s.klasor && !acik ? projeAdi(s.klasor) : s.klasor || cevir('Klasör bilinmiyor'))),
        h('button', { type: 'button', class: 'dugme', 'aria-expanded': String(acik), onclick: onizle }, acik ? 'Gizle' : 'Önizle'),
        h('button', { type: 'button', class: 'dugme ana', onclick: al }, s.sohbet ? 'Araçlar\'da aç' : 'Araçlar\'a al')));
  };
  const dilim = sayfaDilimi(v.sohbetler, g.sayfa, 15);
  g.sayfa = dilim.sayfa;
  const ust = h('p', { class: 'soluk', role: 'status' }, g.yukleniyor ? cevir('Taranıyor…') :
    v.toplam > v.sohbetler.length ? cevir(`${v.toplam} sohbetten en yeni ${v.sohbetler.length} tanesi gösteriliyor.`) : cevir(`${v.toplam} sohbet`));
  const sayfalama = sayfalamaCubugu(dilim, s => { g.sayfa = s; disGecmisListe(); el('govde').scrollTop = 0; });
  // Liste en yeniden eskiye sıralı; gün grubu değişince başlık eklenir.
  let grup = null;
  const ogeler = dilim.ogeler.flatMap(s => {
    const yeni = disGunGrubu(s.zaman, dil);
    const baslik = yeni === grup ? [] : [h('h3', { class: 'dis-grup' }, DIS_GRUPLAR.includes(yeni) ? yeni : ham(yeni))];
    grup = yeni;
    return [...baslik, satir(s)];
  });
  const bos = disSuzulu(g) ? [h('p', { class: 'soluk' }, g.ara ? 'Aramaya uyan sohbet yok.' : 'Süzgeçlere uyan sohbet yok.'),
    h('button', { type: 'button', class: 'dugme', onclick: dene(disSuzgecTemizle) }, 'Süzgeçleri temizle')] :
    [h('p', { class: 'soluk' }, 'Bu asistanlarda kayıtlı sohbet bulunamadı.')];
  if (!g.yukleniyor) disProjeSecenekleri();
  el('dis-temizle')?.replaceChildren(...(disSuzulu(g) ? [h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: dene(disSuzgecTemizle) }, 'Süzgeçleri temizle')] : []));
  kutu.replaceChildren(ust, ...hatalar, ...(ogeler.length ? ogeler : bos), ...(sayfalama ? [sayfalama] : []));
}

// --- görev panosu ---
const SUTUNLAR = [['yapilacak', 'Yapılacak', 'Görev ekle ya da buraya geri taşı.'], ['suruyor', 'Sürüyor', 'Başlatmak için görevi buraya bırak.'],
  ['kontrol', 'Kontrol et', 'Yanıtı gelen işler burada seni bekler.'], ['bitti', 'Bitti', 'Kontrol ettiğin işleri buraya taşı.']];
// Kartın bırakılabileceği sütunlar; kurallar pencere/gorevler.py ile aynı.
const gorevHedefleri = g => ({ yapilacak: g.bekledigi.length ? ['bitti'] : ['suruyor', 'bitti'], suruyor: [], kontrol: ['bitti'],
  bitti: [g.sohbet ? 'kontrol' : 'yapilacak'] })[g.sutun];
let tasinan = null, gorevSira = 0;
async function gorevlerAc() {
  taslakSakla(); d.ekran = 'gorevler'; document.body.classList.remove('yan-acik');
  ciz(); el('govde').scrollTop = 0;
  await gorevYukle();
}
async function gorevYukle() {
  const sira = ++gorevSira, v = await iste('gorevler');
  if (sira !== gorevSira) return;
  d.gorevler = v;
  if (d.ekran === 'gorevler' && !tasinan) panoCiz();
}
async function onayliIste(islem, veri) {
  let y = await iste(islem, veri);
  const onay = {};
  while (y.sor) {  // kota ya da dosya uyarısı: her biri ayrı onaylanır
    const ad = { kota: 'kota_onay', sizma: 'sizma_onay' }[y.sor.tur];
    if (!ad || onay[ad]) throw new Error(y.sor.metin);
    if (!(await onayla(y.sor.metin + '\n\n' + cevir('Yine de başlatılsın mı?')))) return null;
    onay[ad] = true;
    y = await iste(islem, { ...veri, ...onay });
  }
  return y;
}
async function gorevTasi(g, sutun, once) {
  try {
    if (sutun === 'suruyor') await onayliIste('gorev_basla', { kimlik: g.kimlik });
    else await iste('gorev_tasi', { kimlik: g.kimlik, sutun, once });
  } finally { await gorevYukle(); }
}
function gorevKarti(g) {
  const dugme = (ad, is, ek = {}) => h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: dene(is), ...ek }, ad);
  const ajan = g.calisan || g.ajan, hedefler = gorevHedefleri(g), kendi = g.kimlik.startsWith('g');
  const tasi = hedefler.length ? h('select', { 'aria-label': 'Taşı', onchange: dene(e => gorevTasi(g, e.target.value)) },
    h('option', { value: '' }, 'Taşı…'), SUTUNLAR.filter(([k]) => hedefler.includes(k)).map(([k, ad]) => h('option', { value: k }, ad))) : null;
  const surukle = hedefler.length > 0;
  return h('article', { class: 'gorev' + (g.hal === 'bekliyor' ? ' onay' : ''), 'data-kimlik': g.kimlik, draggable: surukle ? 'true' : null,
    ondragstart: e => { tasinan = g; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', g.baslik); document.body.classList.add('gorev-tasiniyor'); },
    ondragend: () => { tasinan = null; document.body.classList.remove('gorev-tasiniyor'); panoCiz(); } },
    h('strong', {}, ham(g.baslik)),
    g.aciklama ? h('p', { class: 'soluk kucuk gorev-metin' }, ham(g.aciklama)) : null,
    h('div', { class: 'soluk kucuk' }, ham([projeAdi(g.yol), g.plan && cevir('Plan') + ': ' + g.plan].filter(Boolean).join(' · '))),
    h('div', { class: 'gorev-kim kucuk' }, ajan ? rozet(ajan) : null, ajan ? ham(asistan(ajan).baslik) : g.sutun === 'yapilacak' ? h('span', { class: 'soluk' }, 'Uygun asistan seçilir') : null,
      g.hal && g.sutun !== 'bitti' ? h('span', { class: g.sutun === 'suruyor' ? 'panel-aktif' : 'soluk' }, HAL[g.hal] || g.hal) : null),
    g.bekledigi.length ? h('p', { class: 'soluk kucuk' }, `önce ${g.bekledigi.join(', ')}. parça`) : null,
    g.engel ? h('p', { class: 'sorun kucuk' }, g.engel) : null,
    h('div', { class: 'gorev-alt' },
      g.sohbet ? dugme(g.hal === 'bekliyor' ? 'Onayı incele' : 'Sohbeti aç', () => sohbetAc(g.sohbet)) : null,
      g.sutun === 'yapilacak' ? dugme('Düzenle', () => { d.gorevForm = { kimlik: g.kimlik, baslik: g.baslik, aciklama: g.aciklama, yol: g.yol, ajan: g.ajan }; gorevlerCiz(); el('gorev-baslik').focus(); }) : null,
      kendi && g.sutun !== 'suruyor' ? dugme('Sil', async () => {
        if (!(await onayla('Görev kartı silinsin mi? Sohbeti ve çalışma kopyası kalır.'))) return;
        await iste('gorev_sil', { kimlik: g.kimlik }); await gorevYukle();
      }) : !kendi && g.sutun === 'yapilacak' ? dugme('Çıkar', async () => {
        if (!(await onayla('Parça plandan çıkarılsın mı?'))) return;
        const [plan, parca] = g.kimlik.slice(1).split('.');
        await iste('plan_parca_sil', { plan, parca: Number(parca) }); await gorevYukle();
      }) : null, tasi));
}
const organizatorler = () => d.asistanlar.filter(a => !a.yerel && a.kurulu && a.modlar.includes('planla'));
function planSeridi(p, kartlar) {
  const dugme = (ad, is, ek = {}) => h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: dene(async () => { try { await is(); } finally { await gorevYukle(); } }), ...ek }, ad);
  const takildi = p.dagit && kartlar.some(k => k.bekledigi.length) && !kartlar.some(k => k.sutun === 'suruyor' || k.sutun === 'yapilacak' && !k.bekledigi.length);
  const durum = p.calisiyor ? p.asama === 'özetliyor' ? 'Özet yazılıyor…' : 'Plan hazırlanıyor…'
    : p.asama === 'bitti' && !p.bekleyen ? 'Özet hazır' : p.dagit ? 'Dağıtılıyor' : p.bekleyen ? 'Onayını bekliyor' : '';
  return h('article', { class: 'plan-serit', 'data-plan': p.no }, p.ajan ? rozet(p.ajan) : null,
    h('div', { class: 'plan-bilgi' }, h('strong', {}, ham(p.hedef)),
      h('span', { class: 'soluk kucuk' }, ham([projeAdi(p.yol), cevir(durum), p.toplam ? cevir(`${p.biten}/${p.toplam} bitti`) : ''].filter(Boolean).join(' · '))),
      p.engel ? h('span', { class: 'sorun kucuk' }, p.engel) : null,
      takildi ? h('span', { class: 'kucuk' }, 'Sıradaki parça, önceki parçanın bitmesini bekliyor. Değişikliklerini birleştir, sonra kartını Bitti sütununa taşı.') : null,
      p.oneriler.length ? h('details', { class: 'kucuk' }, h('summary', {}, `Organizatör ${p.oneriler.length} yeni parça öneriyor`), h('ul', {}, p.oneriler.map(x => h('li', {}, ham(x))))) : null),
    h('div', { class: 'gorev-alt' },
      !p.dagit && !p.calisiyor && p.bekleyen ? dugme('Dağıt', async () => {
        if (await onayla('Planın parçaları boştaki asistanlara dağıtılsın mı? Asistanların kotasını kullanır. Parçalar için yeniden sorulmaz, komut ve dosya onayları Otomatik onay ayarına göre işler.')) await iste('plan_dagit', { plan: p.no });
      }, { class: 'dugme ana kucuk-dugme' }) : null,
      p.dagit ? dugme('Dağıtımı durdur', () => iste('plan_dagit', { plan: p.no, acik: false }), { title: 'Çalışan parçalar sürer, yenisi başlamaz' }) : null,
      p.oneriler.length && !p.calisiyor ? dugme('Parçaları ekle', () => iste('plan_oneri_ekle', { plan: p.no })) : null,
      p.ajan && p.sohbet && p.toplam && !p.bekleyen && !p.dagit && !p.calisiyor && p.asama !== 'bitti' ? dugme('Özet iste', () => onayliIste('organizator_ozet', { plan: p.no })) : null,
      p.sohbet ? h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: dene(() => sohbetAc(p.sohbet)) }, p.asama === 'bitti' ? 'Özeti aç' : 'Sohbeti aç') : null,
      p.calisiyor ? null : dugme('Planı kaldır', async () => { if (await onayla('Plan kaldırılsın mı? Sohbetler ve çalışma kopyaları kalır.')) await iste('is_plani_sil', { plan: p.no }); })));
}
function gorevFormu() {
  const f = d.gorevForm;
  const ac = ek => () => {
    d.gorevForm = { baslik: '', aciklama: '', yol: d.gorevProje || d.yol || d.projeler[0]?.yol || '', ajan: '', ...ek }; gorevlerCiz(); el('gorev-baslik').focus();
  };
  if (!f) return h('div', { class: 'alan' }, h('button', { type: 'button', class: 'dugme ana', onclick: ac({}) }, simge('arti'), 'Yeni görev'),
    h('button', { type: 'button', class: 'dugme', onclick: ac({ organizator: true, ajan: organizatorler().find(a => a.ad === d.ajan)?.ad || organizatorler()[0]?.ad || '' }) }, 'Organizatöre ver'));
  const parca = f.kimlik?.startsWith('p');
  const metin = h('textarea', { class: 'girdi', rows: '3', 'aria-label': 'Ayrıntı', placeholder: 'Ayrıntı (isteğe bağlı)', oninput: e => { f.aciklama = e.target.value; } });
  metin.value = f.aciklama;
  const kapat = () => { d.gorevForm = null; gorevlerCiz(); };
  return h('form', { class: 'bolum gorev-form', onsubmit: e => { e.preventDefault(); dene(async () => {
    if (f.organizator) { if (!await onayliIste('organizator_basla', { yol: f.yol, hedef: [f.baslik, f.aciklama].filter(x => x.trim()).join('\n\n'), ajan: f.ajan })) return; }
    else await iste('gorev_yaz', { ...f });
    if (!f.kimlik) {
      d.panoFiltre = null;
      if (d.gorevProje) d.gorevProje = f.yol;
    }
    kapat(); await gorevYukle();
  })(); } },
    h('h2', {}, f.organizator ? 'Organizatöre ver' : f.kimlik ? 'Görevi düzenle' : 'Yeni görev'),
    f.organizator ? h('p', { class: 'soluk kucuk' }, 'Seçtiğin asistan projeyi okur ve işi parçalara böler. Dosyalara dokunmaz. Planı sen onaylayınca parçalar dağıtılır, bitince aynı asistan özet yazar.') : null,
    h('input', { id: 'gorev-baslik', class: 'girdi', 'aria-label': 'Görev', placeholder: 'Ne yapılacak?', maxlength: parca ? '2000' : '300', value: f.baslik, oninput: e => { f.baslik = e.target.value; } }), parca ? null : metin,
    h('div', { class: 'alan' },
      parca ? null : h('select', { 'aria-label': 'Proje', onchange: e => { f.yol = e.target.value; } }, d.projeler.map(p => h('option', { value: p.yol, selected: p.yol === f.yol }, ham(projeEtiketi(p))))),
      h('select', { 'aria-label': 'Asistan', onchange: e => { f.ajan = e.target.value; } }, f.organizator ? null : h('option', { value: '' }, 'Uygun asistan seçilir'),
        (f.organizator ? organizatorler() : d.asistanlar.filter(a => !a.yerel && (a.kurulu || a.ad === f.ajan))).map(a => h('option', { value: a.ad, selected: a.ad === f.ajan }, a.baslik))),
      h('button', { type: 'submit', class: 'dugme ana' }, f.organizator ? 'Plan hazırlat' : 'Kaydet'), h('button', { type: 'button', class: 'dugme', onclick: kapat }, 'Vazgeç')));
}
function gorevlerCiz() {
  el('baslik').textContent = cevir('Görevler');
  el('alt').textContent = cevir('Tüm projelerin görevleri ve iş planı parçaları');
  el('icerik').replaceChildren(...(d.gorevForm ? [gorevFormu()] : []), h('div', { id: 'pano' }));
  panoCiz();
}
function gorevSuzgeci(metin, ajan, durum) {
  const sade = s => arama(s).normalize('NFD').replace(/\p{M}/gu, '');
  const kelimeler = sade(metin || '').split(/\s+/).filter(Boolean);
  return g => {
    const kim = g.calisan || g.ajan;
    if (ajan && (ajan === '-' ? !!kim : kim !== ajan)) return false;
    if (durum === 'onay' && (g.hal !== 'bekliyor' || g.sutun === 'bitti')) return false;
    if (durum === 'engel' && (g.sutun === 'bitti' || !(g.engel || g.bekledigi?.length))) return false;
    if (durum === 'acik' && g.sutun === 'bitti') return false;
    if (!kelimeler.length) return true;
    const bilgi = sade([g.baslik, g.aciklama, g.plan, g.engel, g.kimlik, g.yol,
      g.yol && projeAdi(g.yol), kim && asistan(kim).baslik, g.sohbet && '#' + g.sohbet].filter(Boolean).join(' '));
    return kelimeler.every(k => bilgi.includes(k));
  };
}

function panoCiz() {
  const v = d.gorevler, kutu = el('pano');
  if (!kutu) return;
  if (!v) return kutu.replaceChildren(cevir('Yükleniyor…'));
  const odak = document.activeElement?.id;
  const planlar = v.planlar || [], yollar = [...new Set([...v.gorevler, ...planlar].map(g => g.yol))];
  if (!yollar.includes(d.gorevProje)) d.gorevProje = '';
  const konum = odak === 'gorev-ara' ? [el(odak).selectionStart, el(odak).selectionEnd] : null;
  const ayar = d.panoFiltre ||= { metin: '', ajan: '', durum: '' };
  const degistir = ek => { Object.assign(ayar, ek); d.sutunAcik = {}; panoCiz(); };
  const projeUyar = g => !d.gorevProje || g.yol === d.gorevProje;
  const eslesir = gorevSuzgeci(ayar.metin, ayar.ajan, ayar.durum);
  const gorunen = v.gorevler.filter(g => projeUyar(g) && eslesir(g));
  const suzulu = !!(ayar.metin.trim() || ayar.ajan || ayar.durum || d.gorevProje);
  const ajanlar = [...new Set([...v.gorevler.map(g => g.calisan || g.ajan), ayar.ajan])].filter(a => a && a !== '-');
  const secici = (id, etiket, alan, liste) => h('select', { id, 'aria-label': etiket,
    onchange: e => degistir({ [alan]: e.target.value }) }, liste.map(([deger, ad]) =>
      h('option', { value: deger, selected: ayar[alan] === deger }, ad)));
  const filtreler = h('div', { class: 'alan pano-filtre' },
    h('input', { class: 'girdi', id: 'gorev-ara', type: 'search', placeholder: 'Görev, plan veya #sohbet ara',
      'aria-label': 'Görev ara', value: ayar.metin,
      oninput: e => { if (!e.isComposing) degistir({ metin: e.target.value }); },
      oncompositionend: e => degistir({ metin: e.target.value }) }),
    secici('gorev-ajan', 'Asistan', 'ajan', [['', 'Tüm asistanlar'], ['-', 'Atanmamış'],
      ...ajanlar.map(a => [a, ham(asistan(a).baslik)])]),
    secici('gorev-durum', 'Görev durumu', 'durum', [['', 'Tüm durumlar'], ['acik', 'Açık işler'],
      ['onay', 'Onay bekleyen'], ['engel', 'Engel veya bağımlılık']]),
    suzulu ? h('span', { class: 'soluk kucuk', role: 'status' }, cevir(`${gorunen.length} / ${v.gorevler.length} görev`)) : null,
    suzulu ? h('button', { class: 'dugme kucuk-dugme', type: 'button', onclick: () => {
      d.gorevProje = '';
      degistir({ metin: '', ajan: '', durum: '' });
      el('gorev-ara').focus();
    } }, 'Temizle') : null);
  const planGorunur = p => projeUyar(p) && (
    gorunen.some(g => g.kimlik.startsWith(`p${p.no}.`)) ||
    eslesir({ baslik: p.hedef, ajan: p.ajan, yol: p.yol, engel: p.engel,
      sutun: p.asama === 'bitti' ? 'bitti' : 'yapilacak', hal: p.bekleyen && !p.dagit ? 'bekliyor' : '' }));

  const sutun = ([kod, ad, bos]) => {
    const kartlar = gorunen.filter(g => g.sutun === kod);
    const alinir = () => tasinan && (gorevHedefleri(tasinan).includes(kod) || kod === 'yapilacak' && tasinan.sutun === kod && tasinan.kimlik.startsWith('g'));
    const acik = !!(d.sutunAcik ||= {})[kod];
    const gosterilen = acik ? kartlar : kartlar.slice(0, 8);
    const s = h('section', { class: 'sutun', 'data-sutun': kod, 'aria-label': ad,
      ondragover: e => { if (!alinir()) return; e.preventDefault(); e.stopPropagation(); e.dataTransfer.dropEffect = 'move'; s.classList.add('hedef'); },
      ondragleave: e => { if (!s.contains(e.relatedTarget)) s.classList.remove('hedef'); },
      ondrop: e => {
        if (!alinir()) return;
        e.preventDefault(); e.stopPropagation();
        const g = tasinan, once = e.target.closest?.('.gorev')?.dataset.kimlik;
        dene(() => gorevTasi(g, kod, kod === 'yapilacak' ? once : undefined))();
      } },
      h('h2', {}, ad, h('span', { class: 'sutun-sayi' }, String(kartlar.length))),
      gosterilen.length ? gosterilen.map(gorevKarti) : h('p', { class: 'soluk kucuk' }, suzulu ? 'Eşleşme yok.' : bos),
      kartlar.length > 8 ? h('button', { type: 'button', class: 'dugme kucuk-dugme', 'aria-expanded': String(acik), onclick: () => { d.sutunAcik[kod] = !acik; panoCiz(); } }, acik ? 'Daha az göster' : cevir(`Daha fazla göster (${kartlar.length - 8})`)) : null);
    return s;
  };
  kutu.replaceChildren(h('div', { class: 'alan pano-ust' },
    d.gorevForm ? null : gorevFormu(),
    h('select', { id: 'gorev-proje', 'aria-label': 'Proje', onchange: e => { d.gorevProje = e.target.value; degistir({}); } },
      [['', 'Tüm projeler'], ...yollar.map(y => [y, ham(projeAdi(y))])].map(([k, ad]) => h('option', { value: k, selected: k === (d.gorevProje || '') }, ad))),
    h('label', { class: 'secenek' }, h('input', { id: 'oto-dagit', type: 'checkbox', checked: v.oto, onchange: dene(async e => {
      const acik = e.target.checked;
      if (acik && !(await onayla('Yapılacak sütunundaki görevler sırayla boştaki asistanlara verilsin mi? Asistanların kotasını kullanır. Komut ve dosya onayları yine sana sorulur.'))) { e.target.checked = false; return; }
      try { await iste('oto_dagit', { acik }); } finally { await gorevYukle(); }
    }) }), 'Otomatik dağıt')),
    filtreler,
    suzulu && v.oto ? h('p', { class: 'soluk kucuk' }, 'Filtreler yalnızca görünümü değiştirir. Otomatik dağıtım tüm projelerde sürer.') :
      suzulu && planlar.some(planGorunur) ? h('p', { class: 'soluk kucuk' }, 'Plan işlemleri gizli parçalar dahil tüm planı kapsar.') : null,
    h('details', { class: 'pano-bilgi', open: !!kutu.querySelector('.pano-bilgi')?.open },
      h('summary', {}, v.oto ? 'Otomatik dağıtım açık' : 'Görevi başlatmak için Sürüyor sütununa taşı.'),
      h('p', {}, 'Git görevleri ayrı çalışma kopyalarında başlar. Commit edilmemiş değişiklikler kopyalanmaz.'),
      v.oto ? h('p', {}, 'Dağıtım tüm projelerde sırayla yapılır. Her uygun asistan bir görev alır. Araçlar kapanınca dağıtım durur. Organizatör planları ayrıca onay ister.') : null),
    ...planlar.filter(planGorunur).map(p => planSeridi(p, v.gorevler.filter(g => g.kimlik.startsWith(`p${p.no}.`)))),
    h('div', { class: 'pano' }, SUTUNLAR.map(sutun)));
  if (odak && odak !== 'pano' && kutu.contains(el(odak))) {
    el(odak).focus({ preventScroll: true });
    if (konum) el(odak).setSelectionRange(...konum);
  }
}

// --- kullanım ---
let kullanimSira = 0;
function yenileDugmesi(id) {
  return h('button', { class: 'dugme kucuk-dugme', type: 'button', id, disabled: !!d.kotaSorgusu,
    'aria-label': 'Kullanımı ve kotaları yenile', onclick: dene(hesapYenile) }, d.kotaSorgusu ? 'Yenileniyor…' : 'Yenile');
}
function kotaBilgi() {
  if (!d.kotaSorgusu && !d.kotaSonuc) return '';
  const sonuc = { ok: 'Güncellendi', hata: 'Okunamadı, son ölçüm korundu', akis: 'Sohbet sırasında güncellenir' };
  const metin = Object.entries(d.kotaSonuc || {}).map(([a, durum]) => asistan(a).baslik + ' · ' + cevir(sonuc[durum]));
  return h('div', { class: 'soluk kucuk', role: 'status' }, d.kotaSorgusu ? 'Hesap kotaları sorgulanıyor…'
    : metin.length ? ham(metin.join('  /  ')) : 'Sorgulanabilecek hesap yok.');
}
async function hesapYenile() {
  if (d.kotaSorgusu) return;
  d.kotaSorgusu = true;
  d.kotaSonuc = null;
  govdeCiz();
  try {
    d.kotaSonuc = await iste('kota_yenile');
    if (d.ekran === 'kullanim' && !d.isGorunumu) await kullanimYukle();
  } finally {
    d.kotaSorgusu = false;
    if (d.ekran === 'panel' || (d.ekran === 'kullanim' && !d.isGorunumu && d.rapor)) govdeCiz();
  }
}
async function kullanimAc(canli = false, isTur = '') {
  taslakSakla();
  Object.assign(d, { ekran: 'kullanim', isGorunumu: canli === true, isAra: '', isTur, bekleyenFiltre: null, filtre: { gun: 0, ajan: '', yol: '' }, rapor: null });
  document.body.classList.remove('yan-acik');
  ciz(); el('govde').scrollTop = 0;
  await kullanimYukle();
}
async function kullanimYukle(degisiklik = {}) {
  const sira = ++kullanimSira, filtre = { ...(d.bekleyenFiltre || d.filtre), ...degisiklik };
  d.bekleyenFiltre = filtre;
  try {
    const rapor = d.isGorunumu ? await iste('is_durumu') : await iste('kullanim', filtre);
    if (sira !== kullanimSira || d.ekran !== 'kullanim') return;
    Object.assign(d, { rapor, filtre, bekleyenFiltre: null });
    kullanimCiz();
  } catch (e) {
    if (sira !== kullanimSira || d.ekran !== 'kullanim') return;
    d.bekleyenFiltre = null;
    if (d.rapor) kullanimCiz();
    else el('icerik').replaceChildren(h('button', { class: 'dugme', onclick: dene(() => kullanimYukle()) }, 'Yeniden dene'));
    throw e;
  }
}
function kullanimCiz() {
  el('baslik').textContent = cevir('Kullanım');
  el('alt').textContent = cevir('Bu bilgisayardaki kayıtlı sohbetler');
  const v = d.rapor, f = d.filtre, kutu = el('icerik');
  if (!v) return kutu.replaceChildren(cevir('Yükleniyor…'));
  const odak = document.activeElement?.id;
  const dil = d.ayar.dil === 'en' ? 'en' : 'tr';
  const say = n => n.toLocaleString(dil);
  const tarih = sn => new Date(sn * 1000).toLocaleString(dil, { dateStyle: 'medium', timeStyle: 'short' });
  const projeAdi = yol => {
    const p = d.projeler.find(p => p.yol === yol);
    return p ? projeEtiketi(p) : yol;
  };
  const sekmeler = h('nav', { class: 'rapor-sekme', 'aria-label': 'Kullanım' },
    ['İstatistikler', 'Canlı işler'].map((ad, i) => h('button', { type: 'button', id: 'rapor-sekme-' + i,
      'aria-pressed': String(d.isGorunumu === !!i), onclick: dene(async () => {
        if (d.isGorunumu === !!i) return;
        d.isGorunumu = !!i; d.rapor = null;
        d.bekleyenFiltre = null;
        await kullanimYukle();
        if (d.ekran === 'kullanim') el('rapor-sekme-' + i)?.focus({ preventScroll: true });
      }) }, ad)));
  if (d.isGorunumu) {
    el('alt').textContent = cevir('Tüm projelerde canlı durum');
    const sade = s => arama(s).normalize('NFD').replace(/\p{M}/gu, '');
    const kelimeler = sade(d.isAra).trim().split(/\s+/);
    const eslesir = x => {
      const metin = sade([x.yol, projeAdi(x.yol), x.ajan, x.ajan && asistan(x.ajan).baslik,
        x.baslik, x.no && '#' + x.no, x.no && d.sohbetler.find(s => s.no === x.no)?.baslik].join(' '));
      return kelimeler.every(k => metin.includes(k));
    };
    const isler = v.aktif.filter(eslesir), testler = v.testler.filter(yol => eslesir({ yol }));
    const bekleyen = isler.filter(x => x.hal === 'bekliyor').length;
    const aktif = isler.filter(x => !d.isTur || d.isTur === x.hal);
    const test = !d.isTur || d.isTur === 'test' ? testler : [];
    const devir = v.devirler.filter(eslesir);
    const sayac = (sayi, ad, tur) => h('button', { type: 'button', class: tur, id: 'is-' + tur,
      'aria-pressed': String(d.isTur === tur), onclick: () => {
        d.isTur = d.isTur === tur ? '' : tur;
        kullanimCiz();
      } }, h('span', { class: 'soluk kucuk' }, ad), h('strong', {}, say(sayi)));
    const imlec = odak === 'is-ara' ? [el(odak).selectionStart, el(odak).selectionEnd] : null;
    const ara = h('input', { id: 'is-ara', type: 'search', class: 'girdi', placeholder: 'İş, proje veya asistan ara',
      'aria-label': 'Canlı işlerde ara', oninput: e => { d.isAra = e.target.value; kullanimCiz(); } });
    ara.value = d.isAra;
    const satir = (x, gecmis = false) => {
      const bekliyor = x.hal === 'bekliyor', sohbet = d.sohbetler.find(s => s.no === x.no);
      return h('button', { class: 'is-baglantisi', type: 'button', title: x.yol, onclick: dene(() => sohbetAc(x.no)) },
        rozet(x.ajan), h('span', {}, h('strong', {}, ham(gecmis ? x.baslik : sohbet?.baslik || asistan(x.ajan).baslik)),
          h('small', { class: 'soluk' }, ham([projeAdi(x.yol), asistan(x.ajan).baslik, x.zaman && tarih(x.zaman)].filter(Boolean).join(' · ')))),
        h('span', { class: 'is-etiket' + (bekliyor ? ' onay' : '') }, gecmis ? 'Sohbeti aç' : bekliyor ? 'Onayı incele' : 'İzle'));
    };
    const aktifDilim = sayfaDilimi(aktif, d.isSayfa, 10);
    d.isSayfa = aktifDilim.sayfa;
    const devirDilim = sayfaDilimi(devir, d.devirSayfa, 10);
    d.devirSayfa = devirDilim.sayfa;
    kutu.replaceChildren(sekmeler,
      h('div', { class: 'is-baslik' }, ara,
        h('button', { type: 'button', class: 'dugme kucuk-dugme', disabled: !d.isAra && !d.isTur,
          onclick: () => { d.isAra = d.isTur = ''; d.isSayfa = d.devirSayfa = 1; kullanimCiz(); el('is-ara').focus(); } }, 'Temizle')),
      h('div', { class: 'metrikler is-sayac' }, sayac(bekleyen, 'Onay bekleyen', 'bekliyor'),
        sayac(isler.length - bekleyen, 'Çalışan istek', 'çalışıyor'), sayac(testler.length, 'Çalışan test', 'test')),
      h('section', { class: 'bolum' }, h('div', { class: 'is-baslik' }, h('h2', {}, 'Şu anda'),
        h('button', { id: 'canli-yenile', class: 'dugme kucuk-dugme', type: 'button', onclick: dene(() => kullanimYukle()) }, 'Yenile')),
        aktifDilim.ogeler.map(x => satir(x)), test.map(yol => h('div', { class: 'alan' }, 'Test çalışıyor', ' · ', ham(projeAdi(yol)))),
        !aktif.length && !test.length ? h('p', { class: 'soluk', role: 'status' }, d.isAra || d.isTur ? 'Bu filtreyle eşleşen iş yok.' : 'Şu anda çalışan iş veya bekleyen onay yok.') : null,
        sayfalamaCubugu(aktifDilim, s => { d.isSayfa = s; kullanimCiz(); })),
      !d.isTur && h('section', { class: 'bolum' }, h('h2', {}, 'Son kota devirleri'),
        devir.length ? [devirDilim.ogeler.map(x => satir(x, true)), sayfalamaCubugu(devirDilim, s => { d.devirSayfa = s; kullanimCiz(); })] : h('p', { class: 'soluk' }, d.isAra ? 'Eşleşen devir yok.' : 'Henüz otomatik devir yapılmadı.')),
      h('div', { class: 'soluk kucuk' }, 'Terminalde izle', '  ', h('code', {}, 'araclar durum --izle')));
    if (odak && kutu.contains(el(odak))) el(odak).focus({ preventScroll: true });
    if (imlec) ara.setSelectionRange(...imlec);
    return;
  }
  const sec = (ad, etiket, liste) => h('select', { id: 'filtre-' + ad, 'aria-label': etiket,
    onchange: dene(e => kullanimYukle({ [ad]: ad === 'gun' ? Number(e.target.value) : e.target.value })) },
    liste.map(([k, b]) => h('option', { value: k, selected: f[ad] === k }, b)));
  const filtreler = h('div', { class: 'alan rapor-filtre' },
    sec('gun', 'Dönem', [[0, 'Tüm zamanlar'], [1, 'Bugün'], [7, 'Son 7 gün'], [30, 'Son 30 gün'], [90, 'Son 90 gün']]),
    sec('ajan', 'Asistan', [['', 'Tüm asistanlar'], ...Object.keys(v.ajanlar).map(a => [a, ham(asistan(a).baslik)])]),
    sec('yol', 'Proje', [['', 'Tüm projeler'], ...Object.keys(v.projeler).map(y => [y, ham(projeAdi(y))])]),
    yenileDugmesi('rapor-yenile'));
  const kart = (ad, ...icerik) => h('section', { class: 'bolum' }, h('h2', {}, ad), ...icerik);
  const not = (...metin) => h('div', { class: 'soluk kucuk' }, ...metin);
  const metrik = (ad, deger) => h('div', {}, not(ad), h('strong', {}, deger));
  const durum = v.durumlar;
  const metrikler = h('div', { class: 'metrikler' }, metrik('İstek', say(v.toplam)), metrik('Sohbet', say(v.sohbet)),
    metrik('Tamamlanan', say(durum.tamam)), metrik('Ort. yanıt süresi', v.olculen ? say(Math.round(v.sure / v.olculen * 10) / 10) + ' s' : '—'));
  const gunler = Object.entries(v.gunler), tepe = Math.max(...Object.values(v.gunler));
  const gunAdi = gun => new Date(gun + 'T12:00:00').toLocaleDateString(dil, { month: 'short', day: 'numeric' });
  const grafik = h('div', { class: 'gunler' }, gunler.map(([gun, n]) => {
    const bilgi = gunAdi(gun) + ' · ' + say(n);
    const cubuk = h('span', { role: 'img', title: bilgi, 'aria-label': bilgi });
    cubuk.style.height = Math.max(2, n / (tepe || 1) * 100) + '%';
    if (!n) cubuk.className = 'bos-gun';
    return cubuk;
  }));
  // Aynı ölçekte küçük grafikler: asistanlar yan yana karşılaştırılır, renk kimlik taşımaz.
  const ajanGunleri = Object.entries(v.gunler_ajan || {}).map(([a, g]) => [a, Object.entries(g), v.ajanlar[a]]).sort((a, b) => b[2] - a[2]);
  const ajanTepe = Math.max(1, ...ajanGunleri.flatMap(([, g]) => g.map(([, n]) => n)));
  const ajanGrafik = ajanGunleri.length > 1 ? kart('Asistan başına günlük istekler', not('Grafikler aynı ölçekte', ' · ', 'Zirve', ' · ', say(ajanTepe)),
    h('div', { class: 'ajan-grafikleri' }, ajanGunleri.map(([a, g, n]) => {
      const token = (v.olcumler || []).filter(r => r.ajan === a).reduce((t, r) => t + r.girdi + r.cikti, 0);
      return h('div', { class: 'ajan-grafik' }, h('div', { class: 'ajan-grafik-ad' }, rozet(a), h('strong', {}, ham(asistan(a).baslik))),
        not(say(n), ' ', 'istek', token ? [' · ', say(token), ' token'] : null),
        h('div', { class: 'gunler' }, g.map(([gun, k]) => {
          const bilgi = asistan(a).baslik + ' · ' + gunAdi(gun) + ' · ' + say(k);
          const cubuk = h('span', { role: 'img', title: bilgi, 'aria-label': bilgi, class: k ? null : 'bos-gun' });
          cubuk.style.height = Math.max(2, k / ajanTepe * 100) + '%';
          return cubuk;
        })), h('div', { class: 'eksen' }, h('span', {}, gunAdi(g[0][0])), h('span', {}, gunAdi(g.at(-1)[0]))));
    }))) : '';
  const dagilim = (ad, veri, etiket) => kart(ad, Object.entries(veri).filter(([, n]) => n)
    .sort((a, b) => b[1] - a[1]).map(([k, n]) => h('div', { class: 'pay', title: k },
      ham(etiket(k)), h('strong', {}, say(n)), h('progress', { value: n, max: v.toplam, 'aria-label': etiket(k) }))));
  const kotalar = Object.entries({ ...v.kotalar, ...d.kotalar }).filter(([, liste]) => liste?.length).map(([a, liste]) => {
    const baslik = asistan(a).baslik, aileler = new Map();
    const ortak = liste.every(k => k.okundu === liste[0].okundu) && liste[0].okundu;
    for (const k of liste) {
      const [, aile = '', donem] = k.ad.match(/^(.+) · (5 saat|Haftalık)$/) || [null, '', k.ad];
      if (!aileler.has(aile)) aileler.set(aile, []);
      aileler.get(aile).push({ k, donem });
    }
    const sira = ad => ad === '5 saat' ? 0 : ad === 'Haftalık' ? 1 : 2;
    const olcum = ({ k, donem }) => {
      const kalan = Math.max(0, 100 - k.kullanilan), eski = !guncelKota(k);
      const oran = (kalan / 100).toLocaleString(dil, { style: 'percent' });
      return h('div', { class: 'pay' }, h('span', {}, donem),
        h('strong', {}, eski ? 'Yeni veri bekleniyor' : cevir('Kalan') + ' ' + oran),
        eski ? null : h('progress', { value: kalan, max: 100, 'aria-label': baslik + ' · ' + k.ad }),
        !ortak && k.okundu ? not('Son ölçüm', ' · ', tarih(k.okundu)) : null,
        k.yenilenme ? not('Yenilenme', ' · ', tarih(k.yenilenme)) : null);
    };
    return h('section', { class: 'kota-hesap' },
      h('div', { class: 'kota-baslik' }, h('h3', {}, rozet(a), ham(baslik)),
        ortak ? not('Son ölçüm', ' · ', tarih(ortak)) : null),
      [...aileler].map(([aile, satirlar]) => h('div', { class: 'kota-aile' },
        aile ? h('h4', {}, ham(aile)) : null,
        h('div', { class: 'kota-donemler' }, satirlar.sort((x, y) => sira(x.donem) - sira(y.donem)).map(olcum)))));
  });
  const olcumler = v.olcumler || [];
  const toplam = ad => olcumler.reduce((n, r) => n + r[ad], 0);
  const para = usd => usd.toLocaleString(dil, { style: 'currency', currency: 'USD', maximumFractionDigits: 5 });
  const maliyet = kart('Token ve maliyet',
    h('div', { class: 'maliyet-toplam' },
      metrik('Girdi', toplam('tokenli') ? say(toplam('girdi')) : '—'),
      metrik('Çıktı', toplam('tokenli') ? say(toplam('cikti')) : '—'),
      metrik('Bildirilen tahmin', toplam('fiyatli') ? para(toplam('usd')) : '—')),
    not('Token kapsamı', ' · ', toplam('tokenli') + '/' + v.toplam, '   ·   ', 'Ücret kapsamı', ' · ', toplam('fiyatli') + '/' + v.toplam),
    olcumler.map(r => h('div', { class: 'pay maliyet-satir' },
      h('div', {}, ham(asistan(r.ajan).baslik), ' · ', r.model && r.model !== 'Varsayılan' ? ham(r.model) : 'Model belirtilmedi'),
      h('strong', {}, r.fiyatli ? para(r.usd) : 'Bilinmiyor'),
      not(say(r.adet), ' ', 'istek', r.tokenli ? [' · ', say(r.girdi + r.cikti), ' token'] : null,
        ' · ', 'Ücret kapsamı', ' ', r.fiyatli + '/' + r.adet))),
    not('Yalnızca bildirilen tahminler toplanır. Abonelik ve elektrik giderleri dahil değildir.'));
  kutu.replaceChildren(sekmeler, filtreler, kotaBilgi(), metrikler,
    kart(f.gun ? 'Günlük istekler' : 'Günlük istekler · Son 30 gün',
      tepe ? grafik : not('Bu dönemde tarihli istek yok.'),
      tepe ? h('div', { class: 'eksen' }, gunAdi(gunler[0][0]), h('span', {}, 'Zirve', ' · ', say(tepe)), gunAdi(gunler.at(-1)[0])) : null,
      v.tarihsiz ? not('Tarihsiz eski kayıtlar yalnızca tüm zamanlara dahildir.', ' (', say(v.tarihsiz), ')') : null,
      not('Devam eden', ' ', say(durum.aktif), '   ·   ', 'Durdurulan', ' ', say(durum.durdu), '   ·   ', 'Hatalı veya yarım', ' ', say(durum.eksik))),
    ajanGrafik,
    v.toplam ? h('div', { class: 'dagilim' }, dagilim('Asistanlar', v.ajanlar, a => asistan(a).baslik), dagilim('Projeler', v.projeler, projeAdi)) : '',
    v.toplam ? maliyet : '',
    kart('Hesap kotaları', not('Son bildirilen değerler tüm projeler içindir. Filtreler uygulanmaz.'),
      kotalar.length ? kotalar : not('Asistanlar henüz kota bilgisi göndermedi.')));
  if (odak && kutu.contains(el(odak))) el(odak).focus({ preventScroll: true });
}

// --- ayarlar (Antigravity / Claude tarzı açılır pencere) ---
function diyalogDisTikla(diyalog, kapat = () => { if (diyalog?.open) diyalog.close(); }) {
  if (!diyalog?.addEventListener) return;
  let disBas = false;
  const disinda = e => {
    if (e.target !== diyalog) return false;
    const r = diyalog.getBoundingClientRect?.();
    if (!r || (!r.width && !r.height)) return true;
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
  };
  diyalog.addEventListener('pointerdown', e => { disBas = disinda(e); });
  diyalog.addEventListener('click', e => {
    const acikDis = disinda(e);
    if (acikDis && (disBas || e.detail === 0 || (e.clientX === 0 && e.clientY === 0))) kapat();
    disBas = false;
  });
}
const ayarPencere = el('ayar-pencere');
function ayarlarKapat() {
  d.ayarAcik = false;
  if (ayarPencere?.open) ayarPencere.close();
  if (el('ayarlar')) el('ayarlar').removeAttribute('aria-current');
}
ayarPencere?.addEventListener?.('close', () => {
  d.ayarAcik = false;
  if (el('ayarlar')) el('ayarlar').removeAttribute('aria-current');
});
diyalogDisTikla(ayarPencere, ayarlarKapat);
diyalogDisTikla(el('kirp'));
diyalogDisTikla(el('onay-modal'));
diyalogDisTikla(el('kisayollar-modal'));
async function asistanlariTara() {
  const { asistanlar } = await iste('asistan_durumu');
  d.durumlar = asistanlar;
  d.asistanlar = asistanlar.map(a => ({ ...asistan(a.ad), ...a }));
}
async function ayarlarAc() {
  taslakSakla(); d.ayarArama = ''; d.durumlar = null; document.body.classList.remove('yan-acik');
  if (typeof ayarPencere?.showModal === 'function') {
    d.ayarAcik = true;
    if (!ayarPencere.open) ayarPencere.showModal();
    if (el('ayarlar')) el('ayarlar').setAttribute('aria-current', 'true');
    ayarlarCiz();
  } else {
    d.ekran = 'ayarlar'; ciz(); el('govde').scrollTop = 0;
  }
  await asistanlariTara();
  if (d.ayarAcik || d.ekran === 'ayarlar') ayarlarCiz();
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
const DENETIM = { doktor: 'doktor', kota: 'kota_gecmisi', baglanti: 'acilis_dogrula', izin: 'denetim_gecmisi', hata: 'hata_raporu_paketle', kayip: 'kayip_projeler' };
const ayarYenile = () => { if (d.ayarAcik) ayarlarCiz(); else if (d.ekran === 'ayarlar') ciz(); };
const denetimAc = tur => dene(async () => {
  if (d.denetim?.tur === tur && !d.denetim?.yukleniyor) { d.denetim = null; ayarYenile(); return; }
  d.denetim = { tur, metin: 'Bakılıyor…', yukleniyor: true }; ayarYenile();
  try { d.denetim = { tur, v: await iste(DENETIM[tur], tur === 'kota' ? { sinir: 2000 } : {}) }; } catch (e) { d.denetim = null; throw e; } finally { ayarYenile(); }
});
const tarih = sn => new Date(sn * 1000).toLocaleString('tr-TR', { dateStyle: 'short', timeStyle: 'short' });
function denetimCiz() {
  const x = d.denetim;
  if (!x) return null;
  if (x.metin) return h('p', { role: 'status', class: 'kucuk' }, x.metin);
  const satir = (ad, alt, ...ek) => h('div', { class: 'is' }, h('div', {}, h('strong', {}, ad), h('span', { class: 'soluk' }, alt)), ek);
  if (x.tur === 'kota') return kotaGrafigi(x.v.kayitlar);
  if (x.tur === 'baglanti') return h('div', { class: 'liste' }, x.v.asistanlar.map(a => satir(a.baslik, a.mesaj)));
  if (x.tur === 'doktor') return h('div', {}, h('p', { class: 'soluk kucuk' }, 'Python, Git, asistan komutları ve WSL. Hiçbir asistana mesaj gönderilmez. Terminalde: ', h('code', {}, 'araclar doktor')),
    h('div', { class: 'liste' }, x.v.satirlar.map(a => h('div', { class: 'is' }, h('span', { class: 'doktor-isaret ' + a.durum, 'aria-hidden': 'true' }, a.durum === 'hata' ? '✗' : a.durum === 'tamam' ? '✓' : '·'),
      h('div', {}, h('strong', {}, ham(a.ad)), h('span', { class: a.durum === 'hata' ? 'sorun' : 'soluk' }, a.durum === 'hata' ? a.bilgi : ham(a.bilgi)), a.yol ? h('small', { class: 'soluk' }, ham(a.yol)) : null)))));
  if (x.tur === 'izin') {
    if (!x.v.kayitlar.length) return h('p', { class: 'soluk' }, 'Henüz onay istenmemiş.');
    const dilim = sayfaDilimi(x.v.kayitlar, x.sayfa, 20);
    x.sayfa = dilim.sayfa;
    return h('div', {}, h('div', { class: 'liste' }, dilim.ogeler.map(k =>
      satir(k.baslik, [tarih(k.zaman), asistan(k.ajan).baslik, { kabul: 'izin verildi', ret: 'reddedildi', otomatik: 'otomatik', kural: 'kuralla', yasak: 'yasak' }[k.karar] || k.karar, k.sohbet_baslik].filter(Boolean).join(' · ')))),
      sayfalamaCubugu(dilim, s => { x.sayfa = s; ayarYenile(); }));
  }
  if (x.tur === 'hata') return sonucKutusu(JSON.stringify(x.v.rapor, null, 2), `${x.v.maskelenen} olası sır gizlendi. Paylaşmadan önce gözden geçir.`);
  return x.v.projeler.length ? h('div', { class: 'liste' }, x.v.projeler.map(p => {
    const yeni = h('input', { class: 'girdi', 'aria-label': 'Yeni klasör', placeholder: 'Yeni klasörün yolu' });
    return satir(p.yol, `${p.sayi} sohbet, klasör bulunamadı`, yeni, h('button', { type: 'button', class: 'dugme', onclick: dene(async () => {
      const y = await iste('proje_yeniden_bagla', { eski_yol: p.yol, yeni_yol: yeni.value.trim() });
      d.projeler = (await iste('acilis')).projeler; d.denetim = { tur: 'kayip', metin: `${y.sohbet_sayisi} sohbet yeni klasöre bağlandı.` };
      Object.assign(d, await iste('liste')); ciz();
    }) }, 'Bağla'));
  })) : h('p', { class: 'soluk' }, 'Klasörü bulunamayan proje yok.');
}
function sonucKutusu(metin, not, mesajaEkle = false) {
  const kopya = h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { await navigator.clipboard.writeText(metin); kopya.textContent = cevir('Kopyalandı'); }) }, 'Kopyala');
  return h('div', { class: 'sonuc' }, not ? h('p', { class: 'soluk kucuk' }, not) : null, h('pre', { class: 'sar' }, metin),
    h('div', { class: 'alan' }, kopya, mesajaEkle ? h('button', { type: 'button', class: 'dugme', onclick: () => mesajaYaz(metin) }, 'Asistana sor') : null));
}
// --- kota geçmişi, şifreleme ve yedek (Ayarlar) ---
function kotaGrafigi(kayitlar) {
  const gruplar = new Map();
  for (const k of kayitlar) { const ad = `${asistan(k.ajan).baslik} · ${k.ad}`; if (!gruplar.has(ad)) gruplar.set(ad, []); gruplar.get(ad).push(k); }
  if (!gruplar.size) return h('p', { class: 'soluk' }, 'Henüz kota bilgisi gelmedi. Bir asistan yanıt verdikçe burada birikir.');
  const NS = 'http://www.w3.org/2000/svg', ilk = Math.min(...kayitlar.map(k => k.zaman)), son = Math.max(Date.now() / 1000, ...kayitlar.map(k => k.zaman));
  return h('div', { class: 'liste' }, [...gruplar].map(([ad, l]) => {
    const svg = document.createElementNS(NS, 'svg'), yol = document.createElementNS(NS, 'path'), x = z => son === ilk ? 0 : (z - ilk) / (son - ilk) * 300, y = k => 38 - Math.min(100, k.kullanilan) * .36;
    // Kota değişene kadar aynı kalır: basamaklı çizgi.
    yol.setAttribute('d', l.map((k, i) => i ? `H${x(k.zaman).toFixed(1)}V${y(k).toFixed(1)}` : `M${x(k.zaman).toFixed(1)} ${y(k).toFixed(1)}`).join('') + 'H300');
    svg.setAttribute('viewBox', '0 0 300 40'); svg.setAttribute('class', 'kota-cizgi'); svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', cevir(`${ad}: en çok %${Math.max(...l.map(k => k.kullanilan))} kullanıldı`)); svg.append(yol);
    return h('div', { class: 'is' }, h('div', {}, h('strong', {}, ad), h('span', { class: 'soluk' }, `Şimdi %${l.at(-1).kullanilan} kullanıldı · en çok %${Math.max(...l.map(k => k.kullanilan))} · ${tarih(l[0].zaman)} tarihinden beri`)), svg);
  }));
}
function sifreBolumu() {
  const parola = (ad, ek) => h('input', { class: 'girdi', type: 'password', 'aria-label': ad, placeholder: ad, autocomplete: ek });
  const a = parola(d.sifreli ? 'Parola' : 'Yeni parola (en az 8 karakter)', d.sifreli ? 'current-password' : 'new-password'), b = parola('Parolayı yinele', 'new-password');
  return h('details', { class: 'kayit-kart', open: !!d.kayitAcik?.sifre, ontoggle: e => { (d.kayitAcik ||= {}).sifre = e.target.open; } },
    h('summary', {}, h('span', {}, d.sifreli ? 'Parola koruması açık' : 'Sohbetleri parolayla koru'), h('span', { class: 'kayit-ok', 'aria-hidden': 'true' }, '›')),
    h('div', { class: 'kayit-ic' },
      h('p', { class: 'soluk kucuk' }, d.sifreli ? 'Araçlar her açıldığında parola sorar. Kapatırsan sohbetler yeniden okunur biçimde saklanır.'
        : 'Mesajlar, yanıtlar, başlıklar ve taslaklar bu bilgisayarda şifreli saklanır. Ekli dosyalar, ekran görüntüleri, projedeki devir kartları ve asistanların kendi kayıtları şifrelenmez.'),
      d.sifreli ? null : h('p', { class: 'kayit-uyari kucuk' }, 'Parolayı unutursan sohbetler hiçbir şekilde geri getirilemez.'),
      h('div', { class: 'kayit-girdiler' }, a, d.sifreli ? null : b),
      h('div', { class: 'alan' }, h('button', { type: 'button', class: d.sifreli ? 'dugme tehlike' : 'dugme ana', onclick: dene(async () => {
        if (!d.sifreli && a.value !== b.value) throw new Error('Parolalar aynı değil.');
        const y = await iste(d.sifreli ? 'sifreleme_kapat' : 'sifreleme_ac', { parola: a.value });
        d.sifreli = !d.sifreli; d.denetim = null; ciz();
        uyar(!d.sifreli ? 'Parola koruması kapatıldı.' : y.yedekler.length ? `Parola koruması açıldı. Önceden alınmış ${y.yedekler.length} yedek hâlâ şifresiz: ${y.yedekler.join(', ')}` : 'Parola koruması açıldı.');
      }) }, d.sifreli ? 'Korumayı kapat' : 'Korumayı aç'))));
}
function yedekBolumu() {
  const yol = h('input', { class: 'girdi', 'aria-label': 'Yedek dosyası', placeholder: 'Yedek dosyasının yolu (.zip)' });
  return h('details', { class: 'kayit-kart', open: !!(d.kayitAcik?.yedek || d.yedekNot || d.yedekBekliyor), ontoggle: e => { (d.kayitAcik ||= {}).yedek = e.target.open; } },
    h('summary', {}, h('span', {}, 'Başka bilgisayara taşı'), h('span', { class: 'kayit-ok', 'aria-hidden': 'true' }, '›')),
    h('div', { class: 'kayit-ic' },
      h('p', { class: 'soluk kucuk' }, 'Sohbetler, ayarlar, proje listesi ve devir kartları tek dosyaya konur. Ekler ve ekran görüntüleri girmez. Dosya sohbetlerini içerir, kimseyle paylaşma.'),
      h('div', { class: 'kayit-yedek-al' },
        h('button', { type: 'button', class: 'dugme ana', onclick: dene(async () => { const y = await iste('yedek_al'); d.yedekNot = `Yedek hazır: ${y.yol}`; (d.kayitAcik ||= {}).yedek = true; ciz(); }) }, 'Yedek al')),
      h('div', { class: 'kayit-yedek-yukle' },
        yol,
        h('button', { type: 'button', class: 'dugme', onclick: dene(async () => {
          if (!(await onayla('Bu yedek sonraki açılışta şimdiki sohbetlerin, ayarların ve proje listesinin yerine geçsin mi? Şimdikilerin yedeği önce alınır.'))) return;
          const y = await iste('yedek_yukle', { yol: yol.value }); d.yedekNot = `${y.sohbet} sohbetlik yedek hazır. Araçlar’ı kapatıp açınca yüklenir.`; d.yedekBekliyor = true; (d.kayitAcik ||= {}).yedek = true; ciz();
        }) }, 'Yedeği yükle'),
        d.yedekBekliyor ? h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { await iste('yedek_vazgec'); d.yedekBekliyor = false; d.yedekNot = 'Yedek yüklenmeyecek.'; ciz(); }) }, 'Yüklemekten vazgeç') : null),
      d.yedekNot ? h('p', { class: 'kayit-not kucuk', role: 'status' }, d.yedekNot) : null));
}
function kilitEkrani() {
  const parola = h('input', { class: 'girdi', type: 'password', 'aria-label': 'Parola', placeholder: 'Parola', autocomplete: 'current-password' });
  document.body.classList.add('kilitli');
  el('baslik').textContent = cevir('Sohbetler kilitli'); el('alt').textContent = ''; el('yazma').hidden = true;
  el('icerik').replaceChildren(h('form', { class: 'kilit', onsubmit: e => { e.preventDefault(); dene(async () => { await iste('kilit_ac', { parola: parola.value }); document.body.classList.remove('kilitli'); await basla(); })(); } },
    h('h2', {}, 'Sohbetlerini açmak için parolanı yaz'), h('div', { class: 'alan' }, parola, h('button', { type: 'submit', class: 'dugme ana' }, 'Aç'))));
  parola.focus();
}

// Ayarlar > Sohbetler: Araçlar'daki sohbetleri bul, aç, adlandır, sil; asistanlardaki sohbetleri tara ve ekle.
function sohbetlerBolumu() {
  const v = d.sy ||= { ara: '', proje: '', sayfa: 1, secili: new Set(), duzenlenen: null };
  const kutu = h('div', { class: 'liste sohbet-yonetimi', id: 'sy-liste' });
  const ara = h('input', { type: 'search', class: 'girdi', id: 'sy-ara', placeholder: 'Sohbet başlığında ara', 'aria-label': 'Sohbet başlığında ara' });
  ara.value = v.ara; ara.oninput = () => { v.ara = ara.value; v.sayfa = 1; sohbetYonetimiCiz(); };
  const yollar = [...new Set(d.sohbetler.map(s => s.yol))];
  const proje = h('select', { 'aria-label': 'Proje', onchange: e => { v.proje = e.target.value; v.sayfa = 1; sohbetYonetimiCiz(); } },
    h('option', { value: '' }, 'Bütün projeler'), yollar.map(y => h('option', { value: y, selected: y === v.proje }, ham(projeAdi(y)))));
  sohbetYonetimiCiz(kutu);
  return h('section', { class: 'bolum' }, h('h2', {}, 'Sohbetler'),
    h('p', { class: 'soluk kucuk' }, 'Araçlar\'daki sohbetleri buradan bul, aç, yeniden adlandır ya da sil. Claude Code, Codex ve Antigravity\'de başlattığın sohbetleri tarayıp Araçlar\'a ekleyebilirsin.'),
    h('div', { class: 'alan' },
      h('button', { type: 'button', class: 'dugme ana', onclick: dene(disGecmisAc) }, 'Asistanlardaki sohbetleri tara ve ekle'),
      h('button', { type: 'button', class: 'dugme', disabled: !d.yol, title: d.yol ? null : 'Önce bir proje seç', onclick: () => yeni() }, 'Yeni sohbet')),
    h('div', { class: 'alan' }, ara, proje), kutu);
}
function sohbetYonetimiCiz(kutu = el('sy-liste')) {
  const v = d.sy;
  if (!v || !kutu) return;
  const dil = d.ayar.dil === 'en' ? 'en' : 'tr';
  const tarih = sn => sn ? new Date(sn * 1000).toLocaleString(dil, { dateStyle: 'medium', timeStyle: 'short' }) : '';
  const bulunan = d.sohbetler.filter(s => (!v.proje || s.yol === v.proje) && arama(s.baslik || '').includes(arama(v.ara.trim())));
  for (const no of [...v.secili]) if (!d.sohbetler.some(s => s.no === no)) v.secili.delete(no);
  const yenile = async () => { Object.assign(d, await iste('liste')); listeCiz(); sohbetYonetimiCiz(); };
  const satir = s => {
    const calisiyor = ['çalışıyor', 'bekliyor'].includes(s.hal);
    const sec = h('input', { type: 'checkbox', checked: v.secili.has(s.no), disabled: calisiyor, 'aria-label': cevir('Seç: ') + s.baslik,
      onchange: e => { if (e.target.checked) v.secili.add(s.no); else v.secili.delete(s.no); sohbetYonetimiCiz(); } });
    const alt = [projeAdi(s.yol), asistan(s.calisan || s.ajan).baslik, tarih(s.zaman)].filter(Boolean).join(' · ');
    if (v.duzenlenen === s.no) {
      const girdi = h('input', { type: 'text', class: 'girdi', value: s.baslik, 'aria-label': 'Yeni başlık', maxlength: '120' });
      const kaydet = dene(async () => { await iste('sohbet_adlandir', { no: s.no, baslik: girdi.value }); v.duzenlenen = null; await yenile(); });
      girdi.onkeydown = e => { if (e.key === 'Enter') kaydet(); if (e.key === 'Escape') { v.duzenlenen = null; sohbetYonetimiCiz(); } };
      setTimeout(() => { girdi.focus(); girdi.select(); });
      return h('div', { class: 'is sohbet-satir' }, sec, h('div', {}, girdi), h('div', { class: 'alan sohbet-eylem' },
        h('button', { type: 'button', class: 'dugme ana kucuk-dugme', onclick: kaydet }, 'Kaydet'),
        h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => { v.duzenlenen = null; sohbetYonetimiCiz(); } }, 'Vazgeç')));
    }
    return h('div', { class: 'is sohbet-satir' }, sec,
      h('div', {}, h('strong', { title: s.baslik }, ham(s.baslik)), h('span', { class: 'soluk' }, ham(alt))),
      h('div', { class: 'alan sohbet-eylem' },
        h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: dene(() => { ayarlarKapat(); return sohbetAc(s.no); }) }, 'Aç'),
        h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => { v.duzenlenen = s.no; sohbetYonetimiCiz(); } }, 'Yeniden adlandır'),
        h('button', { type: 'button', class: 'dugme kucuk-dugme', disabled: calisiyor, onclick: dene(async () => {
          if (!(await onayla(`“${s.baslik}” silinsin mi? Konuşma kaydı geri getirilemez, proje dosyaları değişmez.`))) return;
          await iste('sil', { no: s.no }); delete d.taslak[s.no]; v.secili.delete(s.no);
          if (d.no === s.no) Object.assign(d, { no: null, sohbet: null });
          await yenile();
        }) }, 'Sil')));
  };
  const secilebilir = bulunan.filter(s => !['çalışıyor', 'bekliyor'].includes(s.hal));
  const hepsi = secilebilir.length > 0 && secilebilir.every(s => v.secili.has(s.no));
  const toplu = h('div', { class: 'sohbet-toplu' },
    h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: hepsi, disabled: !secilebilir.length,
      onchange: e => { for (const s of secilebilir) if (e.target.checked) v.secili.add(s.no); else v.secili.delete(s.no); sohbetYonetimiCiz(); } }), 'Görünenlerin hepsini seç'),
    h('div', { class: 'sohbet-toplu-sag' },
      h('span', { class: 'soluk kucuk', role: 'status' }, cevir(`${bulunan.length} sohbet`) + (v.secili.size ? ' · ' + cevir(`${v.secili.size} seçili`) : '')),
      h('button', { type: 'button', class: 'dugme kucuk-dugme', disabled: !v.secili.size, onclick: dene(async () => {
        if (!(await onayla(`${v.secili.size} sohbet silinsin mi? Geri getirilemez. Proje dosyaları değişmez.`))) return;
        const secilen = [...v.secili];
        await iste('hepsini_sil', { secilen });
        for (const no of secilen) delete d.taslak[no];
        if (secilen.includes(d.no)) Object.assign(d, { no: null, sohbet: null });
        v.secili.clear(); await yenile();
      }) }, 'Seçilenleri sil')));
  const dilim = sayfaDilimi(bulunan, v.sayfa, 20);
  v.sayfa = dilim.sayfa;
  const sayfalama = sayfalamaCubugu(dilim, s => {
    v.sayfa = s; sohbetYonetimiCiz();
    const kap = kutu.closest?.('.ayar-govde');
    if (kap) kap.scrollTop = 0; else el('govde').scrollTop = 0;
  });
  kutu.replaceChildren(toplu, ...(dilim.ogeler.length ? dilim.ogeler.map(satir) : [h('p', { class: 'sohbet-bos' }, v.ara ? 'Aramaya uyan sohbet yok.' : 'Henüz sohbet yok.')]),
    ...(sayfalama ? [sayfalama] : []));
}
function mobilBolumu() {
  const kart = h('section', { class: 'bolum' });
  const baslik = h('h2', {}, 'Mobil erişim');
  const durum = h('p', { class: 'soluk kucuk', role: 'status' });
  const degistir = async ad => {
    clearTimeout(d.mobilZaman);
    const sira = d.mobilSira = (d.mobilSira || 0) + 1;
    if (ad !== 'mobil_durum') kart.replaceChildren(baslik, h('p', {}, 'Bekle…'));
    let bilgi;
    try {
      bilgi = await iste(ad);
    } catch (e) {
      if (sira !== d.mobilSira) return;
      // Tailscale'in etkinleştirme sayfası tıklanabilir olsun; başka adres bağlantıya dönüşmez.
      const link = e.message.match(/https:\/\/login\.tailscale\.com\/\S+/)?.[0];
      kart.replaceChildren(baslik, h('p', { class: 'hata' }, e.message),
        ...(link ? [h('a', { class: 'dugme', href: link, target: '_blank', rel: 'noopener noreferrer' }, 'Tailscale sayfasını aç')] : []),
        dugme(link ? 'Telefon bağla' : 'Tekrar dene', link ? 'mobil_ac' : 'mobil_durum'));
      return;
    }
    if (sira !== d.mobilSira || !kart.isConnected) return;
    const imza = JSON.stringify(bilgi);
    if (kart.dataset.durum !== imza || ad !== 'mobil_durum') {
      kart.dataset.durum = imza;
      if (bilgi.acik) {
        durum.textContent = cevir(bilgi.kod ? 'Telefonda adresi aç ve kodu 5 dakika içinde gir.' : 'Telefon bağlı. Oturum en fazla 8 saat sürer.');
        kart.replaceChildren(baslik, durum, h('code', {}, bilgi.adres),
          ...(bilgi.kod ? [h('strong', { class: 'mobil-kod' }, bilgi.kod)] : []), dugme('Mobil erişimi kapat', 'mobil_kapat'));
      } else {
        kart.replaceChildren(baslik, h('p', { class: 'soluk' }, 'Telefon ve bilgisayar aynı Tailscale ağında olmalı. Bilgisayarda pencere açıkken telefon sohbetleri görebilir, istek gönderebilir, onay verebilir ve işleri durdurabilir.'),
          dugme('Telefon bağla', 'mobil_ac'));
      }
    }
    if (bilgi.acik) d.mobilZaman = setTimeout(() => { if (kart.isConnected) degistir('mobil_durum'); }, 3000);
  };
  const dugme = (metin, ad) => h('button', { type: 'button', class: 'dugme', onclick: () => degistir(ad) }, metin);
  kart.append(baslik);
  if (typeof fetch !== 'undefined') degistir('mobil_durum');
  return kart;
}

function ayarlarCiz() {
  const modalda = !!(d.ayarAcik && el('ayar-icerik'));
  const hedef = modalda ? el('ayar-icerik') : el('icerik');
  if (!modalda) { el('baslik').textContent = cevir('Ayarlar'); el('alt').textContent = cevir('Bu bilgisayardaki bütün projeler için'); }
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
      sayi.textContent = cevir(ara.value ? (bulunan.size ? bulunan.size + ' model' : 'Eşleşme yok') : '');
    };
    const kaldirildi = o.model && !m.some(k => k.ad === o.model)
      ? h('p', { class: 'sorun kucuk' }, `Seçili model (${o.model}) artık listede yok; otomatik değiştirilmedi. Aşağıdan yeni model seç.`)
      : null;
    return h('div', { class: 'model-secimi' }, kaldirildi, ara, sec, sayi);
  };
  const yerelKart = a => {
    const modeller = modelListesi[a.ad], secili = d.ayar.asistan[a.ad]?.model || '';
    const srv = (d.servisler || []).find(s => s.ad === 'ollama');
    const durum = h('p', { class: 'soluk kucuk', role: 'status' },
      !a.kurulu ? 'Ollama kurulu değil.' : srv?.durum === 'uyari' ? srv.mesaj : srv?.durum === 'baslatiliyor' ? srv.mesaj :
        !modeller ? (srv?.durum === 'baslatildi' ? 'Ollama arka planda başlatıldı. Modelleri görmek için bağlantıyı kontrol et.' : 'Modelleri görmek için bağlantıyı kontrol et.') :
        modeller.length ? 'Yerel modeller hazır.' : 'İndirilmiş model bulunamadı.');
    const servisBaslat = a.kurulu && srv?.durum === 'uyari' ? h('button', { type: 'button', class: 'dugme', onclick: dene(async e => {
      e.target.disabled = true; durum.textContent = cevir('Arka planda başlatılıyor…');
      const y = await iste('servis_baslat', { ad: 'ollama' });
      d.servisler = y.servisler || d.servisler; servisUyariCiz();
      ayarYenile();
    }) }, 'Servisi başlat') : null;
    const yenile = h('button', { type: 'button', class: 'dugme', disabled: !a.kurulu, onclick: async () => {
      yenile.disabled = true; durum.textContent = cevir('Bakılıyor…');
      try {
        modelListesi[a.ad] = (await iste('modeller', { ajan: a.ad })).modeller;
        ayarYenile();
      } catch (e) { durum.textContent = e.message; if (!durum.isConnected) uyar(e.message); }
      finally { yenile.disabled = false; }
    } }, modeller ? 'Modelleri yenile' : 'Bağlantıyı kontrol et');
    const liste = [['', 'Akıllı seçim'], ...(modeller || []).map(m => [m.ad, m.baslik])];
    if (secili && !liste.some(([k]) => k === secili)) liste.push([secili, secili]);
    return h('section', { class: 'bolum' }, h('h2', {}, 'Yerel AI'),
      h('strong', {}, 'Ollama · 127.0.0.1'), durum,
      h('div', { class: 'alan' }, secim('Yerel model', secili, liste, model => yaz({ ajan: a.ad, model })), yenile, servisBaslat),
      h('p', { class: 'soluk' }, 'Yerel AI son turu özetler ve eksik kontrolleri belirtir. Komut çalıştıramaz, onay veremez.'),
      h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: !!d.ayar.yerel_gorev,
        onchange: dene(e => yaz({ yerel_gorev: e.target.checked })) }), 'Yerel AI doğrudan görev de alabilsin'),
      h('h3', {}, 'Kota devri'),
      h('p', { class: 'soluk kucuk' }, 'Tam otomatik modda kota dolarsa görev ve sohbet geçmişi uygun diğer asistana bir kez aktarılır. Yeni asistanın kotası kullanılır.'),
      h('div', { class: 'alan' }, d.asistanlar.filter(x => x.kurulu && x.modlar.includes('tam_otomatik')).map(x => h('span', { class: 'secenek' }, x.baslik))));
  };
  const tercih = (ad, alan) => h('div', { class: 'model-tercih' }, h('span', { class: 'tercih-adi' }, ad), alan);
  const satirlar = d.asistanlar.filter(a => !a.yerel).map(a => {
    const x = (d.durumlar || []).find(k => k.ad === a.ad), o = d.ayar.asistan[a.ad] || {}, m = modelListesi[a.ad];
    const k = kotaKurali(a.ad);
    const durum = !d.durumlar ? 'Bakılıyor…' : !x?.kurulu ? 'CLI bulunamadı' :
      x.calisiyor === false ? 'CLI bulundu, sürüm denetimi başarısız' : x.surum ? `Kurulu · ${x.surum}${x.deneysel ? ' · deneysel, gerçek sürümle denenmedi' : x.surum === x.denenen ? '' : ` · izinler ${x.denenen} sürümünde denendi`}` : 'Kurulu';
    const modeller = [['', 'Varsayılan model'], ...(m || []).map(k => [k.ad, k.baslik])];
    if (o.model && !m?.some(k => k.ad === o.model)) {
      modeller.push([o.model, o.model + (m?.length ? ' (listede yok)' : '')]);
    }
    const esikler = [['0', 'Kota uyarısı kapalı'], ...[10, 20, 30, 40, 50].map(n => [String(n), '%' + n])];
    if (!esikler.some(([v]) => Number(v) === k.esik)) esikler.push([String(k.esik), '%' + k.esik]);
    const davranisSec = secim(`${a.baslik} eşik sonrası davranış`, k.davranis,
      [['uyar', 'Yalnızca uyar'], ['oner', 'Sor ve asistan öner'], ['dur', 'Gönderimi engelle']],
      kota_davranis => yaz({ ajan: a.ad, kota_davranis }));
    davranisSec.disabled = k.esik === 0;
    const yenile = h('button', { type: 'button', class: 'model-yenile', onclick: dene(async e => {
      e.target.disabled = true;
      e.target.textContent = cevir('Soruluyor…');
      try { modelListesi[a.ad] = (await iste('modeller', { ajan: a.ad })).modeller; }
      finally { ciz(); }
    }) }, m ? 'Modelleri yenile' : 'Modelleri göster');
    return h('div', { class: 'model-satir' },
      h('div', { class: 'model-ad' }, rozet(a.ad), h('strong', {}, a.baslik),
        h('span', { class: x?.calisiyor ? 'kurulu' : 'soluk' }, durum), x?.kurulu && yenile),
      h('div', { class: 'model-tercihler' },
        x?.kurulu && tercih('Model', modelSec(a, o, m, modeller)),
        x?.kurulu && x.eforlar.length > 0 ? tercih('Düşünme düzeyi', secim(`${a.baslik} düşünme düzeyi`, o.efor || '',
          [['', 'Varsayılan'], ...x.eforlar.map(k => [k, k])], efor => yaz({ ajan: a.ad, model: o.model, efor }))) : null,
        tercih('Düşük kota eşiği', secim(`${a.baslik} düşük kota eşiği`, String(k.esik), esikler, v => yaz({ ajan: a.ad, kota_esik: Number(v) }))),
        tercih('Eşiğe gelince', davranisSec)));
  });
  const odakta = document.activeElement?.id === 'ayar-ara';
  const imlec = document.activeElement?.selectionStart;
  const ara = h('input', { id: 'ayar-ara', type: 'search', class: 'girdi', placeholder: 'Ayarlarda ara', 'aria-label': 'Ayarlarda ara' });
  ara.value = d.ayarArama || '';
  const sonuc = h('span', { class: 'kucuk soluk', role: 'status' });
  const gezin = h('nav', { class: 'ayar-gezin', 'aria-label': 'Ayarlar' },
    h('div', { class: 'ayar-bul' }, simge('ara'), ara), sonuc);
  const bolumlerListesi = [
    h('section', { class: 'bolum', 'data-grup': 'Asistanlar' }, h('h2', {}, 'Asistanlar'), h('div', { class: 'liste' }, satirlar)),
    ...d.asistanlar.filter(a => a.yerel).map(a => { const s = yerelKart(a); s.setAttribute('data-grup', 'Asistanlar'); return s; }),
    (() => { const s = mobilBolumu(); s.setAttribute('data-grup', 'Tercihler'); return s; })(),
    (() => { const s = sohbetlerBolumu(); s.setAttribute('data-grup', 'Tercihler'); return s; })(),
    h('section', { class: 'bolum', 'data-grup': 'Tercihler' }, h('h2', {}, 'Görünüm'),
      h('div', { class: 'gorunum-liste ayar-liste' },
        h('div', { class: 'ayar-satir dikey' }, h('span', {}, 'Renk teması'),
          h('div', { class: 'tema-kartlari', role: 'group', 'aria-label': 'Tema' }, TEMALAR.map(([k, b, , renkler]) => {
            const ad = b.replace(/^Tema:\s*/, '');
            return h('button', { type: 'button', class: 'tema-kart', 'aria-pressed': String(temaOku() === k),
              onclick: () => { temaUygula(k); ayarlarCiz(); } },
              h('span', { class: 'tema-onizle', 'aria-hidden': 'true' }, renkler.map(r => {
                const n = h('span', { class: 'tema-renk' }); n.style.background = r; return n;
              })), ad);
          }))),
        h('div', { class: 'ayar-satir dikey' }, h('span', {}, 'Vurgu rengi'),
          h('div', { class: 'vurgu-secici', role: 'group', 'aria-label': 'Vurgu rengi' }, VURGULAR.map(([k, ad, renk]) => {
            const nokta = renk ? h('span', { class: 'vurgu-nokta', 'aria-hidden': 'true' }) : null;
            if (nokta) nokta.style.background = renk;
            return h('button', { type: 'button', class: 'vurgu-dugme', 'aria-pressed': String(vurguOku() === k),
              onclick: () => { vurguUygula(k); ayarlarCiz(); } }, nokta, ad);
          }))),
        h('div', { class: 'ayar-satir' }, h('span', {}, 'Yazı boyu'), secim('Yazı boyu', d.ayar.gorunum?.yazi || 'normal', [['kucuk', 'Yazı: Küçük'], ['normal', 'Yazı: Normal'], ['buyuk', 'Yazı: Büyük']], yazi => yaz({ gorunum: { yazi } }))),
        h('div', { class: 'ayar-satir' }, h('span', {}, 'Satır aralığı'), secim('Satır aralığı', d.ayar.gorunum?.satir || 'normal', [['sikisik', 'Satır: Sıkışık'], ['normal', 'Satır: Normal'], ['rahat', 'Satır: Rahat']], satir => yaz({ gorunum: { satir } }))),
        h('div', { class: 'ayar-satir' }, h('span', {}, 'Dil'), secim('Dil', d.ayar.dil || 'tr', [['tr', 'Türkçe'], ['en', 'English']], async dil => { await yaz({ dil }); dilUygula(); ciz(); })),
        h('div', { class: 'ayar-satir' }, h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: !!d.ayar.gorunum?.karsitlik, onchange: dene(e => yaz({ gorunum: { karsitlik: e.target.checked } })) }), 'Yüksek karşıtlık')),
        h('div', { class: 'ayar-satir' }, h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: !!d.ayar.bildirim, onchange: dene(async e => {
          const acik = e.target.checked;
          if (acik && typeof Notification !== 'undefined' && Notification.permission === 'default') {
            try { Promise.resolve(Notification.requestPermission()).catch(() => {}); } catch {}
          }
          await yaz({ bildirim: acik });
        }) }), 'Masaüstü bildirimi')),
        h('div', { class: 'ayar-satir' }, h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: !!d.ayar.kota_bildirim, onchange: dene(async e => {
          const acik = e.target.checked;
          if (acik && typeof Notification !== 'undefined' && Notification.permission === 'default') {
            try { Promise.resolve(Notification.requestPermission()).catch(() => {}); } catch {}
          }
          await yaz({ kota_bildirim: acik, ...(acik ? { bildirim: true } : {}) });
        }) }), 'Kota yenilenince bildir')),
        d.windows ? h('div', { class: 'ayar-satir' }, h('label', { class: 'secenek', title: 'Pencereyi kapatınca Araçlar saatin yanındaki simgede çalışmayı sürdürür' }, h('input', { type: 'checkbox', checked: !!d.ayar.tepsi, onchange: dene(e => yaz({ tepsi: e.target.checked })) }), 'Pencere kapanınca simge olarak çalış')) : null)),
    h('section', { class: 'bolum' }, h('h2', {}, 'Kayıtlı istemler'),
      (d.ayar.istemler || []).length
        ? h('div', { class: 'liste' }, d.ayar.istemler.map(x => h('div', { class: 'is' }, h('div', {}, h('strong', {}, x.ad), h('span', { class: 'soluk' }, x.metin.slice(0, 80))),
            h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: dene(async () => { d.ayar.istemler = (await iste('istem_yaz', { ad: x.ad, sil: true })).istemler; ciz(); }) }, 'Sil'))))
        : h('p', { class: 'soluk kucuk' }, 'Henüz kayıtlı istem yok.'),
      h('div', { class: 'alan' },
        h('button', { type: 'button', class: 'dugme', onclick: dene(async () => {
          const ad = prompt(cevir('İstem adı:')); if (!ad) return;
          const metin = prompt(cevir('İstem metni:')); if (!metin) return;
          d.ayar.istemler = (await iste('istem_yaz', { ad, metin })).istemler; ciz();
        }) }, 'Yeni istem ekle'))),
    h('section', { class: 'bolum', 'data-grup': 'Asistanlar' }, h('h2', {}, 'Otomatik onay'),
      h('label', { class: 'secenek' }, h('input', { type: 'checkbox', checked: !!d.ayar.oto_onay, onchange: dene(e => yaz({ oto_onay: e.target.checked })) }), 'Sıradan adımları sormadan geçir'),
      h('p', { class: 'soluk kucuk' }, d.ayar.oto_onay
        ? 'Açık: proje içindeki dosya değişiklikleri ve sıradan komutlar sormadan geçer. Silme, proje dışı, push ya da yayın, sır dosyaları ve başka işin dosyası yine onayını bekler. Her karar İzin geçmişi’nde “otomatik” diye görünür.'
        : 'Kapalı: her değişiklik ve komut için onayın beklenir. Açarsan sıradan adımlar sormadan geçer, riskli adımlar yine sana kalır.')),
    h('section', { class: 'bolum', 'data-grup': 'Asistanlar' }, h('h2', {}, 'Yeni sohbetin modu'), h('div', {}, secim('Yeni sohbetin modu', d.ayar.mod, d.modlar.filter(m => !['otomatik', 'tam_otomatik'].includes(m.ad)).map(m => [m.ad, m.baslik]), mod => yaz({ mod }))),
      h('p', { class: 'soluk kucuk' }, 'Otomatik varsayılan yapılamaz, her sohbette ayrıca seçilir.')),
    h('section', { class: 'bolum', 'data-grup': 'Sistem' }, h('h2', {}, 'Denetim'),
      h('div', { class: 'denetim-liste' }, [
        ['baglanti', 'Bağlantıları denetle', denetimAc('baglanti')],
        ['doktor', 'Kurulum sağlığı', denetimAc('doktor')],
        ['kota', 'Kota geçmişi', denetimAc('kota')],
        ['izin', 'İzin geçmişi', denetimAc('izin')],
        ['iptal', 'Verilen izinleri iptal et', dene(async () => {
          if (d.denetim?.tur === 'iptal') { d.denetim = null; ayarYenile(); return; }
          if (!(await onayla('Açık sohbetlerde verilen izinler unutulsun mu? Çalışan sohbetler etkilenmez, konuşmalar kalır.'))) return;
          await iste('gecici_izinleri_iptal'); d.denetim = { tur: 'iptal', metin: 'İzinler unutuldu. Asistanlar yeniden soracak.' }; ciz();
        })],
        ['hata', 'Hata raporu hazırla', denetimAc('hata')],
        ['kayip', 'Taşınan projeyi bağla', denetimAc('kayip')],
      ].map(([tur, ad, is]) => {
        const acik = d.denetim?.tur === tur;
        return h('div', { class: 'denetim-oge' + (acik ? ' acik' : '') },
          h('button', { type: 'button', class: 'dugme denetim-dugme', 'aria-expanded': String(acik), onclick: is },
            ad, h('span', { class: 'denetim-ok', 'aria-hidden': 'true' }, '›')),
          acik ? h('div', { class: 'denetim-sonuc' }, denetimCiz()) : null);
      }))),
    bakimBolumu(),
    kurulumBolumu(),
    h('section', { class: 'bolum kayitlar-bolum' }, h('h2', {}, 'Kayıtlar'), h('p', { class: 'soluk kucuk' }, (d.sifreli ? 'Sohbetler bu bilgisayarda parolayla şifreli saklanır.' : 'Sohbetler bu bilgisayarda şifrelenmeden saklanır.') + ' Tek bir sohbeti ⋯ menüsünden silebilirsin.'),
      h('div', { class: 'ayar-satir' },
        h('div', { class: 'kayit-etiket' }, h('span', {}, 'Saklama süresi'), h('small', { class: 'soluk' }, 'Süresi dolan eski sohbetler açılışta temizlenir.')),
        secim('Saklama süresi', String(d.ayar.saklama_gun || 0),
          [['0', 'Saklama: Sınırsız'], ['7', 'Saklama: 7 gün'], ['30', 'Saklama: 30 gün'], ['90', 'Saklama: 90 gün'], ['365', 'Saklama: 365 gün']],
          async v => {
            const gun = Number(v), esik = Date.now() / 1000 - gun * 86400;
            const n = gun ? (await iste('liste')).sohbetler.filter(s => !s.calisan && s.zaman && s.zaman < esik).length : 0;
            if (gun && !(await onayla(`${gun} günden uzun süredir yazılmayan sohbetler şimdi (${n} sohbet) ve her açılışta silinsin mi? Geri getirilemez. Proje dosyaları değişmez.`))) return ciz();
            await yaz({ saklama_gun: gun });
            Object.assign(d, await iste('liste')); ciz();
          })),
      h('div', { class: 'ayar-satir kayit-sil-satir' },
        h('button', { type: 'button', class: 'dugme tehlike', disabled: !d.sohbetler.length, onclick: dene(async () => {
          const sec = (await iste('liste')).sohbetler.filter(s => !s.calisan);
          if (!sec.length) return uyar('Silinebilecek sohbet yok.');
          if (!(await onayla(`${new Set(sec.map(s => s.yol)).size} projeden ${sec.length} sohbet silinsin mi? Geri getirilemez. Çalışan sohbetler ve proje dosyaları korunur.`))) return;
          await iste('hepsini_sil', { secilen: sec.map(s => s.no) });
          for (const s of sec) delete d.taslak[s.no];
          Object.assign(d, { no: null, sohbet: null }, await iste('liste')); taslakYukle(); ciz();
        }) }, 'Bütün sohbetleri sil'),
        h('div', { class: 'kayit-etiket' }, h('span', {}, 'Geçmişi temizle'), h('small', { class: 'soluk' }, 'Çalışan sohbetler ve proje dosyaları korunur.'))),
      sifreBolumu(), yedekBolumu())];
  const kayitBolumu = bolumlerListesi.at(-1);
  kayitBolumu.setAttribute('data-grup', 'Sistem');
  const istemBolumu = bolumlerListesi.find(s => s.querySelector?.('h2')?.textContent === cevir('Kayıtlı istemler'));
  if (istemBolumu) istemBolumu.setAttribute('data-grup', 'Tercihler');
  const eskiKaydir = modalda ? (hedef.querySelector?.('.ayar-govde')?.scrollTop || 0) : 0;
  const govdeKutu = modalda ? h('div', { class: 'ayar-govde' },
    h('div', { class: 'ayar-ust-bar' },
      h('button', { type: 'button', class: 'simge ayar-kapat', 'aria-label': 'Ayarları kapat', onclick: ayarlarKapat }, '×')),
    d.yeniSurum ? h('p', { class: 'sorun' }, d.yeniSurum) : null, ...bolumlerListesi) : null;
  if (modalda) hedef.replaceChildren(gezin, govdeKutu);
  else hedef.replaceChildren(gezin, d.yeniSurum ? h('p', { class: 'sorun' }, d.yeniSurum) : '', ...bolumlerListesi);
  if (modalda && govdeKutu && eskiKaydir) govdeKutu.scrollTop = eskiKaydir;
  const bolumler = [...((modalda ? govdeKutu : hedef).querySelectorAll?.(':scope > section') || [])];
  const sade = s => arama(s).normalize('NFD').replace(/\p{M}/gu, '');
  const sekmeler = h('div', { class: 'ayar-sekmeler' });
  gezin.append(sekmeler);
  const simgeler = ['ajanlar', ...d.asistanlar.filter(a => a.yerel).map(() => 'kutu'), 'telefon', 'gecmis', 'gunes', 'liste', 'kalkan', 'ayar', 'ara', 'klasor'];
  const dugmeler = bolumler.map((b, i) => h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => {
    d.ayarBolum = i; ara.value = ''; goster();
    if (modalda && govdeKutu) govdeKutu.scrollTop = 0; else el('govde').scrollTop = 0;
    dugmeler[i].scrollIntoView({ block: 'nearest', inline: 'nearest' });
  } }, simge(simgeler[i] || 'ayar'), b.querySelector('h2').textContent));
  if (modalda && bolumler.length) {
    const gruplar = [['Tercihler', []], ['Asistanlar', []], ['Sistem', []]];
    bolumler.forEach((b, i) => {
      const g = b.getAttribute?.('data-grup') || 'Sistem';
      const hedefGrup = gruplar.find(([ad]) => ad === g) || gruplar[2];
      hedefGrup[1].push(dugmeler[i]);
    });
    for (const [ad, liste] of gruplar) {
      if (liste.length) sekmeler.append(h('div', { class: 'ayar-grup-baslik' }, ad), ...liste);
    }
  } else {
    sekmeler.append(...dugmeler);
  }
  function goster() {
    d.ayarArama = ara.value;
    const sorgu = sade(ara.value.trim());
    let adet = 0;
    bolumler.forEach((b, i) => {
      const secili = i === (d.ayarBolum || 0);
      const etiketler = [...b.querySelectorAll('h2, label, button, strong, select, .tercih-adi, [aria-label]')]
        .map(x => x.textContent + ' ' + (x.getAttribute('aria-label') || '')).join(' ');
      b.hidden = sorgu ? !sade(etiketler).includes(sorgu) : !secili;
      if (!b.hidden) adet++;
      dugmeler[i].setAttribute('aria-pressed', String(sorgu ? !b.hidden : secili));
    });
    sonuc.textContent = !sorgu ? '' : adet ? cevir('Bulunan bölüm') + ' · ' + adet : cevir('Eşleşme yok');
  }
  ara.oninput = goster;
  goster();
  if (odakta) { ara.focus({ preventScroll: true }); ara.setSelectionRange(imlec, imlec); }
}

// --- işlemler ---
function gonderDurumu() {  // boşken soluk; yine de tıklanabilir (boş gönderim zaten bir şey yapmaz)
  el('gonder').classList?.toggle('bos', !canli() && !el('mesaj').value.trim() && !d.skill && !ekler().length);
}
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

async function sohbetAc(no, hedefTur = null) {
  ayarlarKapat();
  const s = await iste('sohbet', { no });
  duzenleKapat();
  taslakSakla();
  oynatDur(); Object.assign(d, { no, sohbet: s, ajan: s.ajan, mod: s.mod, rol: s.rol, yol: s.yol, ekran: 'sohbet', oynat: null, testCalisiyor: null });
  const sira = hedefTur ? s.turlar.findIndex(t => t.no === hedefTur) : -1;
  d.gorunenSinir = sira < 0 ? 80 : Math.max(80, s.turlar.length - sira);
  d.skill = null; soruKapat();
  if (s.kota.length) d.kotalar[s.ajan] = s.kota;
  document.body.classList.remove('yan-acik');
  taslakYukle(); ciz(true); boyutla(); el('mesaj').focus();
  if (s.turlar.at(-1)?.ajan !== d.ajan) ozetYukle(no);
  durumYukle();
}
function yeni() {
  ayarlarKapat();
  duzenleKapat(); taslakSakla();
  Object.assign(d, { no: null, sohbet: null, rol: '', ekran: 'sohbet', oynat: null, mod: asistan(d.ajan).modlar.includes(d.ayar.mod) ? d.ayar.mod : 'sor', skill: null });
  soruKapat(); bekleyenYukle();
  if (!asistan(d.ajan).kurulu || !gorevAlir(asistan(d.ajan))) d.ajan = (gorevAjanlari().find(a => a.kurulu) || d.asistanlar[0]).ad;
  document.body.classList.remove('yan-acik');
  uyar(); taslakYukle(); ciz(); boyutla(); el('mesaj').focus();
}
async function tazele() {
  if (!d.no) return;
  const no = d.no, s = await iste('sohbet', { no });
  if (d.no !== no || s.olayNo < d.sohbet?.olayNo) return;
  if (s.ajan !== d.sohbet?.ajan && s.mod === 'tam_otomatik') {
    Object.assign(d, { ajan: s.ajan, mod: s.mod, skill: null, ozet: null });
  }
  d.sohbet = s;
  if (!canli()) durumYukle();
  if (d.ekran === 'sohbet') ciz();
}
function duzenleAc(t) {
  d.duzenle = { no: d.no, tur: t.no, onceki: d.duzenle ? d.duzenle.onceki : el('mesaj').value };
  el('mesaj').value = t.mesaj;
  taslakSakla(); boyutla(); yazmaCiz(); el('mesaj').focus();
}
function duzenleKapat() {
  if (!d.duzenle) return;
  el('mesaj').value = d.duzenle.onceki; d.duzenle = null;
  taslakSakla(); boyutla(); yazmaCiz();
}
async function duzenleGonder(mesaj, ek = {}) {
  if (gonderiliyor) return;
  const { no, tur } = d.duzenle;
  gonderiliyor = true;
  let y;
  try { y = await iste('duzenle_gonder', { no, tur_no: tur, yeni_mesaj: mesaj, ...ek }); }
  finally { gonderiliyor = false; }
  if (d.no !== no || !d.duzenle) return;
  if (y.sor) {
    const secenekler = y.sor.secenekler.filter(([k]) => !k.startsWith('ajan:'));
    return sor({ ...y.sor, secenekler }, secim => duzenleGonder(mesaj, { ...ek, ...(y.sor.tur === 'kota' ? { kota_onay: true } : y.sor.tur === 'sizma' ? { sizma_onay: true } : { yer: secim }) }));
  }
  soruKapat(); duzenleKapat();
  Object.assign(d, await iste('liste')); await sohbetAc(y.no);
}
async function gonder(mesaj, ek = {}) {
  if (canli()) throw new Error('Asistan hâlâ çalışıyor. Önce durdur ya da bitmesini bekle.');
  if (gonderiliyor) return;
  const ad = d.no || d.yol;
  const eklenen = ekler(), kimlikler = eklenen.map(x => x.id);
  if (asistan(d.ajan).yerel && eklenen.some(e => e.gorsel)) throw new Error(cevir('Yerel AI yalnızca metin destekler.'));
  const anahtar = JSON.stringify([ad, mesaj, d.skill, d.ajan, d.mod, kimlikler]);
  if (d.sonIstek?.anahtar !== anahtar) {
    const taslak = d.taslak[ad];
    const id = taslak?.metin.trim() === mesaj && taslak.istek ? taslak.istek : crypto.randomUUID();
    d.sonIstek = { anahtar, id };
  }
  const veri = { mesaj, no: d.no, yol: d.yol, ajan: d.ajan, mod: d.mod, rol: d.rol, skill: d.skill, ...(kimlikler.length ? { ekler: kimlikler } : {}), ...ek, istek: d.sonIstek.id };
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
    return gonder(mesaj, { ...ek, ...(y.sor.tur === 'sizma' ? { sizma_onay: true } : { yer: secim }) });
  });
  for (const x of eklenen.splice(0, kimlikler.length)) if (x.url) URL.revokeObjectURL(x.url);
  soruKapat(); d.skill = null; el('taslak-bilgi').hidden = true;
  if (ek.yer === 'kopya') d.projeler = (await iste('acilis')).projeler;
  await gonderildi(y.no, veri.istek);
  d.sonIstek = null;
}
async function gecisiDogrula(ajan) {
  if (d.no && asistan(d.ajan).yerel && !asistan(ajan).yerel &&
      !(await onayla('Yerel sohbetin geçmişi seçilen asistana aktarılabilir. Devam edilsin mi?'))) {
    throw new Error(cevir('Geçiş iptal edildi.'));
  }
}
async function incele(ajan, olcut) {
  await gecisiDogrula(ajan);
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
  await gecisiDogrula(ajan);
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
const MENULER = { ajan: 'ajan-menu', mod: 'mod-menu', proje: 'proje-menu', mesaj: 'skill-menu', ekle: 'baglam-menu' };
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
// --- aynı soruyu birkaç asistana sorma ---
function cokluMenu() {
  const kurulu = gorevAjanlari().filter(a => a.kurulu);
  if (d.no || kurulu.length < 2) return [];
  const hakem = h('select', { 'aria-label': 'Hakem' }, h('option', { value: '' }, 'Hakem yok'), kurulu.map(a => h('option', { value: a.ad }, `Hakem: ${a.baslik}`)));
  return [h('div', { class: 'menu-satiri coklu' }, h('strong', {}, 'Hepsine sor'), h('small', { class: 'soluk' }, 'Yazdığın soruyu kurulu bütün asistanlar yanıtlar, dosya değişmez. Hakem yanıtları karşılaştırır. Her biri kendi kotasını harcar.'),
    h('div', { class: 'alan' }, hakem, h('button', { type: 'button', class: 'dugme', onclick: dene(async () => {
      const mesaj = el('mesaj').value.trim();
      if (!mesaj) { menuKapat(); el('mesaj').focus(); throw new Error('Önce sorunu yaz, sonra buradan hepsine gönder.'); }
      if (ekler().length) throw new Error('Hepsine sorarken dosya eklenemez. Ekleri kaldır.');
      menuKapat(); await sira;
      const y = await iste('coklu_sor', { mesaj, yol: d.yol, hakem: hakem.value || null });
      el('mesaj').value = ''; taslakSakla(); Object.assign(d, await iste('liste')); await sohbetAc(y.no);
    }) }, 'Sor')))];
}
// --- yazarken: benzer işler ve uzun konuşma uyarısı ---
let taslakZaman = null;
function taslakBilgi() {
  clearTimeout(taslakZaman);
  const mesaj = el('mesaj').value.trim(), no = d.no, yol = d.yol;
  if (mesaj.length < 12) { el('taslak-bilgi').hidden = true; return; }
  taslakZaman = setTimeout(async () => {
    try {
      const y = await iste('taslak_bilgi', { mesaj, no });
      if (d.no !== no || d.yol !== yol || el('mesaj').value.trim() !== mesaj) return;
      const ic = [];
      if (y.token >= 1000) ic.push(h('span', { title: 'Yaklaşık değer. Asistanın okuyacağı dosyalar buna eklenir.' }, `Bu istek konuşmayla birlikte yaklaşık ${(y.token / 1000).toFixed(y.token < 10000 ? 1 : 0)} bin token`));
      if (y.benzer.length) ic.push(h('span', {}, 'Benzer iş:'), ...y.benzer.map(b => h('button', { type: 'button', class: 'baglanti', title: b.yol, onclick: dene(() => sohbetAc(b.no)) }, ham(b.baslik))));
      el('taslak-bilgi').replaceChildren(...ic); el('taslak-bilgi').hidden = !ic.length || d.ekran !== 'sohbet';
    } catch { /* bilgi olmadan da yazılabilir */ }
  }, 700);
}

const menuOgesi = (baslik, alt, secili, is, ek = {}) => h('button', { type: 'button', 'aria-pressed': String(secili), disabled: !!ek.kapali, onclick: () => { menuKapat(); dene(is)(); } },
  ek.on || null, h('span', {}, h('strong', {}, baslik), h('small', {}, alt)), secili ? simge('tamam') : null);

let ajanMenuAcikModel = null;
function ajanMenuCiz() {
  const menu = el('ajan-menu');
  if (!menu) return;
  const guncelAjan = asistan(d.ajan);
  const ajanKotalar = (d.kotalar[d.ajan] || []).filter(guncelKota);
  const ust = h('div', { class: 'menu-baslik-satir' },
    h('span', { class: 'menu-baslik-yazi' }, 'Asistan ve Model'),
    h('button', { type: 'button', class: 'menu-ikon-dugme', 'aria-label': 'Yenile', title: 'Modelleri ve kotaları yenile', onclick: dene(async e => {
      e.stopPropagation();
      const b = e.currentTarget; b.setAttribute('aria-busy', 'true');
      try {
        const hedef = ajanMenuAcikModel || d.ajan;
        await asistanlariTara();
        await Promise.all([
          asistan(hedef).kurulu && iste('modeller', { ajan: hedef }).then(y => { modelListesi[hedef] = y.modeller; }),
          iste('kota_yenile').then(async () => { d.kotalar = (await iste('acilis')).kotalar || d.kotalar; }),
        ]);
        yazmaCiz();
        if (!menu.hidden) ajanMenuCiz();
      } finally { b.removeAttribute('aria-busy'); }
    }) }, simge('yenile')));

  const satirlar = gorevAjanlari().flatMap(a => {
    const baska = d.sohbetler.some(s => s.calisan === a.ad && s.no !== d.no);
    const secili = a.ad === d.ajan;
    const o = d.ayar?.asistan?.[a.ad] || {};
    const durum = (d.durumlar || []).find(x => x.ad === a.ad);
    const eforlar = durum?.eforlar || [];
    const acikAlt = ajanMenuAcikModel === a.ad;
    const modelAd = o.model ? o.model.split('/').pop() : (a.yerel ? cevir('Akıllı seçim') : '');
    const altMetin = [modelAd, o.efor, !a.kurulu ? cevir('CLI bulunamadı') : baska ? cevir('Çalışıyor') : ''].filter(Boolean).join(' · ');
    const anaRow = h('div', { class: 'ajan-menu-satir' + (secili ? ' secili' : '') },
      h('button', { type: 'button', class: 'ajan-menu-ana', 'aria-pressed': String(secili), disabled: !a.kurulu && !secili,
        onclick: () => { menuKapat(); dene(() => sec(a.ad, d.mod))(); } },
        rozet(a.ad),
        h('span', { class: 'ajan-menu-ad' },
          h('strong', {}, ham(a.baslik)),
          altMetin ? h('small', { class: 'soluk' }, ham(altMetin)) : null),
        secili ? simge('tamam') : null),
      a.kurulu ? h('button', { type: 'button', class: 'ajan-menu-ok' + (acikAlt ? ' acik' : ''), 'aria-expanded': String(acikAlt),
        'aria-label': cevir(`${a.baslik} modelleri`), title: cevir('Model ve düşünme düzeyi seç'),
        onclick: dene(async e => {
          e.stopPropagation();
          ajanMenuAcikModel = acikAlt ? null : a.ad;
          ajanMenuCiz();
          if (!acikAlt && !d.durumlar) {
            await asistanlariTara();
            if (!menu.hidden && ajanMenuAcikModel === a.ad) ajanMenuCiz();
          }
          if (!acikAlt && !modelListesi[a.ad]) {
            try { modelListesi[a.ad] = (await iste('modeller', { ajan: a.ad })).modeller || []; } catch { modelListesi[a.ad] = []; }
            if (!menu.hidden && ajanMenuAcikModel === a.ad) ajanMenuCiz();
          }
        }) }, '›') : null);
    if (!acikAlt) return [anaRow];
    const mListe = modelListesi[a.ad];
    const modelSec = async (yeniModel, yeniEfor) => {
      d.ayar = await iste('ayar_yaz', { ajan: a.ad, model: yeniModel, ...(yeniEfor !== undefined ? { efor: yeniEfor } : {}) });
      if (a.ad !== d.ajan) await sec(a.ad, d.mod);
      else yazmaCiz();
      tost(cevir(`${a.baslik}: ${yeniModel || cevir('Varsayılan model')}`));
      ajanMenuCiz();
    };
    const altKutu = h('div', { class: 'ajan-model-alt' },
      !mListe ? h('p', { class: 'soluk kucuk' }, 'Modelleri yükleniyor…') :
        h('div', { class: 'ajan-model-listesi' },
          h('button', { type: 'button', class: 'ajan-model-oge' + (!o.model ? ' aktif' : ''), onclick: dene(() => modelSec('', o.efor)) },
            h('span', {}, a.yerel ? 'Akıllı seçim' : 'Varsayılan model'), !o.model ? simge('tamam') : null),
          mListe.map(m => h('button', { type: 'button', class: 'ajan-model-oge' + (o.model === m.ad ? ' aktif' : ''),
            onclick: dene(() => modelSec(m.ad, o.efor)) },
            h('span', { title: m.ad }, ham(m.baslik || m.ad)), o.model === m.ad ? simge('tamam') : null))),
      eforlar.length ? h('div', { class: 'ajan-efor-satir' },
        h('span', { class: 'soluk kucuk' }, 'Düşünme'),
        h('div', { class: 'ajan-efor-cipler' },
          [['', 'Varsayılan'], ...eforlar.map(ef => [ef, ef])].map(([val, ad]) =>
            h('button', { type: 'button', class: 'ajan-efor-cip', 'aria-pressed': String((o.efor || '') === val),
              onclick: dene(() => modelSec(o.model || '', val)) }, ham(ad))))) : null);
    return [anaRow, altKutu];
  });

  const kullanimSatir = h('button', { type: 'button', class: 'menu-eylem-satir', onclick: () => { menuKapat(); kullanimAc(); } },
    simge('hiz'), h('span', {}, 'Kullanımı gör'), h('span', { class: 'menu-sag-ok', 'aria-hidden': 'true' }, '›'));
  const altKart = h('div', { class: 'menu-alt-kart' },
    h('div', { class: 'menu-alt-bilgi' },
      h('strong', {}, ham(guncelAjan.baslik)),
      h('small', { class: 'soluk' }, ham(ajanKotalar.length ? kotaMetni(ajanKotalar) : cevir('Kota bilgisi yok')))),
    h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => { menuKapat(); ayarlarAc(); } }, 'Ayarlar'));

  menu.replaceChildren(ust, ...satirlar, ...cokluMenu(), h('div', { class: 'menu-ayirici' }), kullanimSatir, altKart);
}
el('ajan').onclick = () => {
  const menu = el('ajan-menu');
  const acik = !menu.hidden;
  menuKapat();
  if (acik) { ajanMenuAcikModel = null; return; }
  ajanMenuCiz();
  menu.hidden = false;
  el('ajan').setAttribute('aria-expanded', 'true');
  asistanOner();
  const ilk = menu.querySelector('[aria-pressed=true]') || menu.querySelector('button:not(:disabled)');
  if (ilk) ilk.focus();
};
async function asistanOner() {
  try {
    const gorev = el('mesaj').value, mod = d.mod;
    const o = await iste('asistan_oner', { gorev, mod, gorsel: ekler().some(e => e.gorsel) });
    if (!o.ajan || el('ajan-menu').hidden || gorev !== el('mesaj').value || mod !== d.mod) return;
    const baslik = [cevir('Öneri'), asistan(o.ajan).baslik, o.model].filter(Boolean).join(' · ');
    const ust = el('ajan-menu').querySelector('.menu-baslik-satir');
    const oge = menuOgesi(baslik, o.gerekce, false, () => sec(o.ajan, d.mod), { on: simge('kullanim') });
    if (ust) ust.after(oge); else el('ajan-menu').prepend(oge);
  } catch { /* Öneri olmadan da seçilebilir. */ }
}
async function rolSec(rol) {
  if (d.no) await iste('rol_sec', { no: d.no, rol });
  d.rol = rol; yazmaCiz();
}
el('mod').onclick = () => menuAc('mod', d.modlar.filter(m => asistan(d.ajan).modlar.includes(m.ad)).map(m => menuOgesi(m.baslik, m.aciklama, m.ad === d.mod, () => sec(d.ajan, m.ad))).concat(
  h('label', { class: 'menu-satiri' }, 'Rol', (() => { const s = h('select', { 'aria-label': 'Asistanın rolü', onchange: dene(() => rolSec(s.value)) },
    h('option', { value: '' }, 'Yok'), (d.roller || []).map(r => h('option', { value: r.ad, selected: r.ad === d.rol, title: r.aciklama }, r.baslik))); return s; })()),
  h('button', { type: 'button', class: 'anahtar', role: 'switch', 'aria-checked': String(!!d.ayar.tarayici), onclick: () => { menuKapat(); dene(tarayiciAc)(!d.ayar.tarayici); } }, h('span', {}, h('strong', {}, 'Tarayıcı'), h('small', {}, 'Siteyi açıp dener, her adımı sorar')))));
let skillSira = 0;
async function dosyaMenu() {
  const alan = el('mesaj'), imlec = alan.selectionStart ?? alan.value.length, sira = ++skillSira;
  const m = alan.value.slice(0, imlec).match(/(?:^|\s)@([\p{L}\p{N}_./-]*)$/u);
  if (!m || !d.yol) return false;
  let dosyalar;
  try { ({ dosyalar } = await iste('dosya_ara', { yol: d.yol, sorgu: m[1], sinir: 12 })); } catch { return true; }
  if (sira !== skillSira) return true;
  menuKapat();
  if (!dosyalar.length) return true;
  const bas = imlec - m[1].length;
  el('skill-menu').replaceChildren(...dosyalar.map(y => menuOgesi(y.split('/').pop(), y, false, () => {
    alan.value = alan.value.slice(0, bas) + y + ' ' + alan.value.slice(imlec);
    taslakSakla(); boyutla(); alan.focus(); alan.setSelectionRange?.(bas + y.length + 1, bas + y.length + 1);
  })));
  el('skill-menu').hidden = false;
  return true;
}
async function skillMenu() {
  if (await dosyaMenu()) return;
  const m = el('mesaj').value.match(/^\/([\p{L}\p{N}_:./-]*)$/u), sira = ++skillSira;
  if (!m || !d.yol) { if (!el('skill-menu').hidden) menuKapat(); return; }
  const yol = d.yol;
  if (d.ozelKomutlar?.yol !== yol) {  // projenin .araclar/komutlar/ dosyaları; asistan değişse de aynı
    try { d.ozelKomutlar = { yol, liste: (await iste('ozel_komutlar', { yol })).komutlar }; } catch { d.ozelKomutlar = { yol, liste: [] }; }
    if (sira !== skillSira) return;
  }
  if (!d.araclar) { try { await araclarYukle(); } catch { return; } if (sira !== skillSira) return; }
  const komutlar = d.ozelKomutlar.liste.filter(k => arama(k.ad).includes(arama(m[1]))).slice(0, 15);
  const bulunan = d.araclar.skill.filter(s => (s.asistanlar[d.ajan] || 'yok') !== 'yok' && arama(s.ad).includes(arama(m[1]))).slice(0, 30);
  menuKapat();
  if (!bulunan.length && !komutlar.length) return;
  el('skill-menu').replaceChildren(
    ...komutlar.map(k => menuOgesi('/' + k.ad, [cevir(k.kaynak === 'proje' ? 'Proje komutu' : 'Komut'), k.asistan ? asistan(k.asistan)?.baslik || k.asistan : '', k.aciklama].filter(Boolean).join(' · ').slice(0, 110), false, () => {
      el('mesaj').value = `/${k.ad} `; taslakSakla(); boyutla(); el('mesaj').focus();
    })),
    ...bulunan.map(s => menuOgesi('/' + s.ad, s.aciklama.slice(0, 90), false, () => { d.skill = s.ad; el('mesaj').value = ''; boyutla(); yazmaCiz(); el('mesaj').focus(); })));
  el('skill-menu').hidden = false;
}
function projeSec(yol) {
  duzenleKapat(); taslakSakla();
  const araclarda = d.ekran === 'araclar', projede = d.ekran === 'proje-ekrani', skillde = d.ekran === 'skills', gitte = d.ekran === 'git-analiz';
  Object.assign(d, { no: null, sohbet: null, yol, araclar: null });
  if (!yol) {
    localStorage.removeItem('proje');
    ikinciSohbetAc(null);
    yeni();
    el('panel').click();
    return;
  }
  localStorage.setItem('proje', yol);
  taslakYukle();
  if (araclarda) araclarAc(); else if (projede) projeEkraniAc(); else if (gitte) gitAnalizAc(); else if (skillde) skillsAc(); else yeni();
}
async function klasorEkle(yol) {
  const s = await iste('klasor_ekle', { yol });
  d.projeler = s.projeler;
  menuKapat();
  if (s.kurulan_talimatlar?.length) tost(cevir(`Otomatik kuruldu: ${s.kurulan_talimatlar.join(', ')}`));
  projeSec(s.yol);
}
el('proje').onclick = () => {
  const yol = h('input', { type: 'text', 'aria-label': 'Klasör yolu', placeholder: 'Klasörün yolu' });
  const ara = h('input', { type: 'search', class: 'girdi', placeholder: 'Proje ara', 'aria-label': 'Proje ara' });
  const satirlar = d.projeler.map(p => menuOgesi(projeEtiketi(p), d.sohbetler.find(s => s.yol === p.yol)?.baslik || p.yol,
    p.yol === d.yol, () => projeSec(p.yol), { on: projeHarfi(p) }));
  const kaldir = d.yol && menuOgesi('Proje seçimini kaldır', 'Genel bakışa dön', false, () => projeSec(null));
  ara.oninput = () => {
    const sorgu = arama(ara.value.trim());
    if (kaldir) kaldir.hidden = !!sorgu;
    d.projeler.forEach((p, i) => { satirlar[i].hidden = !arama(p.ad + ' ' + p.yol).includes(sorgu); });
  };
  ara.onkeydown = e => {
    if (e.key === 'Enter' && !e.isComposing) satirlar.find(b => !b.hidden)?.click();
  };
  yol.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); dene(klasorEkle)(yol.value); } };
  menuAc('proje', [ara, ...(kaldir ? [kaldir] : []), ...satirlar,
    h('div', { class: 'ekle-klasor' }, h('strong', {}, 'Klasör ekle'), yol, h('div', {}, h('button', { type: 'button', class: 'dugme', onclick: dene(() => klasorEkle(yol.value)) }, 'Ekle'),
      h('button', { type: 'button', class: 'dugme', onclick: dene(async () => { const s = await iste('klasor_sec'); if (s.yol) await klasorEkle(s.yol); }) }, 'Gözat')))]);
  if (!el('proje-menu').hidden && satirlar.length) ara.focus();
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
el('marka').onclick = () => el('panel').click();
el('panel').onclick = () => {
  taslakSakla(); d.ekran = 'panel'; document.body.classList.remove('yan-acik');
  ciz(); el('govde').scrollTop = 0; bekleyenYukle();
};
el('kullanim').onclick = dene(kullanimAc);
el('gorevler').onclick = dene(gorevlerAc);
el('asistan-gecmisi').onclick = dene(disGecmisAc);
el('ayarlar').onclick = dene(ayarlarAc);
el('tema').onclick = () => {
  const sira = TEMALAR.map(([k]) => k);
  temaUygula(sira[(sira.indexOf(temaOku()) + 1) % sira.length]);
  if (d.ekran === 'ayarlar') ayarlarCiz();
};
el('bitir').onclick = dene(async () => { await iste('bitir', { no: d.no }); Object.assign(d, await iste('liste')); yeni(); });
el('araclar').onclick = araclarAc;
if (el('git-analiz')) el('git-analiz').onclick = gitAnalizAc;
el('skills').onclick = skillsAc;
el('proje-ekrani').onclick = projeEkraniAc;
el('yeni').onclick = yeni;
el('aktar').onclick = dene(disaAktar);
el('bul').onclick = sohbetAraAc;
el('sohbet-islemleri').addEventListener('click', e => {
  if (e.target.closest('button')) el('sohbet-islemleri').hidePopover();
}, true);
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
  el('odak').textContent = cevir(acik ? 'Listeyi göster' : 'Odak');
  el('odak').title = cevir(acik ? 'Sohbet listelerini göster' : 'Sohbet listelerini gizle');
};
// --- Yan yana sohbetler (C82) ---
function ikinciCiz(s) {
  d.cizilen = s.no;
  try {
    const satirlar = s.turlar.flatMap((t, i) => turCiz(t, false, i + 1));
    // Düğmeler açık sohbet üzerinde çalışır; salt okunur bölmede yanlış sohbete uygulanmasın.
    for (const e of satirlar) for (const b of e.querySelectorAll?.('.tur-islem, .kart-ust button, .kart-alt') || []) b.remove();
    return satirlar;
  } finally { d.cizilen = null; }
}
async function ikinciSohbetAc(no) {
  const kutu = el('ikinci-sohbet');
  if (!no) { kutu.hidden = true; d.ikinciNo = null; el('yan-yana').setAttribute('aria-pressed', 'false'); return; }
  const s = await iste('sohbet', { no });
  d.ikinciNo = no;
  el('yan-yana').setAttribute('aria-pressed', 'true');
  kutu.hidden = false;
  const sec = h('select', { 'aria-label': 'İkinci sohbet seç', onchange: dene(() => ikinciSohbetAc(Number(sec.value))) },
    d.sohbetler.map(x => h('option', { value: String(x.no), selected: x.no === no }, x.baslik)));
  const ust = kutu.scrollTop, ayni = kutu.dataset?.no === String(no);
  if (kutu.dataset) kutu.dataset.no = no;
  kutu.replaceChildren(
    h('div', { class: 'ikinci-sohbet-ust' }, sec,
      h('button', { type: 'button', class: 'dugme kucuk-dugme', onclick: () => ikinciSohbetAc(null) }, 'Kapat')),
    ...ikinciCiz(s));
  kutu.scrollTop = ayni ? ust : 0;
}
el('yan-yana').onclick = dene(async () => {
  if (!el('ikinci-sohbet').hidden) return ikinciSohbetAc(null);
  const aday = d.sohbetler.find(s => s.no !== d.no) || d.sohbetler[0];
  if (!aday) return uyar('Yan yana açılacak başka sohbet yok.');
  await ikinciSohbetAc(aday.no);
});
// --- Sesli dikte taslağı (Y34) ---
function dikteMetniEkle(parca) {
  const temiz = (parca || '').trim();
  if (!temiz) return;
  const m = el('mesaj');
  m.value = (m.value ? m.value.trimEnd() + ' ' : '') + temiz;
  taslakSakla(); boyutla(); m.focus();
}
let dikteTaniyici = null;
el('dikte').onclick = () => {
  if (dikteTaniyici) { dikteTaniyici.stop(); dikteTaniyici = null; el('dikte').setAttribute('aria-pressed', 'false'); return; }
  const Tanima = globalThis.SpeechRecognition || globalThis.webkitSpeechRecognition;
  if (!Tanima) return uyar('Bu tarayıcıda sesli dikte desteklenmiyor.');
  dikteTaniyici = new Tanima();
  dikteTaniyici.lang = d.ayar?.dil === 'en' ? 'en-US' : 'tr-TR';
  dikteTaniyici.interimResults = false;
  dikteTaniyici.onresult = e => {
    const metin = [...e.results].map(r => r[0]?.transcript || '').join(' ');
    dikteMetniEkle(metin);
  };
  dikteTaniyici.onend = () => { dikteTaniyici = null; el('dikte').setAttribute('aria-pressed', 'false'); };
  dikteTaniyici.onerror = () => { dikteTaniyici = null; el('dikte').setAttribute('aria-pressed', 'false'); uyar('Sesli dikte başlatılamadı.'); };
  el('dikte').setAttribute('aria-pressed', 'true');
  dikteTaniyici.start();
};
el('yan-ac').onclick = () => {
  const acik = document.body.classList.toggle('yan-acik');
  el('yan-ac').setAttribute('aria-expanded', String(acik));
  if (!acik) menuKapat();
};
el('devret').onclick = e => {
  e.stopPropagation();
  el('ajan').click();
};
el('sil').onclick = dene(async () => {
  if (!(await onayla(`“${d.sohbet.baslik}” silinsin mi? Konuşma kaydı geri getirilemez, proje dosyaları değişmez.`))) return;
  await iste('sil', { no: d.no });
  delete d.taslak[d.no]; el('mesaj').value = d.taslak[d.yol]?.metin || '';
  Object.assign(d, await iste('liste')); d.no = null; yeni();
});
el('yazma').onsubmit = e => {
  e.preventDefault();
  if (canli()) return dene(() => iste('durdur', { no: d.no }))();
  const m = el('mesaj').value.trim();
  if (m && d.duzenle) dene(() => duzenleGonder(m))();
  else if (m || d.skill || ekler().length) dene(() => gonder(m))();
};
function sirMaskele(metin) {
  let sayi = 0;
  const kurallar = [
    [/-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----/g, '[GİZLİ-ANAHTAR]'],
    [/\b(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{25,}|AKIA[0-9A-Z]{16})\b/g, '[GİZLİ-ANAHTAR]'],
    [/\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g, '[GİZLİ-JWT]'],
    [/(Bearer\s+)[A-Za-z0-9._~+/=-]{16,}/gi, '$1[GİZLİ-TOKEN]'],
    [/(\b(?:api[_-]?key|secret|token|password|parola)\s*[:=]\s*(['"]))([^\s'"]{8,})(\2)/gi, '$1[GİZLİ]$4'],
    // Tırnaksız değer: kod ifadesi (istek.form, al(…)) değil, rakam içeren düz bir dizi olmalı.
    [/(\b(?:api[_-]?key|secret|token|password|parola)\s*[:=]\s*)(?=[^\s'"]*\d)([\w+/=-]{8,})(?=$|[\s,;&])/gim, '$1[GİZLİ]'],
  ];
  let sonuc = metin || '';
  for (const [desen, yerine] of kurallar) {
    sonuc = sonuc.replace(desen, (...a) => { sayi++; return typeof yerine === 'string' ? yerine.replace(/\$(\d)/g, (_, n) => a[Number(n)] || '') : yerine; });
  }
  return { metin: sonuc, sayi };
}
el('mesaj').addEventListener('paste', e => {
  const dosyalar = [...(e.clipboardData?.files || [])];
  if (dosyalar.length) { e.preventDefault(); return dene(ekEkle)(dosyalar); }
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
el('mesaj').oninput = () => { boyutla(); taslakSakla(); skillMenu(); taslakBilgi(); gonderDurumu(); };
el('dosya-kisayol').onclick = () => {
  const alan = el('mesaj'), i = alan.selectionStart;
  alan.setRangeText(i && !/\s/.test(alan.value[i - 1]) ? ' @' : '@', i, i, 'end');
  alan.focus(); alan.oninput();
};
el('skill-kisayol').onclick = dene(async () => {
  const yol = d.yol, ajan = d.ajan, no = d.no;
  await araclarYukle();
  if (d.yol !== yol || d.no !== no || d.ajan !== ajan || d.ekran !== 'sohbet') return;
  const liste = (d.araclar?.skill || []).filter(s => (s.asistanlar[ajan] || 'yok') !== 'yok');
  if (!liste.length) return uyar('Bu asistan için kullanılabilir skill yok.');
  menuKapat();
  menuAc('mesaj', liste.map(s => menuOgesi('/' + s.ad, s.aciklama.slice(0, 90), false, () => {
    d.skill = s.ad; yazmaCiz(); el('mesaj').focus();
  })));
});
function baglamMenuAc() {
  const satir = (ikon, ad, is, ek = {}) => h('button', { type: 'button', class: 'baglam-satir', onclick: () => { menuKapat(); dene(is)(); } },
    simge(ikon), h('span', { class: 'baglam-ad' }, ad),
    ek.etiket ? h('span', { class: 'baglam-etiket' + (ek.vurgu ? ' vurgu' : '') }, ek.etiket) : null);
  return menuAc('ekle', [
    h('div', { class: 'menu-baslik-satir' }, h('span', { class: 'menu-baslik-yazi' }, 'Bağlam ekle')),
    satir('ek', 'Dosyalar', () => el('ek-sec').click()),
    satir('klasor', 'Proje klasörü', () => {
      const alan = el('mesaj');
      alan.setRangeText(d.yol, alan.selectionStart, alan.selectionEnd, 'end');
      alan.focus(); alan.oninput();
    }),
    satir('at', 'Bahsetmeler', () => el('dosya-kisayol').click()),
    satir('eylem', 'Eylemler', () => el('skill-kisayol').click()),
    satir('tarayici', 'Tarayıcı', () => tarayiciAc(!d.ayar?.tarayici), { etiket: d.ayar?.tarayici ? 'Açık' : 'Kur / Aç', vurgu: !d.ayar?.tarayici }),
    satir('git', 'Git değişiklikleri', () => { if (d.yol) return gitAnalizAc('degisenler'); }),
  ]);
}
el('ekle').onclick = baglamMenuAc;
el('ek-sec').onchange = dene(async () => { const f = [...el('ek-sec').files]; el('ek-sec').value = ''; await ekEkle(f); });
const dosyaSurukleniyor = e => d.ekran === 'sohbet' && d.yol && !d.oynat && [...(e.dataTransfer?.types || [])].includes('Files');
document.addEventListener('dragover', e => { if (!e.dataTransfer) return; e.preventDefault(); if (dosyaSurukleniyor(e)) document.body.classList.add('surukle'); else e.dataTransfer.dropEffect = 'none'; });
document.addEventListener('dragleave', e => { if (!e.relatedTarget) document.body.classList.remove('surukle'); });
document.addEventListener('drop', e => {
  e.preventDefault(); document.body.classList.remove('surukle');
  if (dosyaSurukleniyor(e)) dene(ekEkle)([...e.dataTransfer.files]);
});
el('mesaj').onkeydown = e => {
  if (!el('skill-menu').hidden && (e.key === 'ArrowDown' || e.key === 'Enter')) { const b = el('skill-menu').querySelector('button'); e.preventDefault(); if (e.key === 'Enter') b.click(); else b.focus(); return; }
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!canli() && !e.repeat) el('yazma').requestSubmit(); }
};
// --- Ortak arama ---
function komutListesi() {
  const liste = [];
  const ekle = (ad, id, ipucu = '') => liste.push({ ad, tur: 'İşlem', ipucu, ac: () => el(id).click() });
  ekle('Genel bakış', 'panel', 'Görev kuyruğu ve asistanlar');
  ekle('Görevler', 'gorevler', 'Görev panosu ve otomatik dağıtım');
  ekle('Yeni sohbet', 'yeni');
  ekle('Asistan geçmişi', 'asistan-gecmisi', 'Başlıkta ve mesajlarda ara');
  if (d.yol) ekle('Proje', 'proje-ekrani', 'Notlar, git yardımı ve işler');
  if (d.yol && el('git-analiz')) {
    ekle('Git Analizi', 'git-analiz', 'Dallar, commitler, sıcak dosyalar');
    for (const [sekme, ad] of [['graf', 'Dal grafiği'], ['commitler', 'Commitler'],
      ['dallar', 'Dallar ve kopyalar'], ['sicak', 'Dosya geçmişi'], ['degisenler', 'Git değişiklikleri']]) {
      liste.push({ ad, tur: 'İşlem', ipucu: 'Git Analizi', ac: () => gitAnalizAc(sekme) });
    }
  }
  if (d.yol) ekle('Araçlar', 'araclar', 'MCP, eklentiler ve Pano');
  ekle('Skills', 'skills', 'Hangi asistanda hangi skill var; oluştur, kopyala, sil');
  liste.push({ ad: 'Bekleyen onaylar', tur: 'İşlem', ipucu: 'Canlı işler', ac: dene(() => kullanimAc(true, 'bekliyor')) });
  liste.push({ ad: 'Canlı işler', tur: 'İşlem', ipucu: 'Onaylar, testler ve kota devirleri', ac: dene(() => kullanimAc(true)) });
  ekle('Kullanım', 'kullanim', 'İstekler ve hesap kotaları');
  ekle('Ayarlar', 'ayarlar', 'Modeller ve kayıtlar');
  liste.push({ ad: 'Kullanım kılavuzu', tur: 'İşlem', ipucu: 'Bütün ekranlar ve komutlar', ac: rehberAc });
  liste.push({ ad: 'Bakım', tur: 'İşlem', ipucu: 'Önbellek, dal ve sistem temizliği', ac: dene(async () => { await ayarlarAc(); [...document.querySelectorAll('section.bolum > h2')].find(x => x.textContent === cevir('Bakım'))?.scrollIntoView({ block: 'start' }); }) });
  liste.push({ ad: 'Klavye kısayolları', tur: 'İşlem', ipucu: 'Ctrl+/', ac: kisayollarAc });
  ekle('Tema değiştir', 'tema', 'Sistem / Açık / Koyu');
  if (d.ekran === 'sohbet' && d.yol) {
    ekle('Asistan değiştir', 'ajan', 'Kota ve bağlantı');
    ekle('Mod değiştir', 'mod', 'İzinler ve tarayıcı');
    if (d.no) {
      liste.push({ ad: 'Sohbet içinde ara', tur: 'İşlem', ipucu: 'Ctrl+F', ac: () => sohbetAraAc() });
      ekle('Sohbeti indir', 'aktar', 'Markdown');
      liste.push({ ad: 'Sohbeti baştan oynat', tur: 'İşlem', ipucu: 'Adım adım izle', ac: oynatAc });
      liste.push({ ad: 'Testleri çalıştır', tur: 'İşlem', ipucu: 'Projenin test komutu', ac: () => iste('test_calistir', { no: d.no }) });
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

function komutBul(liste, sorgu, tur = '') {
  const sade = metin => arama(metin).normalize('NFD').replace(/\p{M}/gu, '');
  const kelimeler = sade(sorgu.trim()).split(/\s+/);
  const adlar = [], diger = [];
  for (const oge of liste) {
    if (tur && oge.tur !== tur) continue;
    const ad = sade(oge.ad), ceviri = oge.tur === 'İşlem' ? sade(cevir(oge.ad)) : ad;
    const tumu = [ad, ceviri, sade(oge.tur), sade(cevir(oge.tur)), sade(oge.ipucu || '')].join(' ');
    if (kelimeler.every(k => tumu.includes(k))) {
      (ad.startsWith(kelimeler[0]) || ceviri.startsWith(kelimeler[0]) ? adlar : diger).push(oge);
    }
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
let araSira = 0, araBekle, aramaTuru = '';
const ARAMA_TURLERI = ['', 'İşlem', 'Proje', 'Sohbet', 'Mesaj', 'İstem'];
function aramaTuruSec(tur) {
  aramaTuru = tur;
  const filtre = el('arama-turleri');
  filtre.replaceChildren(...ARAMA_TURLERI.map((ad, i) =>
    h('button', { type: 'button', 'aria-pressed': String(ad === tur), 'aria-keyshortcuts': 'Alt+' + (i + 1),
      title: 'Alt+' + (i + 1), onclick: () => aramaTuruSec(ad) }, ad || 'Tümü')));
  filtre.querySelector('[aria-pressed=true]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  sorgu.focus();
  komutCiz();
}

async function mesajSonucAc(r) {
  await sohbetAc(r.no, r.tur);
  if (d.no !== r.no || !r.tur) return;
  const hedef = el('icerik').querySelector('[data-tur-no="' + Number(r.tur) + '"]');
  if (!hedef) return;
  hedef.scrollIntoView({ block: 'center' });
  hedef.classList.add('aranan-tur');
  setTimeout(() => hedef.classList.remove('aranan-tur'), 3500);
}

function komutCiz() {
  clearTimeout(araBekle);
  const q = sorgu.value.trim(), sira = ++araSira;
  const eslesen = komutBul(komutlar, q, aramaTuru);
  const durum = el('bulunamadi');
  const mesajAra = (!aramaTuru || aramaTuru === 'Mesaj') && q.length >= 2;
  const bos = 'Sonuç bulunamadı. Daha kısa bir ifade dene.';
  seciliKomut = -1;
  sorgu.removeAttribute('aria-activedescendant');
  durum.hidden = !!eslesen.length;
  durum.textContent = cevir(mesajAra ? 'Mesajlar aranıyor…' : aramaTuru === 'Mesaj' ? 'En az iki karakter yaz.' : bos);
  sonuclar.replaceChildren(...eslesen.map((oge, i) =>
    h('div', { id: 'sonuc-' + i, role: 'option', 'aria-selected': 'false',
      onclick: dene(e => { e.stopPropagation(); pencere.close(); return oge.ac(); }) },
    h('span', {}, h('strong', {}, oge.tur === 'İşlem' ? oge.ad : ham(oge.ad)),
      oge.ipucu ? h('small', {}, oge.tur === 'İşlem' ? oge.ipucu : ham(oge.ipucu)) : null),
    h('small', {}, oge.tur))));
  komutSec(0);
  if (!mesajAra) return;
  araBekle = setTimeout(async () => {
    try {
      const y = await iste('ara', { sorgu: q, sinir: 12, yalniz_mesaj: true });
      if (sira !== araSira || !pencere.open) return;
      durum.textContent = cevir(bos);
      if (!y?.sonuclar?.length) return;
      durum.hidden = true;
      const taban = sonuclar.children.length;
      for (const [j, r] of y.sonuclar.entries()) {
        sonuclar.append(h('div', { id: 'sonuc-' + (taban + j), role: 'option', 'aria-selected': 'false',
          onclick: dene(e => { e.stopPropagation(); pencere.close(); return mesajSonucAc(r); }) },
          h('span', {}, h('strong', {}, ham(r.baslik)), h('small', {}, ham(r.parca))),
          h('small', {}, 'Mesaj')));
      }
      if (seciliKomut < 0) komutSec(0);
    } catch {
      if (sira === araSira && pencere.open) {
        durum.hidden = false;
        durum.textContent = cevir('Mesajlar aranamadı.');
      }
    }
  }, 180);
}
function komutAc() {
  if (!d.ajan) return;
  oncekiOdak = document.activeElement;
  menuKapat();
  komutlar = komutListesi();
  sorgu.value = '';
  pencere.showModal();
  aramaTuruSec('');
}
pencere.addEventListener?.('close', () => { clearTimeout(araBekle); araSira++; oncekiOdak?.focus?.(); oncekiOdak = null; });
diyalogDisTikla(pencere, () => { if (pencere.open) pencere.close(); });
el('ara').onclick = komutAc;
el('ara-kapat').onclick = () => pencere.close();
sorgu.oninput = komutCiz;

// Kenar çubuğu daraltma ve sürükleyerek boyutlandırma
function yanGenislikUygula(px) {
  const g = Math.min(440, Math.max(200, Math.round(Number(px) || 260)));
  document.documentElement?.style?.setProperty('--yan-genislik', g + 'px');
  return g;
}
function yanDarUygula(dar) {
  document.body.classList.toggle('yan-dar', !!dar);
  const b = el('yan-daralt');
  if (b) {
    b.setAttribute('aria-pressed', String(!!dar));
    b.setAttribute('aria-label', cevir(dar ? 'Kenar çubuğunu genişlet' : 'Kenar çubuğunu daralt'));
  }
}
if (typeof localStorage !== 'undefined') {
  const kayitliGenislik = Number(localStorage.getItem('yanGenislik'));
  if (kayitliGenislik >= 200 && kayitliGenislik <= 440) yanGenislikUygula(kayitliGenislik);
  if (localStorage.getItem('yanDar') === '1') yanDarUygula(true);
}
if (el('yan-daralt')) {
  el('yan-daralt').onclick = () => {
    const dar = !document.body.classList.contains('yan-dar');
    yanDarUygula(dar);
    if (typeof localStorage !== 'undefined') localStorage.setItem('yanDar', dar ? '1' : '0');
  };
}
if (el('yan-boyut')) {
  el('yan-boyut').onpointerdown = e => {
    if (document.body.classList.contains('yan-dar')) return;
    e.preventDefault();
    document.body.classList.add('yan-boyutlaniyor');
    const hareket = ev => {
      const g = yanGenislikUygula(ev.clientX);
      if (typeof localStorage !== 'undefined') localStorage.setItem('yanGenislik', String(g));
    };
    const bitir = () => {
      document.body.classList.remove('yan-boyutlaniyor');
      window.removeEventListener('pointermove', hareket);
      window.removeEventListener('pointerup', bitir);
    };
    window.addEventListener('pointermove', hareket);
    window.addEventListener('pointerup', bitir);
  };
  el('yan-boyut').ondblclick = () => {
    yanGenislikUygula(260);
    if (typeof localStorage !== 'undefined') localStorage.removeItem('yanGenislik');
  };
}
sorgu.onkeydown = e => {
  if (e.isComposing) return;
  if (e.altKey && !e.ctrlKey && !e.metaKey && /^[1-6]$/.test(e.key)) {
    e.preventDefault();
    aramaTuruSec(ARAMA_TURLERI[Number(e.key) - 1]);
    return;
  }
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
    const metin = n.nodeValue.normalize('NFC'), kucuk = arama(metin);  // aynı uzunluk: işaret doğru yere düşsün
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
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key === ',') {
    e.preventDefault();
    if (!e.repeat) { if (d.ayarAcik) ayarlarKapat(); else ayarlarAc(); }
    return;
  }
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'k') {
    e.preventDefault();
    if (!e.repeat) pencere.open ? pencere.close() : komutAc();
    return;
  }
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'b') {
    e.preventDefault();
    if (!e.repeat) el('yan-daralt')?.click();
    return;
  }
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'n' && d.yol) {
    e.preventDefault();
    if (!e.repeat) yeni();
    return;
  }
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && (e.key === '/' || e.key === '.')) {
    e.preventDefault();
    if (!e.repeat) kisayollarAc();
    return;
  }
  if (!pencere.open && !ayarPencere?.open && e.shiftKey && e.key === 'Tab' && !e.ctrlKey && !e.metaKey && !e.altKey && d.ekran === 'sohbet' && d.yol && !canli()) {
    const uygun = d.modlar.filter(m => asistan(d.ajan).modlar.includes(m.ad));
    if (uygun.length > 1) {
      e.preventDefault();
      const siradaki = uygun[(uygun.findIndex(m => m.ad === d.mod) + 1) % uygun.length];
      dene(() => sec(d.ajan, siradaki.ad))();
      tost(cevir(`Mod: ${siradaki.baslik}`));
      return;
    }
  }
  if (pencere.open || ayarPencere?.open || el('kirp')?.open || el('onay-modal')?.open || el('kisayollar-modal')?.open) return;
  if (e.key === 'Escape' && el('sohbet-islemleri').matches?.(':popover-open')) return;
  if (e.key === 'Escape') { if (d.duzenle && el('skill-menu').hidden) duzenleKapat(); if (d.skill && el('skill-menu').hidden) { d.skill = null; yazmaCiz(); } menuKapat(true); document.body.classList.remove('yan-acik'); }
  const menu = e.target.closest && e.target.closest('.menu');
  if (menu && (e.key === 'ArrowDown' || e.key === 'ArrowUp') && e.target.tagName === 'BUTTON') {
    const b = [...menu.querySelectorAll('button:not(:disabled):not([hidden])')];
    b[(b.indexOf(e.target) + (e.key === 'ArrowDown' ? 1 : b.length - 1)) % b.length].focus(); e.preventDefault();
  }
});
document.addEventListener('click', e => {
  if (!e.target.closest('.menu, .secici, .proje, #ekle')) menuKapat();
  if (!e.target.closest('#yan, #yan-ac')) document.body.classList.remove('yan-acik');
});

// --- olaylar ---
let cizimBekliyor = false, tamCizim = false, cizimSuresi = 0;
function canliCiz(yalnizMetin = false) {
  tamCizim ||= !yalnizMetin;
  if (cizimBekliyor) return;
  cizimBekliyor = true;
  // Çizim uzun sürüyorsa ara açılır; pencere tuşlara ve kaydırmaya yetişsin.
  setTimeout(() => {
    const tam = tamCizim, bas = performance.now();
    cizimBekliyor = tamCizim = false;
    if (d.ekran === 'sohbet' && canli()) sonTuruCiz(tam);
    cizimSuresi = performance.now() - bas;
  }, Math.max(60, Math.min(500, cizimSuresi * 4)));
}
function sonTuruCiz(tam = true) {
  const alttaydi = altta(), tur = d.sohbet.turlar.at(-1);
  if (tam || !akaniUzat(tur.ogeler.at(-1))) {
    const yeniOge = turCiz(tur, true, d.sohbet.turlar.length)[1], eski = el('icerik').lastElementChild;
    if (!eski) return;
    const odakta = eski.contains(document.activeElement);
    eski.replaceWith(yeniOge);
    if (odakta) (yeniOge.querySelector('.kart.acik button') || el('mesaj')).focus();
  }
  if (alttaydi) alta();
  else {
    if (d.okunmayanKonum == null) d.okunmayanKonum = el('govde').scrollTop + el('govde').clientHeight;
    el('okunmayan-don').hidden = false;
  }
}
function bildir(baslik, metin) {
  if (!d.ayar?.bildirim || !document.hidden || typeof Notification === 'undefined' || Notification.permission !== 'granted') return;
  try { new Notification(cevir(baslik), { body: cevir(metin) }); } catch {}
}
// Art arda gelen "liste değişti" olayları tek okumada birleşir; akan yanıt bunları beklemez.
let listeIsi = null, listeTekrar = false;
function listeYenile() {
  listeTekrar = true;
  return listeIsi ||= (async () => {
    try {
      while (listeTekrar) {
        listeTekrar = false;
        Object.assign(d, await iste('liste')); listeCiz();
        if (d.ekran === 'panel' || (d.ekran === 'sohbet' && !d.no)) govdeCiz();
        if (d.ikinciNo && !d.sohbetler.some(s => s.no === d.ikinciNo)) await ikinciSohbetAc(null);  // gösterilen sohbet silindi
        if (d.ekran === 'kullanim') await kullanimYukle();
        if (d.ekran === 'gorevler') await gorevYukle();
      }
    } finally { listeIsi = null; }
  })();
}
let adayZamani = null;
function adayCiz() {  // tarama saniyede çok sayıda aday bulabilir
  adayZamani ||= setTimeout(() => { adayZamani = null; if (d.ekran === 'proje-ekrani' && d.pe) koruyarak(projeCiz); }, 200);
}
const olayHatasi = e => { if (e.message !== KAPALI) uyar(e.message); };
async function olay(o) {
  if (o.tur === 'kapat') {
    d.kapatildi = true;
    if (typeof uyar === 'function') uyar('Araçlar kapatıldı.');
    if (typeof window !== 'undefined' && typeof window.close === 'function') { try { window.close(); } catch {} }
    return;
  }
  if (o.tur === 'servis') {
    d.servisler = o.servisler || [];
    if (typeof servisUyariCiz === 'function') servisUyariCiz();
    if ((d.ayarAcik || d.ekran === 'ayarlar') && typeof ayarlarCiz === 'function') koruyarak(ayarlarCiz);
    return;
  }
  if (o.tur === 'ayar') { d.ayar = await iste('ayar_oku'); if (d.ayarAcik || d.ekran === 'ayarlar') koruyarak(ayarlarCiz); return; }
  if (o.tur === 'liste') return listeYenile();
  if (o.tur === 'gorev') { if (d.ekran === 'gorevler') await gorevYukle(); return; }
  if (o.tur === 'kota_devri') {
    bildir('Kota devri', o.metin);
    if (o.sohbet === d.no) {
      await tazele();
      if (d.asistanlar.some(a => a.yerel && a.kurulu)) yerelDenetle(o.sohbet, o.kaynak);
    }
    return;
  }
  if (o.tur === 'kota') {
    d.kotalar[o.ajan] = o.kotalar; yazmaCiz(); durumCiz();
    if (d.ekran === 'panel') govdeCiz();
    if (d.ekran === 'kullanim' && !d.isGorunumu) kullanimCiz();
    if (o.yenilendi && d.ayar?.kota_bildirim) bildir('Kota yenilendi', `${asistan(o.ajan).baslik} kotası yenilendi.`);
    return;
  }
  if (o.tur === 'temizlik_aday') {
    if (d.tm?.araniyor && d.tm.yol === o.yol) { d.tm.adaylar.push(o.aday); adayCiz(); }
    return;
  }
  if (o.tur === 'sinama') {
    if (d.test?.yol === o.yol) { Object.assign(d.test, { sinaniyor: false, sinama: o.sonuc }); if (d.ekran === 'proje-ekrani' && d.pe) koruyarak(projeCiz); }
    return;
  }
  if (o.tur === 'test') {
    if (d.ekran === 'kullanim' && d.isGorunumu) await kullanimYukle();
    if (!o.calisiyor && !o.gecti) bildir('Testler geçmedi', o.komut);
    if (d.ekran === 'proje-ekrani' && d.pe && o.yol === d.pe.yol) {
      d.pe.test_calisiyor = o.calisiyor;
      if (!o.calisiyor) d.pe.son_test = o.gecti ? 'basarili' : 'basarisiz';
      d.pe.testGoster();
    }
    if (o.sohbet != null && o.sohbet === d.no) { d.testCalisiyor = o.calisiyor ? o.komut : null; if (o.calisiyor) durumCiz(); else await durumYukle(); }
    return;
  }
  if (o.tur === 'sohbet' && o.sohbet === d.ikinciNo && o.sohbet !== d.no) return ikinciSohbetAc(o.sohbet);
  if (o.sohbet !== d.no) return;
  // Yeniden bağlanırken kuyruktaki ilk parçalar güncel yanıtta zaten bulunabilir.
  if (o.olayNo <= d.sohbet?.olayNo) return;
  const t = canli();
  if (o.tur === 'sohbet' || !t) {
    await tazele();
    if (t && !canli()) bildir('Araçlar', 'Asistan yanıtı tamamlandı.');  // başlangıç olayı da buradan geçer
    return;
  }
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
  canliCiz(o.tur === 'metin' && o.sira === t.ogeler.length - 1);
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
        for (const s of satirlar) if (s) {
          const o = JSON.parse(s), is = olay(o).catch(olayHatasi);  // tek olayın hatası akışı koparmasın
          if (o.tur !== 'liste' && o.tur !== 'gorev') await is;
        }
      }
    } catch { /* aşağıda yeniden denenir */ }
    finally { denetim.abort(); }
    if (d.kapatildi) return;
    uyar(KAPALI);
    await new Promise(r => setTimeout(r, 2000));
    if (d.kapatildi) return;
  }
}
// sayfa başlangıcı
async function basla() {
  try {
    Object.assign(d, await iste('acilis'));
    gorunumUygula(); temaUygula(); dilUygula();
    if (d.kilitli) { d.kilitli = false; return kilitEkrani(); }
    const son = localStorage.getItem('proje');
    d.yol = (d.projeler.find(p => p.yol === son) || {}).yol || null;
    const sonAjan = localStorage.getItem('ajan');
    d.ajan = (gorevAjanlari().find(a => a.ad === sonAjan && a.kurulu) || gorevAjanlari().find(a => a.kurulu) || d.asistanlar[0]).ad;
    d.yeniSurum = d.yeni_surum;
    d.mod = asistan(d.ajan).modlar.includes(d.ayar.mod) ? d.ayar.mod : 'sor';
    d.taslak = d.taslaklar || {}; gorunumUygula(); temaUygula(); taslakYukle();
    if (!acilisHedefi && d.projeler.length) d.ekran = 'panel';
    ciz(); servisUyariCiz(); el('mesaj').focus(); dinle(); bekleyenYukle();
    if (acilisHedefi === 'canli') await kullanimAc(true);
    else if (/^[1-9]\d*$/.test(acilisHedefi)) {
      const no = Number(acilisHedefi);
      if (!d.sohbetler.some(s => s.no === no)) return uyar('Sohbet bulunamadı.');
      await sohbetAc(no);
    }
    if (d.guvenli) uyar('Güvenli açılış etkin: ek MCP sunucuları ve tarayıcı devre dışı.');
    else if (d.yeniSurum) uyar(d.yeniSurum);
  } catch (e) { uyar(e.message); }
}
basla();
