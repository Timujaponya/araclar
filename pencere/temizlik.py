"""Sohbet penceresindeki temizlik: bakim'in geliştirici eklentisiyle aynı kurallar, yalnızca seçili proje için.

Tarama hiçbir şey silmez. Seçilenler ~/.trash altına taşınır; diskte yer, `bakim sistem cop` ile çöp boşaltılınca açılır.
"""
import sys
from pathlib import Path

from bakim import merkez as bakim

sys.modules.setdefault("merkez", bakim)  # eklentiler merkezi bu adla içe aktarır
from bakim.eklentiler import gelistirici  # noqa: E402


def _sozluk(aday, yol):
    return {"yol": str(yol), "ad": yol.name, "tur": aday.ad.split(" · ")[0], "boyut": bakim.boyut(yol),
            "maliyet": aday.maliyet, "engel": aday.engel, "mtime": yol.stat().st_mtime}


def tara(kok, dur=lambda: False, bulundu=lambda aday: None):
    """{adaylar, korunan, durduruldu}. `bulundu` her adayda çağrılır; `dur` doğru dönünce eldekilerle biter."""
    kok, adaylar = Path(kok), []

    def ekle(aday):
        for yol in aday.yollar:
            try:
                oge = _sozluk(aday, yol)
            except OSError:
                continue
            adaylar.append(oge)
            bulundu(oge)
    gelistirici.projeleri_tara([kok], surecler=gelistirici.calisan_surecler(), dur=dur, bulundu=ekle)
    secilen = {Path(a["yol"]).name for a in adaylar}
    try:
        diger = sorted(p.name for p in kok.iterdir() if p.is_dir() and p.name not in secilen)
    except OSError:
        diger = []
    return {"adaylar": bakim.maliyet_sirala(adaylar), "durduruldu": bool(dur()),
            "korunan": bakim.haric_nedenleri(kok, diger[:40], gelistirici.haric_ayari())}


def tasi(adaylar):
    """Taranmış adayları yeniden doğrulayıp çöpe taşır: [{yol, ad, boyut, basarili, neden}]"""
    surecler, sonuc = gelistirici.calisan_surecler(), []
    for a in adaylar:
        yol, neden = Path(a["yol"]), a["engel"]
        if not neden:
            neden = bakim.aday_dogrula(yol, a["mtime"], a["boyut"])["neden"]
        if not neden:
            neden = gelistirici.koruma(yol, surecler)
        if not neden:
            try:
                bakim.geri_donusume_tasi(yol)
            except OSError as hata:
                neden = f"Taşınamadı: {hata.strerror or hata}"
        sonuc.append({**a, "basarili": not neden, "neden": neden})
    return sonuc
