"""pano: kayıtlı projelerde ana dala girmiş worktree ve dalların temizliği, kopuk worktree kayıtlarının budanması.

Silme `pano temizle` ile aynı güvenli yoldan gider: `git worktree remove` (değişiklik varsa reddeder) ve
`git branch -d` (birleşmemişse reddeder); --force yok. Öteki ortamın (Windows/WSL) worktree'lerine dokunmaz.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass

from merkez import Arac, Baglam, Eylem, kardes_yolu

_PANO = kardes_yolu("pano")
if str(_PANO) not in sys.path:
    sys.path.insert(0, str(_PANO))


def _moduller():
    import cekirdek as c
    import eylemler as e
    return c, e


@dataclass
class Is:
    proje: str
    kok: str
    etiket: str
    aday: object | None = None  # eylemler.Aday; None: budama
    uygun: bool = True
    neden: str = ""


def _projeler(b: Baglam):
    c, _ = _moduller()
    hepsi = c.projeleri_oku()
    if secili := b.secenek("proje"):
        hepsi = [p for p in hepsi if p.ad == secili or c.ayni_yol(p.yerel or "", secili)]
        if not hepsi:
            raise c.Hata(f"kayıtlı proje yok: {secili} (pano liste)")
    return hepsi


def isler(b: Baglam) -> tuple[list[Is], list[str]]:
    """Bütün kayıtlı projelerdeki temizlik adayları ve atlanan projeler."""
    c, e = _moduller()
    sonuc: list[Is] = []
    atlanan: list[str] = []
    for p in _projeler(b):
        oz = c.proje_ozeti(p)
        if oz.hata:
            atlanan.append(f"{p.ad}: {oz.hata}")
            continue
        kok = p.yerel or ""
        for a in e.temizlik_adaylari(oz):
            sonuc.append(Is(p.ad, kok, a.etiket, a, a.uygun, a.neden))
        kopuk = [w for w in oz.worktreeler if not w.ciplak and not w.erisilebilir]
        if kopuk:
            # prune öteki ortamın worktree'lerini "yok" sanıp silebilir: yalnızca hepsi bu ortamınsa
            yabanci = [w for w in oz.worktreeler if not w.yerli]
            sonuc.append(Is(p.ad, kok, f"kopuk worktree kaydını buda ({len(kopuk)}): git worktree prune",
                            None, not yabanci, "öteki ortamın worktree'leri var; o taraftan buda" if yabanci else ""))
    return sonuc, atlanan


def durum(b: Baglam) -> int:
    hepsi, atlanan = isler(b)
    projeler = sorted({i.proje for i in hepsi})
    if not hepsi:
        print("Silinebilecek worktree, dal ya da kopuk kayıt yok.")
    for p in projeler:
        uygun = [i for i in hepsi if i.proje == p and i.uygun]
        diger = [i for i in hepsi if i.proje == p and not i.uygun]
        print(f"{p}: {len(uygun)} temizlenebilir" + (f", {len(diger)} atlanacak" if diger else ""))
    for a in atlanan:
        print(f"  (atlandı) {a}")
    return 0


def temizle(b: Baglam) -> int:
    c, e = _moduller()
    hepsi, atlanan = isler(b)
    for i in hepsi:
        if not i.uygun:
            print(f"  atlanacak  {i.proje}: {i.etiket}  ({i.neden})")
    for a in atlanan:
        print(f"  atlandı    {a}")
    uygun = [i for i in hepsi if i.uygun]
    if not uygun:
        print("Temizlenebilecek bir şey yok.")
        return 0
    secilen = b.sec([f"{i.proje}: {i.etiket}" for i in uygun], "Hangileri temizlensin?")
    if not secilen:
        return 0
    hata = False
    for n in secilen:
        i = uygun[n]
        try:
            if i.aday is None:
                c.git(i.kok, "worktree", "prune")
                print(f"{i.proje}: budandı")
            else:
                print(f"{i.proje}: {e.temizle(i.kok, i.aday)}")
        except c.Hata as h:
            print(f"{i.proje}: yapılamadı: {h}", file=sys.stderr)
            hata = True
    return 1 if hata else 0


ARAC = Arac(
    ad="pano",
    baslik="Worktree ve dallar",
    aciklama="Kayıtlı projelerde ana dala girmiş worktree/dallar ve kopuk worktree kayıtları (--proje AD: tek proje)",
    eylemler=[
        Eylem("durum", "projelere göre temizlenebilecekler", durum, yazar=False),
        Eylem("temizle", "seç ve güvenli biçimde sil (force yok)", temizle),
    ],
    uygunluk=lambda: None if (_PANO / "cekirdek.py").exists() else f"pano bulunamadı: {_PANO}",
    sira=10,
)
