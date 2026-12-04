"""pano komut satırı: arayüzsüz alt komutlar (Textual gerekmez) ve arayüzü başlatma."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import cekirdek as c

SURUM = "0.1.0"


def _yas(oz: c.Durum | None) -> str:
    if oz is None or oz.onde is None:
        return "upstream yok"
    return f"↑{oz.onde} ↓{oz.geride} ({oz.upstream})"


def ozet_metni(oz: c.ProjeOzeti) -> list[str]:
    s = [f"# {oz.proje.ad} · {oz.proje.yerel or oz.proje.yol}"]
    if oz.hata:
        return s + [f"  ! {oz.hata}"]
    d = oz.durum
    s.append(f"  dal: {d.dal or '(ayrık HEAD)'} · değişen: {d.degisen} · {_yas(d)}")
    if oz.son:
        s.append(f"  son commit: {oz.son.oid} {oz.son.konu} ({oz.son.yazar}, {c.devir.yas(oz.son.tarih)})")
    s.append(f"  worktree'ler ({len(oz.worktreeler)}):")
    for w in oz.worktreeler:
        if w.hata:
            s.append(f"    - {w.yol}  [{w.dal or w.head[:8]}]  ! {w.hata}")
            continue
        wd = w.durum
        s.append(f"    - {w.yol}  [{w.dal or '(ayrık ' + w.head[:8] + ')'}]  değişen {wd.degisen if wd else '?'} · {_yas(wd)}")
    if oz.devir.kartlar:
        s.append("  devir kartları:")
        for ad, k in oz.devir.kartlar.items():
            s.append(f"    - {ad} · {k.get('durum', '?')} · {c.devir.yas(k.get('zaman'))} · {k.get('dal', '?')}: {k.get('gorev') or '-'}")
            if k.get("sonraki"):
                s.append(f"        sonraki: {k['sonraki']}")
    okunmamis = {a: n for a, n in oz.devir.okunmamis.items() if n}
    if okunmamis:
        s.append("  okunmamış mesaj: " + ", ".join(f"{a} {n}" for a, n in okunmamis.items()))
    for u in oz.devir.uyarilar:
        s.append(f"  ! {u}")
    return s


def komut_ozet(yol: str) -> int:
    kok = c.ana_klasor(yol)
    oz = c.proje_ozeti(c.Proje(ad=Path(kok).name, yol=c.saklama_yolu(kok)))
    print("\n".join(ozet_metni(oz)))
    return 1 if oz.hata else 0


def komut_dal(yol: str, dal: str | None) -> int:
    ana = c.ana_dal(yol)
    liste = c.dallar(yol, ana)
    if dal:
        liste = [d for d in liste if d.ad == dal]
        if not liste:
            raise c.Hata(f"dal yok: {dal}")
    print(f"ana dal: {ana}")
    for d in liste:
        if d.ad == ana:
            iliski = "(ana dal)"
        elif d.onde is None:
            iliski = "?"
        else:
            iliski = f"ana dala göre ↑{d.onde} ↓{d.geride}" + (" · birleştirilmiş" if d.birlesti else "")
        print(f"{'*' if d.gecerli else ' '} {d.ad:<40} {d.tarih[:16].replace('T', ' ')}  {iliski}  · {d.konu}")
    return 0


def komut_rehber(duz: bool) -> int:
    metin = c.rehber_metni()
    if not duz and sys.stdout.isatty():
        try:
            from rich.console import Console
            from rich.markdown import Markdown
        except ImportError:
            pass
        else:
            Console().print(Markdown(metin))
            return 0
    print(metin)
    return 0


def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="pano", description="Projeler, dallar, worktree'ler ve devir kartları için terminal panosu.")
    p.add_argument("--surum", action="version", version=f"pano {SURUM}")
    alt = p.add_subparsers(dest="komut")
    e = alt.add_parser("ekle", help="proje ekle (varsayılan: bulunulan klasörün deposu)")
    e.add_argument("yol", nargs="?", default=".")
    e.add_argument("--ad")
    x = alt.add_parser("cikar", help="projeyi listeden çıkar (dosyalara dokunmaz)")
    x.add_argument("ad_veya_yol")
    alt.add_parser("liste", help="kayıtlı projeler")
    o = alt.add_parser("ozet", help="bir deponun özeti (lazygit X)")
    o.add_argument("yol", nargs="?", default=".")
    d = alt.add_parser("dal", help="dalların ana dala göre durumu (lazygit Y)")
    d.add_argument("dal", nargs="?")
    d.add_argument("--kok", default=".")
    alt.add_parser("ayar", help="ayar dosyasının yolu")
    r = alt.add_parser("rehber", help="kullanım rehberi (arayüzde: ?)")
    r.add_argument("--duz", action="store_true", help="biçimlendirmeden, olduğu gibi yaz")
    args = p.parse_args(argv)
    try:
        if args.komut == "ekle":
            pr = c.proje_ekle(os.path.abspath(args.yol), args.ad)
            print(f"eklendi: {pr.ad} ({pr.yol})")
            return 0
        if args.komut == "cikar":
            pr = c.proje_cikar(args.ad_veya_yol)
            print(f"çıkarıldı: {pr.ad} ({pr.yol})")
            return 0
        if args.komut == "liste":
            projeler = c.projeleri_oku()
            if not projeler:
                print(f"(kayıtlı proje yok; eklemek için: pano ekle <yol>) · {c.ayar_dosyasi()}")
            for pr in projeler:
                print(f"{pr.ad:<24} {pr.yol}" + ("" if pr.yerel else "  (bu ortamdan erişilemez)"))
            return 0
        if args.komut == "ozet":
            return komut_ozet(os.path.abspath(args.yol))
        if args.komut == "dal":
            return komut_dal(os.path.abspath(args.kok), args.dal)
        if args.komut == "rehber":
            return komut_rehber(args.duz)
        if args.komut == "ayar":
            print(c.ayar_dosyasi())
            return 0
    except c.Hata as e:
        print(f"pano: {e}", file=sys.stderr)
        return 1
    try:
        from arayuz import PanoUygulamasi
    except ImportError as e:
        print(f"pano: arayüz için Textual gerekli ({e}). Kurulum: python kur.py yukle", file=sys.stderr)
        return 1
    PanoUygulamasi().run()
    return 0
