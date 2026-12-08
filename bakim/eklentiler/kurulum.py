"""kurulum: araclar'ın (devir, pano, bakim) bu bilgisayardaki kurulumu: durum ve kaldırma.

`kur.py kaldir` ile aynı işi yapar; ayrıca eski, tek başına kurulmuş `devir` (devir.py yukle) varsa onu da
kaldırmayı önerir. Proje listesi ve projelerdeki .git/devir/ kayıtları yerinde kalır.
"""
from __future__ import annotations

import argparse
import importlib.util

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


def durum(b: Baglam) -> int:
    kod = _kur().komut_durum(argparse.Namespace(klasor=None))
    if tek := _tek_devir():
        print(f"  ayrıca eski tek başına devir kurulumu: {tek[1]} (bakim kurulum kaldir kaldırabilir)")
    return kod


def kaldir(b: Baglam) -> int:
    k = _kur()
    klasor = k.varsayilan_klasor()
    if (klasor / "pano").is_dir() or (klasor / "bakim").is_dir():
        b.baslik("araclar kurulumu")
        print(f"{klasor}: devir, pano, bakim, venv; başlatıcılar; PATH girişi; Windows Terminal profili")
        if b.onay("araclar bu bilgisayardan kaldırılsın mı? (bakim komutu da gider)"):
            k.komut_kaldir(argparse.Namespace(klasor=None, path_ekleme=False, evet=True))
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
        Eylem("kaldir", "araclar'ı (ve eski tek başına devir'i) kaldır", kaldir),
    ],
    uygunluk=lambda: None if KUR.exists() else f"kur.py bulunamadı: {KUR}",
    sira=90,
)
