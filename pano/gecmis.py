"""Commit grafiği: `git log --graph` çıktısını şerit + commit satırlarına ayırır (yalnızca okur)."""
from __future__ import annotations

from dataclasses import dataclass, field

import cekirdek as c

AYRAC = "\x1f"
BICIM = AYRAC.join(["", "%h", "%D", "%s", "%an", "%cI"])
# git'in ASCII grafiğini çizgi karakterlerine çevir
CIZGI = {"*": "●", "|": "│", "/": "╱", "\\": "╲", "_": "_", "-": "─", ".": "·"}


@dataclass
class Ref:
    ad: str
    tur: str  # "head" (HEAD -> dal), "dal", "uzak", "etiket", "ayrik"


@dataclass
class GrafikSatiri:
    grafik: str  # git'in ham şerit kısmı ('*', '|', '/', '\\', boşluk)
    oid: str = ""
    refler: list[Ref] = field(default_factory=list)
    konu: str = ""
    yazar: str = ""
    tarih: str = ""

    @property
    def commit_mi(self) -> bool:
        return bool(self.oid)


def refleri_ayristir(metin: str) -> list[Ref]:
    """'%D' biçimi: 'HEAD -> main, origin/main, tag: v1, yan-dal'."""
    sonuc = []
    for parca in (p.strip() for p in metin.split(",")):
        if not parca:
            continue
        if parca.startswith("HEAD -> "):
            sonuc.append(Ref(parca.removeprefix("HEAD -> "), "head"))
        elif parca == "HEAD":
            sonuc.append(Ref("HEAD", "ayrik"))
        elif parca.startswith("tag: "):
            sonuc.append(Ref(parca.removeprefix("tag: "), "etiket"))
        elif "/" in parca and parca.split("/", 1)[0] in ("origin", "upstream") or parca.endswith("/HEAD"):
            sonuc.append(Ref(parca, "uzak"))
        else:
            sonuc.append(Ref(parca, "dal"))
    return sonuc


def gecmis_ayristir(metin: str) -> list[GrafikSatiri]:
    sonuc = []
    for satir in metin.splitlines():
        if AYRAC in satir:
            grafik, _, kalan = satir.partition(AYRAC)
            alan = kalan.split(AYRAC)
            alan += [""] * (5 - len(alan))
            sonuc.append(GrafikSatiri(grafik=grafik.rstrip(), oid=alan[0], refler=refleri_ayristir(alan[1]),
                                      konu=alan[2], yazar=alan[3], tarih=alan[4]))
        elif satir.strip():
            sonuc.append(GrafikSatiri(grafik=satir.rstrip()))
    return sonuc


def cizgiye_cevir(grafik: str) -> list[tuple[str, int]]:
    """Her karakter için (gösterilecek karakter, şerit no). Şerit no renk seçmek için."""
    return [(CIZGI.get(k, k), i // 2) for i, k in enumerate(grafik)]


def gecmis(kok: str, sinir: int = 300, tum_dallar: bool = True) -> list[GrafikSatiri]:
    argv = ["log", "--graph", "--date-order", f"-n{sinir}", f"--format={BICIM}", "--no-color"]
    if tum_dallar:
        argv.append("--all")
    return gecmis_ayristir(c.git(kok, *argv, hata_yok=True))


def commit_ayrinti(kok: str, oid: str) -> str:
    return c.git(kok, "show", "--stat", "--no-color", "--format=commit %H%nYazar: %an <%ae>%nTarih: %cI%n%n%B",
                 oid, hata_yok=True) or f"(commit okunamadı: {oid})"
