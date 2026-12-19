"""devir: kayıtlı projelerin devir kayıtlarını (<.git>/devir/) toparlar.

- Klasörü (worktree'si) silinmiş ama hâlâ aktif/beklemede görünen kart: boşta yapılır, alanı bırakılır
  (yoksa sahte ÇAKIŞMA uyarıları üretir).
- Klasörü silinmiş ve işi bitmiş/boşta kart ya da --gun günden eski bitti/boşta kart: arşive taşınır.
- Herkesin okuduğu ve --gun günden eski mesajlar: mesajlar-arsiv.jsonl'e taşınır, okundu sayaçları kaydırılır.

Hiçbir şey kalıcı silinmez: arşiv <.git>/devir/arsiv/ altındadır.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from merkez import Arac, Baglam, Eylem, kardes_yolu

_PANO = kardes_yolu("pano")
if str(_PANO) not in sys.path:
    sys.path.insert(0, str(_PANO))

VARSAYILAN_GUN = 30


def _c():
    import cekirdek as c
    return c


@dataclass
class Is:
    proje: str
    kayit: Path
    tur: str  # "bosta" | "arsivle" | "mesaj"
    etiket: str
    ajan: str = ""
    adet: int = 0


def _zaman(metin: str | None) -> datetime | None:
    try:
        z = datetime.fromisoformat(metin or "")
    except ValueError:
        return None
    return z if z.tzinfo else z.replace(tzinfo=timezone.utc)


def _okundu(kayit: Path) -> dict[str, int]:
    sonuc = {}
    klasor = kayit / "okundu"
    for dosya in klasor.glob("*.txt") if klasor.is_dir() else []:
        try:
            sonuc[dosya.stem] = int(dosya.read_text("utf-8").strip())
        except (OSError, ValueError):
            sonuc[dosya.stem] = 0
    return sonuc


def kayit_isleri(proje: str, kayit: Path, gun: int, simdi: datetime | None = None) -> list[Is]:
    c = _c()
    d = c.devir
    simdi = simdi or datetime.now(timezone.utc)
    sinir = simdi - timedelta(days=gun)
    isler: list[Is] = []
    for ajan, k in d.kartlar(kayit).items():
        klasor = k.get("klasor")
        yerel = c.yerel_yol(c.saklama_yolu(klasor)) if klasor else None
        yok = yerel is not None and not Path(yerel).exists()  # öteki ortamın yolu: bilinmez, dokunma
        durum = k.get("durum")
        eski = (z := _zaman(k.get("zaman"))) is not None and z < sinir
        if yok and durum in ("aktif", "beklemede"):
            isler.append(Is(proje, kayit, "bosta", f"{ajan} kartı {durum} ama klasörü yok: boşta yap, alanı bırak",
                            ajan))
        elif durum in ("bitti", "boşta") and (yok or eski):
            neden = "klasörü yok" if yok else f"{d.yas(k.get('zaman'))}"
            isler.append(Is(proje, kayit, "arsivle", f"{ajan} kartı ({durum}, {neden}): arşive taşı", ajan))
    if n := eski_mesaj_sayisi(kayit, sinir):
        isler.append(Is(proje, kayit, "mesaj", f"herkesin okuduğu {n} eski mesaj: arşive taşı", adet=n))
    return isler


def eski_mesaj_sayisi(kayit: Path, sinir: datetime) -> int:
    """Baştan itibaren, sınırdan eski ve bütün ajanların okuduğu mesaj sayısı."""
    c = _c()
    mesajlar = c.devir.mesajlar(kayit)
    if not mesajlar:
        return 0
    okundu = _okundu(kayit)
    ajanlar = set(c.devir.kartlar(kayit)) | set(okundu) | {
        m.get("kime") for m in mesajlar if m.get("kime") not in (None, "hepsi")}
    if not ajanlar:
        return 0
    en_az = min(okundu.get(a, 0) for a in ajanlar)
    n = 0
    for m in mesajlar[:en_az]:
        z = _zaman(m.get("zaman"))
        if z is None or z >= sinir:
            break
        n += 1
    return n


def _arsiv(kayit: Path) -> Path:
    yol = kayit / "arsiv"
    yol.mkdir(parents=True, exist_ok=True)
    return yol


def uygula(i: Is) -> str:
    d = _c().devir
    if i.tur == "bosta":
        kart = d.kartlar(i.kayit).get(i.ajan, {})
        kart.update({"durum": "boşta", "alan": [], "zaman": d.simdi(),
                     "not": ((kart.get("not") or "") + " [bakim: klasörü silinmiş, boşta yapıldı]").strip()})
        d.kart_yaz(i.kayit, i.ajan, kart)
        return f"{i.ajan} boşta"
    if i.tur == "arsivle":
        kaynak = i.kayit / "kartlar" / f"{i.ajan}.json"
        hedef = _arsiv(i.kayit) / f"kart-{i.ajan}-{datetime.now():%Y%m%d-%H%M%S}.json"
        os.replace(kaynak, hedef)
        return f"{i.ajan} kartı arşivde: {hedef.name}"
    if i.tur == "mesaj":
        dosya = i.kayit / "mesajlar.jsonl"
        once = dosya.stat()
        satirlar = dosya.read_text("utf-8").splitlines(keepends=True)
        # mesajlar() bozuk satırları atlar; sayım geçerli satırlar üzerinden: aynı sırayla ayır
        tasinan, kalan, sayac = [], [], 0
        for s in satirlar:
            try:
                json.loads(s)
                gecerli = True
            except json.JSONDecodeError:
                gecerli = False
            if gecerli and sayac < i.adet:
                tasinan.append(s)
                sayac += 1
            else:
                kalan.append(s)
        sonra = dosya.stat()
        if (once.st_size, once.st_mtime_ns) != (sonra.st_size, sonra.st_mtime_ns):
            raise RuntimeError("mesajlar o sırada değişti; yeniden dene")
        with open(_arsiv(i.kayit) / "mesajlar-arsiv.jsonl", "a", encoding="utf-8", newline="") as f:
            f.writelines(s if s.endswith("\n") else s + "\n" for s in tasinan)
        d.yaz_atomik(dosya, "".join(kalan))
        for ajan, n in _okundu(i.kayit).items():
            d.yaz_atomik(i.kayit / "okundu" / f"{ajan}.txt", str(max(0, n - sayac)))
        return f"{sayac} mesaj arşivde"
    raise ValueError(i.tur)


def isler(b: Baglam) -> tuple[list[Is], list[str]]:
    c = _c()
    gun = int(b.secenek("gun", str(VARSAYILAN_GUN)))
    sonuc, atlanan = [], []
    projeler = c.projeleri_oku()
    if secili := b.secenek("proje"):
        projeler = [p for p in projeler if p.ad == secili]
    for p in projeler:
        yerel = p.yerel
        if not yerel or not Path(yerel).is_dir():
            atlanan.append(f"{p.ad}: bu ortamdan erişilemez")
            continue
        try:
            ortak = c.git(yerel, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
        except c.Hata as e:
            atlanan.append(f"{p.ad}: {e}")
            continue
        kayit = Path(c.yerel_yol(ortak) or ortak) / "devir"
        if kayit.is_dir():
            sonuc += kayit_isleri(p.ad, kayit, gun)
    return sonuc, atlanan


def durum(b: Baglam) -> int:
    c = _c()
    hepsi, atlanan = isler(b)
    for p in c.projeleri_oku():
        yerel = p.yerel
        if not yerel or not Path(yerel).is_dir():
            continue
        ortak = c.git(yerel, "rev-parse", "--path-format=absolute", "--git-common-dir", hata_yok=True).strip()
        kayit = Path(c.yerel_yol(ortak) or ortak) / "devir" if ortak else None
        if not kayit or not kayit.is_dir():
            continue
        kartlar = c.devir.kartlar(kayit)
        aktif = sum(1 for k in kartlar.values() if k.get("durum") in ("aktif", "beklemede"))
        print(f"{p.ad}: {len(kartlar)} kart ({aktif} etkin), {len(c.devir.mesajlar(kayit))} mesaj, "
              f"{sum(1 for i in hepsi if i.proje == p.ad)} toparlanacak")
    for a in atlanan:
        print(f"  (atlandı) {a}")
    return 0


def temizle(b: Baglam) -> int:
    hepsi, _ = isler(b)
    if not hepsi:
        print("Toparlanacak devir kaydı yok.")
        return 0
    secilen = b.sec([f"{i.proje}: {i.etiket}" for i in hepsi], "Hangileri uygulansın?")
    hata = False
    for n in secilen:
        try:
            print(f"{hepsi[n].proje}: {uygula(hepsi[n])}")
        except Exception as e:  # noqa: BLE001
            print(f"{hepsi[n].proje}: yapılamadı: {e}", file=sys.stderr)
            hata = True
    return 1 if hata else 0


ARAC = Arac(
    ad="devir",
    baslik="Devir kayıtları",
    aciklama=f"Bayat kartlar ve eski mesajlar arşive (--gun N, varsayılan {VARSAYILAN_GUN}; --proje AD)",
    eylemler=[
        Eylem("durum", "projelere göre kart ve mesaj sayıları", durum, yazar=False),
        Eylem("temizle", "bayat kartları ve eski mesajları arşive taşı", temizle),
    ],
    uygunluk=lambda: None if (_PANO / "cekirdek.py").exists() else f"pano bulunamadı: {_PANO}",
    sira=20,
)
