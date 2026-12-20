"""pano komut satırı: arayüzsüz alt komutlar (Textual gerekmez) ve arayüzü başlatma."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import cekirdek as c
import skill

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


def evet_mi(soru: str) -> bool:
    if not sys.stdin.isatty():
        return False
    try:
        return input(f"{soru} [e/H] ").strip().lower() in ("e", "evet", "y", "yes")
    except EOFError:  # Windows'ta NUL da tty sayılır
        print()
        return False


def depo_yap_ve_bildir(yol: str) -> str:
    kok = c.depo_yap(yol)
    print(f"git deposu oluşturuldu: {kok} (dal: main, henüz commit yok)")
    return kok


def komut_depo(yol: str) -> int:
    depo_yap_ve_bildir(os.path.abspath(c.yerel_yol(yol) or yol))
    print(f"Panoya eklemek için: pano ekle \"{yol}\"")
    return 0


def komut_ekle(yol: str, ad: str | None, devirsiz: bool, depo_yap: bool = False, paylasilan: bool = False) -> int:
    """Panoya ekler (zaten kayıtlıysa geçer) ve devir dosyalarını projeye yazar (eksikse tamamlar).
    Klasör git deposu değilse: --depo-yap ile ya da terminalde onay alarak `git init` yapar."""
    kayitli = next((p for p in c.projeleri_oku() if p.ad == yol), None)
    if kayitli is None:
        yerel = os.path.abspath(c.yerel_yol(yol) or yol)
        try:
            kok = c.ana_klasor(yerel)
        except c.DepoDegil:
            print(f"uyarı: {yerel} bir git deposu değil.", file=sys.stderr)
            if not (depo_yap or evet_mi("Burada git deposu oluşturulsun mu? (git init -b main)")):
                print(f"Depo yapıp eklemek için:  pano ekle \"{yol}\" --depo-yap\n"
                      f"Yalnızca depo yapmak için: pano depo \"{yol}\"", file=sys.stderr)
                return 1
            kok = depo_yap_ve_bildir(yerel)
        kayitli = next((p for p in c.projeleri_oku() if c.ayni_yol(p.yol, kok)), None)
    if kayitli:
        print(f"zaten kayıtlı: {kayitli.ad} ({kayitli.yol})")
        pr = kayitli
    else:
        pr = c.proje_ekle(kok, ad)
        print(f"eklendi: {pr.ad} ({pr.yol})")
    if devirsiz:
        return 0
    kok = pr.yerel or pr.yol
    eksik = c.devir_eksikleri(kok, not paylasilan)
    if not eksik:
        print("devir dosyaları zaten kurulu" + ("" if paylasilan else " (yalnızca bu bilgisayar, git dışı)"))
    else:
        print(c.devir_kur(kok, not paylasilan))
    if sonuc := skill.varsayilani_kur(kok):
        print(sonuc)
    return 0


def komut_tara(klasor: str, derinlik: int, ekle: bool, atla: list[str] | None = None) -> int:
    import eylemler as e
    kayitli = [p.yerel or p.yol for p in c.projeleri_oku()]
    bulunan = e.depolari_tara(c.yerel_yol(klasor) or klasor, derinlik, atla)
    yeni = [b for b in bulunan if not any(c.ayni_yol(b, k) for k in kayitli)]
    for b in bulunan:
        print(("  kayıtlı  " if b not in yeni else "  yeni     ") + b)
    print(f"{len(bulunan)} depo, {len(yeni)} yeni" + ("" if ekle or not yeni else " · eklemek için: --ekle"))
    if ekle:
        for b in yeni:
            try:
                print(f"eklendi: {c.proje_ekle(b).ad}")
            except c.Hata as hata:
                print(f"atlandı: {b} ({hata})")
    return 0


def komut_temizle(yol: str, evet: bool) -> int:
    import eylemler as e
    kok = c.ana_klasor(yol)
    oz = c.proje_ozeti(c.Proje(ad=Path(kok).name, yol=c.saklama_yolu(kok)))
    if oz.hata:
        raise c.Hata(oz.hata)
    adaylar = e.temizlik_adaylari(oz)
    if not adaylar:
        print(f"'{oz.ana}' dalına girmiş, silinebilecek worktree ya da dal yok.")
        return 0
    for a in adaylar:
        print(("  silinebilir  " if a.uygun else "  atlanacak   ") + a.etiket + ("" if a.uygun else f"  ({a.neden})"))
    uygun = [a for a in adaylar if a.uygun]
    if not evet:
        print("Silmek için: pano temizle --evet (ya da panoda k ile seçerek)")
        return 0
    hata_var = False
    for a in uygun:
        try:
            print(e.temizle(kok, a))
        except c.Hata as hata:
            print(f"silinemedi: {hata}", file=sys.stderr)
            hata_var = True
    return 1 if hata_var else 0


def komut_gecmis(yol: str, sinir: int) -> int:
    import gecmis as gm
    for s in gm.gecmis(c.ana_klasor(yol), sinir):
        cizgi = "".join(k for k, _ in gm.cizgiye_cevir(s.grafik))
        if s.commit_mi:
            refler = "".join(f"[{r.ad}] " for r in s.refler)
            print(f"{cizgi:<12} {s.oid} {refler}{s.konu}  · {s.yazar}, {c.devir.yas(s.tarih)}")
        else:
            print(cizgi)
    return 0


def komut_git(yol: str, panel: str | None) -> int:
    """Git ekranını bulunulan worktree'de açar (ana klasöre değil: worktree'nin kendi dalı)."""
    ust = c.git(yol, "rev-parse", "--show-toplevel").strip()
    kok = c.yerel_yol(ust) or ust
    try:
        from gitekran import GitUygulamasi
    except ImportError as e:
        raise c.Hata(f"git ekranı için Textual gerekli ({e}). Kurulum: python kur.py yukle") from e
    GitUygulamasi(kok, panel).run()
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
    p.add_argument("--yenile", type=int, default=30, metavar="SN", help="arayüz kendini kaç saniyede bir yenilesin (0: kapalı)")
    p.add_argument("--git", choices=["lazygit", "pano"], default=None,
                   help="Enter/g hangi git arayüzünü açsın (varsayılan: PANO_GIT ortam değişkeni, yoksa lazygit; "
                        "lazygit kurulu değilse pano)")
    alt = p.add_subparsers(dest="komut")
    sk = alt.add_parser("kur", help="kütüphanedeki skill'leri geçerli projeye kur")
    sk.add_argument("yol", nargs="?", default=".")
    secim = sk.add_mutually_exclusive_group()
    secim.add_argument("--preset", help="kayıtlı seçim")
    secim.add_argument("--skill", nargs="+", help="özel seçim için skill adları")
    sk.add_argument("--ajan", nargs="+", choices=skill.AJANLAR, help="hedef asistanları sınırla")
    sk.add_argument("--onizle", action="store_true", help="dosya yazmadan planı göster")
    ls = alt.add_parser("skills", help="skill envanteri ve presetler")
    ls.add_argument("--ajan", choices=skill.AJANLAR)
    e = alt.add_parser("ekle", help="projeyi ekle, devir, proje günlüğü ve mimari belgelerini kur")
    e.add_argument("yol", nargs="?", default=".", help="depo yolu ya da kayıtlı proje adı (varsayılan: bulunulan klasör)")
    e.add_argument("--ad")
    e.add_argument("--devirsiz", action="store_true", help="devir dosyalarını yazma, yalnızca panoya ekle")
    e.add_argument("--paylasilan", action="store_true",
                   help="devir dosyalarını commit'lenmek üzere yaz (varsayılan: yalnızca bu bilgisayar, "
                        ".git/info/exclude ile git dışı; push'lanmaz)")
    e.add_argument("--depo-yap", action="store_true", help="klasör git deposu değilse sormadan 'git init -b main' yap")
    dp = alt.add_parser("depo", help="klasörü git deposu yap (git init -b main; dosyalara dokunmaz, commit atmaz)")
    dp.add_argument("yol", nargs="?", default=".")
    x = alt.add_parser("cikar", help="projeyi listeden çıkar (dosyalara dokunmaz)")
    x.add_argument("ad_veya_yol")
    ar = alt.add_parser("arsivle", help="projeyi silmeden listeden gizle")
    ar.add_argument("ad_veya_yol")
    av = alt.add_parser("arsivden", help="arşivdeki projeyi listeye geri getir")
    av.add_argument("ad_veya_yol")
    li = alt.add_parser("liste", help="kayıtlı projeler")
    li.add_argument("--arsiv", action="store_true", help="arşivdekileri göster")
    alt.add_parser("kopyalar", help="projelerin çalışma kopyaları; kaydedilmemiş iş kalanlar işaretli")
    o = alt.add_parser("ozet", help="bir deponun özeti (lazygit X)")
    o.add_argument("yol", nargs="?", default=".")
    d = alt.add_parser("dal", help="dalların ana dala göre durumu (lazygit Y)")
    d.add_argument("dal", nargs="?")
    d.add_argument("--kok", default=".")
    alt.add_parser("ayar", help="ayar dosyasının yolu")
    t = alt.add_parser("tara", help="klasör altındaki git depolarını bul (--ekle: listeye ekle)")
    t.add_argument("klasor", nargs="?", default=".")
    t.add_argument("--derinlik", type=int, default=3)
    t.add_argument("--ekle", action="store_true")
    t.add_argument("--atla", nargs="+", metavar="AD", help="girilmeyecek klasör adları")
    k = alt.add_parser("temizle", help="ana dala girmiş worktree ve dalları listele (--evet: sil)")
    k.add_argument("yol", nargs="?", default=".")
    k.add_argument("--evet", action="store_true")
    g = alt.add_parser("gecmis", help="commit grafiği")
    g.add_argument("yol", nargs="?", default=".")
    g.add_argument("-n", type=int, default=40)
    gt = alt.add_parser("git", help="pano'nun kendi git ekranı (commit, dal, birleştirme, stash, pull/push)")
    gt.add_argument("yol", nargs="?", default=".", help="depo ya da worktree klasörü (varsayılan: bulunulan)")
    gt.add_argument("--panel", choices=["status", "branch", "log", "stash"], help="açılışta gösterilecek sekme")
    r = alt.add_parser("rehber", help="kullanım rehberi (arayüzde: ?)")
    r.add_argument("--duz", action="store_true", help="biçimlendirmeden, olduğu gibi yaz")
    args = p.parse_args(argv)
    try:
        if args.komut == "kur":
            veri = skill.oku()
            adlar = skill.sec(veri, args.preset, args.skill)
            print("\n".join(skill.kur(c.yerel_yol(args.yol) or args.yol, veri, adlar, args.ajan,
                                      uygula=not args.onizle)))
            return 0
        if args.komut == "skills":
            veri = skill.oku()
            try:
                kok = skill.kok_bul(".")
            except c.Hata:
                kok = None
            for s in skill.envanter(veri, kok):
                if not args.ajan or args.ajan in s.ajanlar:
                    print(f"{s.kategori} · {s.ad} · {skill.etiket(s.ajanlar)} · {s.kaynak} · {s.dosya or ''}")
            for ad, skiller in veri["presetler"].items():
                print(f"Preset {ad}{' (varsayılan)' if ad == veri.get('varsayilan') else ''}: {', '.join(skiller)}")
            return 0
        if args.komut == "ekle":
            return komut_ekle(args.yol, args.ad, args.devirsiz, args.depo_yap, args.paylasilan)
        if args.komut == "depo":
            return komut_depo(args.yol)
        if args.komut == "cikar":
            pr = c.proje_cikar(args.ad_veya_yol)
            print(f"çıkarıldı: {pr.ad} ({pr.yol})")
            return 0
        if args.komut in ("arsivle", "arsivden"):
            pr = c.proje_arsivle(args.ad_veya_yol, arsiv=args.komut == "arsivle")
            print(f"{'arşivlendi' if pr.arsiv else 'geri getirildi'}: {pr.ad} ({pr.yol})")
            return 0
        if args.komut == "kopyalar":
            for g in c.worktree_grupla([c.proje_ozeti(pr) for pr in c.projeleri_oku() if pr.yerel]):
                if len(g["kopyalar"]) < 2:
                    continue
                print(f"{g['proje']} · {g['ana_yol']}")
                for k in g["kopyalar"]:
                    print(f"  {'!' if k['uyari'] else ' '} {k['dal'] or '(dal yok)':<36} {k['yol']}"
                          + ("  · kaydedilmemiş iş var, kimse çalışmıyor" if k["uyari"] else "  · kullanılıyor" if k["kullanimda"] else ""))
            return 0
        if args.komut == "liste":
            projeler = [p for p in c.projeleri_oku(arsivli=args.arsiv) if p.arsiv == args.arsiv]
            if not projeler:
                print(f"(kayıtlı proje yok; eklemek için: pano ekle <yol>) · {c.ayar_dosyasi()}")
            for pr in projeler:
                print(f"{pr.ad:<24} {pr.yol}" + ("" if pr.yerel else "  (bu ortamdan erişilemez)"))
            return 0
        if args.komut == "ozet":
            return komut_ozet(os.path.abspath(args.yol))
        if args.komut == "dal":
            return komut_dal(os.path.abspath(args.kok), args.dal)
        if args.komut == "tara":
            return komut_tara(os.path.abspath(args.klasor), args.derinlik, args.ekle, args.atla)
        if args.komut == "temizle":
            return komut_temizle(os.path.abspath(args.yol), args.evet)
        if args.komut == "gecmis":
            return komut_gecmis(os.path.abspath(args.yol), args.n)
        if args.komut == "rehber":
            return komut_rehber(args.duz)
        if args.komut == "git":
            return komut_git(os.path.abspath(c.yerel_yol(args.yol) or args.yol), args.panel)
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
    PanoUygulamasi(aralik=max(0, args.yenile), git_arayuzu=args.git).run()
    return 0
