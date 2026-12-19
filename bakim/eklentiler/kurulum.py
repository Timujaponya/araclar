"""kurulum: araclar'ın (devir, pano, bakim) bu bilgisayardaki kurulumu: durum ve kaldırma.

`kur.py kaldir` ile aynı işi yapar; ayrıca eski, tek başına kurulmuş `devir` (devir.py yukle) varsa onu da
kaldırmayı önerir. Proje listesi ve projelerdeki .git/devir/ kayıtları yerinde kalır.
"""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

from merkez import KOK, Arac, Baglam, Eylem

KUR = KOK / "kur.py"


def _kur():
    spec = importlib.util.spec_from_file_location("araclar_kur", KUR)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _tek_devir():
    """Eski tek başına devir kurulumu (devir.py yukle): (modül, klasör) ya da None."""
    d = _kur()._devir()
    klasor = d.varsayilan_klasor()
    return (d, klasor) if (klasor / "devir.py").exists() else None


def _hedef(k) -> Path | None:
    """kur.py'ye verilecek --klasor: bakim kurulu bir kopyadan (ör. ayrı bir dev kurulumundan) çalışıyorsa
    kendi kurulumu, depodan çalışıyorsa varsayılan kurulum (None). Böylece dev kopyası asıl kurulumu silmez."""
    kurulu = not (KOK / ".git").exists() and (KOK / "bin").is_dir()
    if kurulu and KOK.resolve() != k.varsayilan_klasor().resolve():
        return KOK
    return None


def durum(b: Baglam) -> int:
    k = _kur()
    kod = k.komut_durum(argparse.Namespace(klasor=_hedef(k)))
    if tek := _tek_devir():
        print(f"  ayrıca eski tek başına devir kurulumu: {tek[1]} (bakim kurulum kaldir kaldırabilir)")
    return kod


def kaldir(b: Baglam) -> int:
    k = _kur()
    hedef = _hedef(k)
    klasor = hedef or k.varsayilan_klasor()
    if (klasor / "pano").is_dir() or (klasor / "bakim").is_dir():
        b.baslik("araclar kurulumu")
        print(f"{klasor}: devir, pano, bakim, venv; başlatıcılar; PATH girişi"
              + ("" if hedef else "; Windows Terminal profili"))
        if b.onay("Bu kurulum kaldırılsın mı? (buradaki bakim komutu da gider)"):
            k.komut_kaldir(argparse.Namespace(klasor=hedef, path_ekleme=hedef is not None, evet=True))
    else:
        print(f"araclar kurulu değil: {klasor}")
    if tek := _tek_devir():
        d, kl = tek
        b.baslik("eski tek başına devir")
        print(str(kl))
        if b.onay("Kaldırılsın mı?"):
            d.komut_kaldir(None, True)
    return 0


ARAC = Arac(
    ad="kurulum",
    baslik="araclar kurulumu",
    aciklama="devir/pano/bakim kurulumunun durumu ve bu bilgisayardan kaldırılması",
    eylemler=[
        Eylem("durum", "kurulum, başlatıcılar, PATH, lazygit", durum, yazar=False),
        Eylem("kaldir", "araclar'ı (ve eski tek başına devir'i) kaldır", kaldir, yalniz_komut=True),
    ],
    uygunluk=lambda: None if KUR.exists() else f"kur.py bulunamadı: {KUR}",
    sira=90,
)
