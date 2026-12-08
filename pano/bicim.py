"""pano arayüzlerinin ortak Rich biçimleri: renkler, commit grafiği, ref rozetleri (Textual gerekmez)."""
from __future__ import annotations

from rich.text import Text

import cekirdek as c
import gecmis as gm

RENK = {c.SORUN: "bold red", c.IS: "yellow", c.BILGI: "cyan", c.TEMIZ: "green"}
SERIT = ["#4ea1ff", "#f07178", "#c3e88d", "#ffcb6b", "#c792ea", "#89ddff", "#f78c6c", "#82aaff"]
REF_STILI = {"head": "bold reverse #4ea1ff", "dal": "bold #89ddff", "uzak": "#c792ea", "etiket": "bold #ffcb6b",
             "ayrik": "bold reverse red"}


def kisa_tarih(iso: str) -> str:
    return iso[:16].replace("T", " ")


def grafik_metni(satir: gm.GrafikSatiri) -> Text:
    t = Text()
    for karakter, serit in gm.cizgiye_cevir(satir.grafik):
        t.append(karakter, style=SERIT[serit % len(SERIT)] if karakter.strip() else "")
    return t


def refler_metni(refler: list[gm.Ref]) -> Text:
    t = Text()
    for r in refler:
        t.append(f" {r.ad} ", style=REF_STILI[r.tur])
        t.append(" ")
    return t
