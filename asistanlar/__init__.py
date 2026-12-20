"""Asistan adaptörleri. Pencere asistanları yalnızca buradan tanır.

Yeni asistan eklemek: bu klasöre <ad>.py koy, içinde Oturum'dan (ACP konuşuyorsa AcpOturumu'ndan)
türeyen sınıfı ADAPTOR adıyla bırak. Pencere için başka kayıt gerekmez:

    from .acp import AcpOturumu

    class YeniOturumu(AcpOturumu):
        BASLIK = "Yeni Asistan"
        KOMUT = "yeni"
        ARGLAR = ("acp",)
        KIPLER = {"planla": "plan", "sor": "default"}

    ADAPTOR = YeniOturumu

KIPLER'e yalnızca onayların gerçekten sorulduğu denenmiş modları yaz. Sözleşme testi
(test_asistanlar.py) yeni adaptörü kendiliğinden kapsar.
"""
import importlib
import pkgutil

from .temel import MODLAR, BaglantiKoptu, DisSohbet, Izin, Kota, KotaBitti, Oge, Oturum, Secenek  # noqa: F401


def bul(klasorler=__path__, paket=__name__):
    bulunan = {}
    for m in pkgutil.iter_modules(klasorler):
        if m.name == "gecis":  # bu paketi kendisi içe aktarır
            continue
        sinif = getattr(importlib.import_module(f"{paket}.{m.name}"), "ADAPTOR", None)
        if sinif:
            bulunan[m.name] = sinif
    return bulunan


ADAPTORLER = bul()


def modlar(ajan):
    """Asistanın desteklediği modlar: {"sor": "Sor", ...}"""
    return {m: ad for m, ad in MODLAR.items() if m in ADAPTORLER[ajan].KIPLER}


def oturum_ac(ajan, kok, **secenek):
    return ADAPTORLER[ajan](kok, **secenek)
