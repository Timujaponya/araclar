#!/usr/bin/env python3
"""
devir: aynı depoda çalışan yapay zekâ asistanları (Claude Code, Codex, Antigravity, ...) arasında iş devri.

Kayıt deponun git ortak klasöründe durur (<.git>/devir/): aynı deponun bütün çalışma
klasörleri (worktree) aynı kaydı görür, başka depolar görmez, commit'e girmez.

  devir.py durum   [--ajan AD] [--tam | --kisa] [--mesaj NO ...] [--isaretleme]
                   özet: açık kartlar, çakışmalar ve AD'ye gelen okunmamış mesajlar
                   (--tam: bütün kartlar ve AD'nin bütün mesajları kısaltılmadan; --mesaj: yalnızca o
                   numaralı mesajların tamamı; --isaretleme: okundu sayma)
  devir.py kaydet  --ajan AD [--gorev ..] [--durum aktif|beklemede|bitti] [--alan GLOB ...]
                   [--test ..] [--sonraki ..] [--karar ..] [--not ..]
  devir.py devral  --ajan AD [--kimden AD]  kesintiden sonra son görevle devam et
  devir.py devret  --ajan AD --kime AD [--sonraki ..] [--test ..] [--karar ..] [--not ..]
                   açık işi başka asistana bırak: kart beklemede, alıcıya mesaj
  devir.py birak   --ajan AD                 kartı boşta yap, alanı bırak
  devir.py mesaj   --ajan AD --kime AD|hepsi METİN
  devir.py kur     [HEDEF_DEPO]             aracı, skill'leri ve yönerge bloğunu depoya kur
                                            (verilmezse içinde bulunulan depo)
  devir.py yukle   [--klasor DIR] [--path-ekleme]
                   bu makineye kur: her yerden çalışan `devir` komutu (Windows: PowerShell,
                   cmd, Git Bash; WSL/Linux/macOS: ~/.local/bin)
  devir.py kaldir  [--klasor DIR] [--path-ekleme]

Yalnızca Python standart kütüphanesi ve git gerekir.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SURUM = "1.5.0"
BURASI = Path(__file__).resolve().parent
DAGITIM = ("devir.py", "SKILL.md", "yonerge.md", "README.md")
PATH_ISARETI = "# devir: ~/.local/bin PATH'te"
AD = re.compile(r"^[a-z0-9_-]{1,32}$")
DURUMLAR = ("aktif", "beklemede", "bitti", "boşta")
METIN_ALANLARI = ("gorev", "test", "sonraki", "karar", "not")
BLOK_BAS, BLOK_SON = "<!-- devir:basla -->", "<!-- devir:bitti -->"
EN_FAZLA_DEGISEN = 40
# `durum` özetinin sınırları. Kısaltılan her metin "…" ile, saklanan her şey sayısıyla belirtilir; tamamı --tam ile.
OZET_METIN = 110        # başka asistanın kartındaki bir alan
OZET_KENDI = 300        # kendi kartın ya da sana devredilen kart
OZET_MESAJ = 150        # tek mesaj
OZET_MESAJ_SAYISI = 5   # en yeni kaç okunmamış mesaj gösterilir
OZET_KART_SAYISI = 4    # başka asistanların kaç açık kartı ayrıntılı gösterilir
OZET_TEK_SATIR = 6      # sonraki kaç açık kart tek satırla gösterilir; kalanı yalnızca sayılır
OZET_NOT = 500          # ortak proje notları
# CLAUDE.md'de tek başına "@AGENTS.md" satırı: Claude Code AGENTS.md'yi içe aktarır, blok orada bir kez durur.
AGENTS_AKTARIMI = re.compile(r"^@(?:\./)?AGENTS\.md[ \t]*$", re.M)


class Hata(Exception):
    pass


# --- git ---------------------------------------------------------------------

def wsl_yolu(yol: str) -> str | None:
    """'C:/a/b' veya 'C:\\a\\b' -> '/mnt/c/a/b'. Windows sürücü yolu değilse None."""
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", yol.strip())
    if not m:
        return None
    return f"/mnt/{m.group(1).lower()}/" + m.group(2).replace("\\", "/")


def git_ortami(kok: Path, posix: bool | None = None) -> dict[str, str]:
    """
    Windows git'in açtığı worktree'de '.git' dosyası 'gitdir: C:/...' içerir; WSL'deki git bunu
    çözemez. Böyle bir durumda yolu /mnt/<sürücü>/ biçimine çevirip GIT_DIR ve GIT_WORK_TREE verir.
    Diğer her durumda boş (git kendisi bulur).
    """
    if posix is None:
        posix = os.name != "nt"
    if not posix:
        return {}
    for klasor in (kok, *kok.parents):
        nokta_git = klasor / ".git"
        if nokta_git.is_dir():
            return {}
        if nokta_git.is_file():
            metin = nokta_git.read_text("utf-8", errors="replace").strip()
            if metin.startswith("gitdir:") and (cevrik := wsl_yolu(metin[len("gitdir:"):].strip())):
                return {"GIT_DIR": cevrik, "GIT_WORK_TREE": str(klasor)}
            return {}
    return {}


def git(kok: Path, *args: str) -> str:
    ek = git_ortami(kok)
    ortam = {**os.environ, **ek} if ek else None
    try:
        r = subprocess.run(["git", "-C", str(kok), *args], capture_output=True, text=True, encoding="utf-8", env=ortam,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError as e:
        raise Hata("git bulunamadı") from e
    if r.returncode != 0:
        raise Hata(f"git {' '.join(args)}: {r.stderr.strip() or 'başarısız'}")
    # Porcelain çıktısında ilk sütun boş olabilir (hazırlanmamış değişiklik).
    return r.stdout.rstrip("\r\n") if args[0] == "status" else r.stdout.strip()


def _ortak_klasor(kok: Path) -> Path | None:
    """Ortak git klasörünü git'i çalıştırmadan bulur. Alışılmış düzen değilse None; o zaman git'e sorulur."""
    if os.environ.get("GIT_DIR") or os.environ.get("GIT_COMMON_DIR") or not Path(kok).is_dir():
        return None
    try:
        kok = Path(kok).resolve()
        for klasor in (kok, *kok.parents):
            if (klasor / "HEAD").is_file() and (klasor / "objects").is_dir():
                return None  # çıplak depo ya da .git'in içi
            nokta_git = klasor / ".git"
            if nokta_git.is_dir():
                duzgun = (nokta_git / "HEAD").is_file() and (nokta_git / "objects").is_dir() and not (nokta_git / "commondir").exists()
                return nokta_git if duzgun else None
            if nokta_git.is_file():
                metin = nokta_git.read_text("utf-8").strip()
                if not metin.startswith("gitdir:") or os.name != "nt" and wsl_yolu(metin[len("gitdir:"):].strip()):
                    return None
                hedef = (klasor / metin[len("gitdir:"):].strip()).resolve()
                if not (hedef / "HEAD").is_file():
                    return None
                ortak = hedef / "commondir"
                return (hedef / ortak.read_text("utf-8").strip()).resolve() if ortak.is_file() else hedef
    except (OSError, UnicodeDecodeError):
        pass
    return None


def kayit_klasoru(kok: Path) -> Path:
    if hazir := _ortak_klasor(kok):
        return hazir / "devir"
    try:
        ortak = git(kok, "rev-parse", "--path-format=absolute", "--git-common-dir")
    except Hata as e:
        raise Hata(f"{kok} bir git deposu değil; devir kaydı deponun git klasöründe tutulur. ({e})") from e
    return Path(ortak) / "devir"


def git_bilgisi(kok: Path) -> dict:
    # Dal, durumun ilk satırından gelir: "## dal...uzak [önde 1]". Her git süreci Windows'ta ~45 ms.
    ilk, *satirlar = git(kok, "status", "--porcelain", "--branch", "--untracked-files=all").splitlines()
    degisen = [satir[3:].split(" -> ")[-1].strip('"') for satir in satirlar]
    try:
        klasor, head = git(kok, "rev-parse", "--show-toplevel", "--short", "HEAD").splitlines()
        dal = "" if ilk == "## HEAD (no branch)" else ilk[3:].split("...")[0].split(" ")[0]
    except (Hata, ValueError):  # henüz commit yok
        klasor, head, dal = git(kok, "rev-parse", "--show-toplevel"), "", git(kok, "branch", "--show-current")
    return {
        "dal": dal or "(ayrık HEAD)",
        "head": head,
        "klasor": klasor,
        "degisen": degisen[:EN_FAZLA_DEGISEN],
        "degisen_sayisi": len(degisen),
    }


# --- depolama ----------------------------------------------------------------

def ad_dogrula(ad: str, ne: str = "ajan") -> str:
    ad = ad.lower()
    if not AD.match(ad):
        raise Hata(f"geçersiz {ne} adı: {ad!r} (küçük harf, rakam, '_' ve '-'; en fazla 32)")
    return ad


def yaz_atomik(yol: Path, metin: str, satir_sonu: str = "\n") -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    fd, gecici = tempfile.mkstemp(dir=yol.parent, prefix=".yaz-")
    with os.fdopen(fd, "w", encoding="utf-8", newline=satir_sonu) as f:
        f.write(metin)
    os.replace(gecici, yol)


def kartlar(kayit: Path) -> dict[str, dict]:
    sonuc = {}
    klasor = kayit / "kartlar"
    if klasor.is_dir():
        for dosya in sorted(klasor.glob("*.json")):
            try:
                sonuc[dosya.stem] = json.loads(dosya.read_text("utf-8"))
            except (OSError, json.JSONDecodeError):
                sonuc[dosya.stem] = {"gorev": "(kart okunamadı)"}
    # Devredenin dosyası değişmez. Yalnızca devralınan sürüm pasif görünür.
    for alan, kart in sonuc.items():
        for ad, zaman in kart.get("devirler", {}).items():
            kaynak = sonuc.get(ad)
            if kaynak and zaman and kaynak.get("zaman") == zaman:
                kaynak["durum"] = "devredildi"
                kaynak["devralan"] = alan
    return sonuc


def kart_yaz(kayit: Path, ajan: str, kart: dict) -> None:
    yaz_atomik(kayit / "kartlar" / f"{ajan}.json", json.dumps(kart, ensure_ascii=False, indent=2) + "\n")


def mesajlar(kayit: Path) -> list[dict]:
    dosya = kayit / "mesajlar.jsonl"
    if not dosya.exists():
        return []
    sonuc = []
    for satir in dosya.read_text("utf-8").splitlines():
        try:
            sonuc.append(json.loads(satir))
        except json.JSONDecodeError:
            continue
    return sonuc


def simdi() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def yas(zaman: str | None) -> str:
    if not zaman:
        return "?"
    try:
        fark = datetime.now(timezone.utc) - datetime.fromisoformat(zaman)
    except ValueError:
        return "?"
    dakika = int(fark.total_seconds() // 60)
    if dakika < 60:
        return f"{dakika} dk önce"
    if dakika < 48 * 60:
        return f"{dakika // 60} sa önce"
    return f"{dakika // 1440} gün önce"


# --- çakışma -----------------------------------------------------------------

def _sabit_kok(desen: str) -> str:
    """Desenin joker öncesi kısmı: 'addons/core/**' -> 'addons/core/'."""
    m = re.search(r"[*?\[]", desen)
    return desen if m is None else desen[: m.start()]


def desenler_kesisir(a: str, b: str) -> bool:
    a, b = a.replace("\\", "/").lstrip("./"), b.replace("\\", "/").lstrip("./")
    if fnmatch.fnmatch(a, b) or fnmatch.fnmatch(b, a):
        return True
    ka, kb = _sabit_kok(a), _sabit_kok(b)
    return ka.startswith(kb) or kb.startswith(ka) if (ka and kb) else False


def cakismalar(ajan: str, kart: dict, tum: dict[str, dict]) -> list[str]:
    # Beklemedeki kart alan bilgisini devralacak asistana bırakır.
    if kart.get("durum") != "aktif":
        return []
    benim = list(kart.get("alan", [])) + list(kart.get("degisen", []))
    sonuc = []
    for diger, dk in tum.items():
        if diger == ajan or dk.get("durum") != "aktif":
            continue
        onun = list(dk.get("alan", [])) + list(dk.get("degisen", []))
        ortak = sorted({f"{x} ↔ {y}" for x in kart.get("alan", []) for y in onun if desenler_kesisir(x, y)}
                       | {f"{x} ↔ {y}" for x in benim for y in dk.get("alan", []) if desenler_kesisir(x, y)})
        if ortak:
            fazla = f" (+{len(ortak) - 5} eşleşme)" if len(ortak) > 5 else ""
            sonuc.append(f"ÇAKIŞMA: {diger} aynı alanda çalışıyor ({kirp(dk.get('gorev') or '?', OZET_METIN)}): "
                         + "; ".join(ortak[:5]) + fazla)
    return sonuc


# --- komutlar ----------------------------------------------------------------

def kirp(metin: str, sinir: int) -> str:
    """Tek satıra indirir; sınırı aşarsa sözcük sonunda keser ve "…" koyar."""
    metin = " ".join(str(metin).split())
    if len(metin) <= sinir:
        return metin
    kisa = metin[:sinir - 1]
    return (kisa.rsplit(" ", 1)[0] if " " in kisa[sinir // 2:] else kisa) + "…"


def kart_ozeti(ajan: str, k: dict, sinir: int, burasi: str) -> list[str]:
    """Açık kartın kısa hali: devralmak ve çakışmamak için gereken alanlar."""
    klasor = k.get("klasor") or "?"
    satirlar = [f"## {ajan} · {k.get('durum', '?')} · {yas(k.get('zaman'))}"
                + (f" · devredilen: {k['devredilen']}" if k.get("devredilen") and k.get("durum") == "beklemede" else ""),
                f"  dal: {k.get('dal', '?')} @ {k.get('head', '?')} · klasör: "
                + ("bu klasör" if yerel_klasor(klasor) == yerel_klasor(burasi) else klasor)
                + (f" · commit edilmemiş: {k['degisen_sayisi']}" if k.get("degisen_sayisi") else "")]
    alanlar = [("gorev", "görev"), ("alan", "alan"), ("karar", "açık karar"), ("sonraki", "sonraki")]
    if sinir >= OZET_KENDI:
        alanlar[2:2] = [("test", "son test"), ("not", "not")]
    for alan, etiket in alanlar:
        if deger := k.get(alan):
            satirlar.append(f"  {etiket}: {kirp(', '.join(deger) if isinstance(deger, list) else deger, sinir)}")
    return satirlar


def kart_metni(ajan: str, k: dict, kisa: bool) -> list[str]:
    bas = f"## {ajan} · {k.get('durum', '?')} · {yas(k.get('zaman'))}"
    satirlar = [bas, f"  görev: {k.get('gorev') or '-'}"]
    if k.get("devredilen") and k.get("durum") == "beklemede":
        satirlar.append(f"  devredilen: {k['devredilen']}")
    if k.get("devralan"):
        satirlar.append(f"  devralan: {k['devralan']}")
    satirlar.append(f"  dal: {k.get('dal', '?')} @ {k.get('head', '?')} · klasör: {k.get('klasor', '?')}")
    if k.get("alan"):
        satirlar.append(f"  alan: {', '.join(k['alan'])}")
    if not kisa:
        n = k.get("degisen_sayisi", 0)
        if n:
            liste = ", ".join(k.get("degisen", [])[:10]) + (" …" if n > 10 else "")
            satirlar.append(f"  commit edilmemiş ({n}): {liste}")
        for alan, etiket in (("test", "son test"), ("karar", "açık karar"), ("not", "not")):
            if k.get(alan):
                satirlar.append(f"  {etiket}: {k[alan]}")
    if k.get("sonraki"):
        satirlar.append(f"  sonraki: {k['sonraki']}")
    return satirlar


def mesaj_satiri(no: int, m: dict, sinir: int | None = None) -> str:
    metin = m.get("metin") or ""
    return f"- #{no} {m.get('kimden')} ({yas(m.get('zaman'))}): {kirp(metin, sinir) if sinir else metin}"


def komut_durum(kok: Path, ajan: str | None, kisa: bool, isaretle: bool = True, tam: bool = False,
                mesaj_no: list[int] | None = None) -> int:
    kayit = kayit_klasoru(kok)
    hepsi = mesajlar(kayit)
    if mesaj_no:
        gecersiz = [str(no) for no in mesaj_no if not 1 <= no <= len(hepsi)]
        if gecersiz:
            raise Hata(f"böyle bir mesaj yok: {', '.join(gecersiz)} (kayıtta {len(hepsi)} mesaj var)")
        print("\n".join(mesaj_satiri(no, hepsi[no - 1]) for no in mesaj_no))
        return 0

    tum = kartlar(kayit)
    print(f"# Devir kaydı · {kayit}")
    if not tum:
        print("(henüz kart yok)")
    kisaltildi = False
    if tam:
        for ad, k in tum.items():
            print("\n".join(kart_metni(ad, k, kisa)))
    elif tum:
        kisaltildi = _kart_ozetleri(kok, ajan, tum, kisa)
    try:
        ortak = (kayit / "notlar.md").read_text("utf-8").strip()  # sohbet penceresindeki ortak proje notu
    except (OSError, UnicodeDecodeError):
        ortak = ""
    if ortak:
        if not tam and len(ortak) > OZET_NOT:
            ortak, kisaltildi = ortak[:OZET_NOT].rstrip() + "…", True
        print(f"## Ortak proje notları (kullanıcı yazdı)\n{ortak}")
    for ad, k in tum.items():
        for uyari in cakismalar(ad, k, tum):
            if ajan is None or ad == ajan:
                print(f"! {ad}: {uyari}")

    if ajan:
        okundu_dosya = kayit / "okundu" / f"{ajan}.txt"
        try:
            okundu = int(okundu_dosya.read_text("utf-8").strip())
        except (OSError, ValueError):
            okundu = 0
        gelen = [(no, m) for no, m in enumerate(hepsi, 1) if m.get("kime") in (ajan, "hepsi") and m.get("kimden") != ajan]
        yeni = [(no, m) for no, m in gelen if no > okundu]
        gosterilen = yeni if tam else yeni[-OZET_MESAJ_SAYISI:]
        gizli = yeni[:len(yeni) - len(gosterilen)]
        if yeni:
            print(f"\n# {ajan} için {len(yeni)} yeni mesaj")
            if gizli:
                print(f"- daha eski {len(gizli)} mesaj gösterilmedi ve okunmamış kaldı (#{gizli[0][0]}–#{gizli[-1][0]}); "
                      "hepsi: --tam")
            for no, m in gosterilen:
                satir = mesaj_satiri(no, m, None if tam else OZET_MESAJ)
                kisaltildi |= satir.endswith("…")
                print(satir)
        if tam and len(gelen) > len(yeni):
            print(f"\n# {ajan} için daha önce okunan {len(gelen) - len(yeni)} mesaj")
            for no, m in gelen[:len(gelen) - len(yeni)]:
                print(mesaj_satiri(no, m))
        # Gösterilmeyen mesaj okundu sayılmaz: kaydın sayacı tek sayıdır, bu yüzden hiçbiri ilerletilmez.
        if isaretle and not gizli:
            yaz_atomik(okundu_dosya, str(len(hepsi)))
    if kisaltildi:
        print("\n(… ile biten metinler kısaltıldı. Tamamı: durum --tam; tek mesaj: durum --mesaj NO)")
    return 0


def _kart_ozetleri(kok: Path, ajan: str | None, tum: dict[str, dict], kisa: bool) -> bool:
    """Açık kartların özetini basar, kapalıları tek satırda sayar. Kısaltılan metin varsa True."""
    acik = {ad: k for ad, k in tum.items() if k.get("durum") not in ("bitti", "boşta", "devredildi")}

    def ilgili(ad: str) -> bool:
        return ajan is not None and (ad == ajan or acik[ad].get("devredilen") == ajan and acik[ad].get("durum") == "beklemede")

    # Önce kendi kartın ve sana devredilenler, sonra en yeni kayıt.
    yeniden_eskiye = sorted(acik, key=lambda ad: acik[ad].get("zaman") or "", reverse=True)
    sira = sorted(yeniden_eskiye, key=lambda ad: not ilgili(ad))
    burasi = _calisma_koku(kok)
    satirlar, ayrintili, tek_satir = [], 0, 0
    for ad in sira:
        if ilgili(ad) or ayrintili < OZET_KART_SAYISI:
            ayrintili += not ilgili(ad)
            satirlar += kart_ozeti(ad, acik[ad], OZET_KENDI if ilgili(ad) and not kisa else OZET_METIN, burasi)
        else:
            tek_satir += 1
            if tek_satir > OZET_TEK_SATIR:
                continue
            satirlar.append(f"## {ad} · {acik[ad].get('durum', '?')} · {yas(acik[ad].get('zaman'))} · "
                            f"{kirp(acik[ad].get('gorev') or '-', 80)}")
    if tek_satir > OZET_TEK_SATIR:
        satirlar.append(f"Açık kart daha: {tek_satir - OZET_TEK_SATIR} (görmek için --tam)")
    if not acik:
        satirlar.append("(açık kart yok)")
    if ajan in tum and ajan not in acik:
        devralan = f", devralan: {tum[ajan]['devralan']}" if tum[ajan].get("devralan") else ""
        satirlar.append(f"Senin kartın: {tum[ajan].get('durum')}{devralan} · {kirp(tum[ajan].get('gorev') or '-', OZET_METIN)}")
    if kapali := len(tum) - len(acik):
        satirlar.append(f"Kapalı kart: {kapali} (bitti, boşta ya da devredildi; görmek için --tam)")
    print("\n".join(satirlar))
    return any(satir.endswith("…") for satir in satirlar)


def _calisma_koku(kok: Path) -> str:
    """Komutun çalıştığı çalışma klasörünün kökü (git çalıştırmadan)."""
    kok = Path(kok).resolve()
    return next((k for k in (kok, *kok.parents) if (k / ".git").exists()), kok).as_posix()


def komut_kaydet(kok: Path, ajan: str, args: argparse.Namespace) -> int:
    kayit = kayit_klasoru(kok)
    tum = kartlar(kayit)
    kart = dict(tum.get(ajan, {}))
    if kart.get("devralan"):
        if not args.gorev or args.durum != "aktif":
            raise Hata(f"Bu işi {kart['devralan']} devraldı. Yeni görev için --gorev ve --durum aktif kullan.")
        kart = {"devirler": kart.get("devirler", {})}
    for alan in METIN_ALANLARI:
        deger = getattr(args, alan)
        if deger is not None:
            kart[alan] = deger.strip()
    if args.alan is not None:
        kart["alan"] = [a for a in args.alan if a]
    kart["durum"] = args.durum or kart.get("durum") or "aktif"
    if kart["durum"] != "beklemede":
        kart.pop("devredilen", None)
    kart.update(git_bilgisi(kok))
    kart["zaman"] = simdi()
    kart_yaz(kayit, ajan, kart)
    print(f"{ajan} kartı kaydedildi ({kart['durum']}, {kart['dal']} @ {kart['head']}).")
    # İlk okumadan sonra başka bir asistan da aynı alanı kaydetmiş olabilir.
    for uyari in cakismalar(ajan, kart, kartlar(kayit)):
        print(uyari)
    return 0


def yerel_klasor(klasor: str) -> str:
    """Karttaki çalışma klasörünün bu ortamdaki yazılışı (Windows ↔ WSL)."""
    if os.name != "nt":
        return wsl_yolu(klasor) or klasor
    yol = re.fullmatch(r"/mnt/([a-zA-Z])/(.*)", klasor)
    return f"{yol[1]}:/{yol[2]}" if yol else klasor


def devral(kok: Path, ajan: str, kimden: str | None = None) -> tuple[str, dict]:
    """Açık kartı devralır; (kaynak asistan, yeni kart) döndürür. Çalışma dosyalarına dokunmaz."""
    kayit = kayit_klasoru(kok)
    kayit.mkdir(parents=True, exist_ok=True)
    # İki devral isteğini sırala. Süreç kapanınca işletim sistemi kilidi bırakır.
    with (kayit / "devral.lock").open("a+b") as kilit:
        if os.name == "nt":
            import msvcrt
            kilit.seek(0)
            msvcrt.locking(kilit.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(kilit, fcntl.LOCK_EX)
        tum = kartlar(kayit)
        kendi = tum.get(ajan, {})
        if kendi.get("durum") in ("aktif", "beklemede"):
            raise Hata("Kendi açık kartın var. Aynı işe devam et veya ayrı ajan adı kullan.")
        adaylar = {ad: k for ad, k in tum.items() if ad != ajan
                   and k.get("durum") in ("aktif", "beklemede") and (not kimden or kimden == ad)}
        if not adaylar:
            raise Hata("Devralınabilecek açık kart yok. Son durumu ve git farklarını incele.")
        if len(adaylar) > 1:  # bana devredilmiş tek iş varsa seçim bellidir
            bana = {ad: k for ad, k in adaylar.items() if k.get("durum") == "beklemede" and k.get("devredilen") == ajan}
            adaylar = bana if len(bana) == 1 else adaylar
        if len(adaylar) > 1:
            raise Hata("Birden fazla açık iş var. --kimden ile seç: " + ", ".join(adaylar))
        ad, eski = next(iter(adaylar.items()))
        bilgi = git_bilgisi(kok)
        if not all(eski.get(k) for k in ("klasor", "dal", "zaman")):
            raise Hata("Kaynak kart eksik. Çalışma klasörü, dal ve kayıt zamanı doğrulanamadı.")
        klasor = yerel_klasor(eski["klasor"])
        if Path(klasor).resolve() != Path(bilgi["klasor"]).resolve() or eski["dal"] != bilgi["dal"]:
            raise Hata(f"Kaynak çalışma klasöründe ve dalında yeniden çalıştır: {klasor} ({eski['dal']})")
        kart = {alan: eski[alan] for alan in (*METIN_ALANLARI, "alan") if alan in eski}
        kart.update(bilgi, durum="aktif", zaman=simdi(),
                    devirler={**kendi.get("devirler", {}), ad: eski["zaman"]})
        uyarilar = cakismalar(ajan, kart, {a: k for a, k in tum.items() if a != ad})
        if uyarilar:
            raise Hata("\n".join(uyarilar))
        kart_yaz(kayit, ajan, kart)
        return ad, kart


def komut_devral(kok: Path, ajan: str, kimden: str | None) -> int:
    ad, kart = devral(kok, ajan, kimden)
    print(f"{ad} → {ajan} devralındı. Çalışma dosyaları değiştirilmedi.")
    print("\n".join(kart_metni(ajan, kart, False)))
    return 0


def komut_devret(kok: Path, ajan: str, kime: str, args: argparse.Namespace) -> int:
    """Açık işi başka bir asistana bırakır. Alan kartta kalır: beklemedeki kart çakışma saymaz, devral onu taşır."""
    kime = ad_dogrula(kime, "alıcı")
    if kime in (ajan, "hepsi"):
        raise Hata("İş tek bir başka asistana devredilir.")
    kayit = kayit_klasoru(kok)
    kart = dict(kartlar(kayit).get(ajan, {}))
    if kart.get("devralan"):
        raise Hata(f"Bu işi {kart['devralan']} devraldı.")
    if kart.get("durum") not in ("aktif", "beklemede"):
        raise Hata(f"{ajan} için açık iş yok. Önce kaydet ile görevi yaz.")
    for alan in METIN_ALANLARI:
        deger = getattr(args, alan)
        if deger is not None:
            kart[alan] = deger.strip()
    if not kart.get("gorev"):
        raise Hata("Görev yazılmamış. --gorev ekle.")
    kart.update(git_bilgisi(kok))
    kart.update(durum="beklemede", devredilen=kime, zaman=simdi())
    kart_yaz(kayit, ajan, kart)
    parcalar = [f"DEVİR: {kart['gorev']}", f"dal: {kart['dal']} @ {kart['head']}", f"klasör: {kart['klasor']}"]
    if kart.get("alan"):
        parcalar.append("alan: " + ", ".join(kart["alan"]))
    if kart.get("degisen_sayisi"):
        parcalar.append(f"commit edilmemiş dosya: {kart['degisen_sayisi']}")
    for alan, etiket in (("test", "son test"), ("sonraki", "sonraki"), ("karar", "açık karar"), ("not", "not")):
        if kart.get(alan):
            parcalar.append(f"{etiket}: {kart[alan]}")
    komut_mesaj(kok, ajan, kime, " · ".join(parcalar))
    print(f"İş {kime} için beklemede. O klasörde: devral --ajan {kime} --kimden {ajan}")
    return 0


def komut_birak(kok: Path, ajan: str) -> int:
    kayit = kayit_klasoru(kok)
    kart = kartlar(kayit).get(ajan, {})
    kart.pop("devralan", None)
    kart.pop("devredilen", None)
    kart.update({"durum": "boşta", "alan": [], "zaman": simdi()})
    kart_yaz(kayit, ajan, kart)
    print(f"{ajan} boşta; alan bırakıldı.")
    return 0


def komut_mesaj(kok: Path, ajan: str, kime: str, metin: str) -> int:
    kime = "hepsi" if kime.lower() == "hepsi" else ad_dogrula(kime, "alıcı")
    if not metin.strip():
        raise Hata("boş mesaj")
    kayit = kayit_klasoru(kok)
    kayit.mkdir(parents=True, exist_ok=True)
    satir = json.dumps({"zaman": simdi(), "kimden": ajan, "kime": kime, "metin": metin.strip()}, ensure_ascii=False)
    with open(kayit / "mesajlar.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(satir + "\n")
    print(f"Mesaj bırakıldı: {ajan} → {kime}")
    return 0


def satir_sonu(dosya: Path) -> str:
    """Var olan dosyanın satır sonu (CRLF'li dosya CRLF kalsın, git'te boşuna değişmiş görünmesin)."""
    try:
        return "\r\n" if b"\r\n" in dosya.read_bytes() else "\n"
    except OSError:
        return "\n"


def blok_ekle(dosya: Path, blok: str, baslik: str) -> None:
    eski = dosya.read_text("utf-8") if dosya.exists() else f"# {baslik}\n"
    yeni_blok = f"{BLOK_BAS}\n{blok.strip()}\n{BLOK_SON}"
    if BLOK_BAS in eski and BLOK_SON in eski:
        bas, kalan = eski.split(BLOK_BAS, 1)
        _, son = kalan.split(BLOK_SON, 1)
        metin = bas + yeni_blok + son
    else:
        metin = eski.rstrip() + "\n\n" + yeni_blok + "\n"
    yaz_atomik(dosya, metin, satir_sonu(dosya))


def blok_cikar(dosya: Path) -> bool:
    """Dosyadaki devir bloğunu (ve önündeki boş satırları) siler; değiştiyse True."""
    if not dosya.is_file():
        return False
    eski = dosya.read_text("utf-8")
    if BLOK_BAS not in eski or BLOK_SON not in eski:
        return False
    bas, kalan = eski.split(BLOK_BAS, 1)
    _, son = kalan.split(BLOK_SON, 1)
    metin = bas.rstrip("\n") + ("\n" if bas.strip() else "") + son.lstrip("\n")
    yaz_atomik(dosya, metin, satir_sonu(dosya))
    return True


def agents_aktarir(dosya: Path) -> bool:
    """CLAUDE.md, AGENTS.md'yi '@AGENTS.md' satırıyla içe aktarıyor mu?"""
    try:
        return bool(AGENTS_AKTARIMI.search(dosya.read_text("utf-8", errors="replace")))
    except OSError:
        return False


def blok_var(kok: Path, ad: str) -> bool:
    """ad (CLAUDE.md, AGENTS.md, ...) asistana devir yönergesini veriyor mu: blok kendisinde ya da
    CLAUDE.md, devir bloğu olan AGENTS.md'yi içe aktarıyor."""
    def iceriyor(d: Path) -> bool:
        try:
            return BLOK_BAS in d.read_text("utf-8", errors="replace")
        except OSError:
            return False
    dosya = Path(kok) / ad
    if iceriyor(dosya):
        return True
    return ad == "CLAUDE.md" and agents_aktarir(dosya) and iceriyor(Path(kok) / "AGENTS.md")


# --- yalnızca bu bilgisayarda kurulum (.git/info/exclude) ---------------------
# Paylaşılan depoda devir dosyaları git'e girmesin diye deponun kendi, yerel dışlama listesine
# (.git/info/exclude) yazılır. Bu dosya commit'lenmez, push'lanmaz; .gitignore'a dokunulmaz.

DISLAMA_BAS = "# devir:basla - yalnızca bu bilgisayar (devir kur --yerel / pano ekle yazdı)"
DISLAMA_SON = "# devir:bitti"
# Önce ortak dosyayı hazırla, sonra Claude'un aktarımını denetle.
YEREL_DOSYALAR = {"AGENTS.md": None, "CLAUDE.md": "CLAUDE.local.md"}
PROJE_BELGELERI = ("PROJECT_LOG.md", "PROJECT_ARCHITECTURE.md")


def proje_belgeleri(hedef: Path) -> list[str]:
    """Eksik belgeleri depoya göre başlat. Var olan bir belgenin içeriğini değiştirme."""
    eksik = [ad for ad in PROJE_BELGELERI if not (hedef / ad).is_file()]
    for ad in PROJE_BELGELERI:
        dosya = hedef / ad
        if dosya.is_symlink() or (dosya.exists() and not dosya.is_file()):
            raise Hata(f"{ad} normal bir dosya değil. Kurulum durduruldu.")
    if not eksik:
        return []
    yollar = set(git(hedef, "ls-files", "-z").split("\0"))
    if any(ad in yollar for ad in eksik):
        raise Hata("İzlenen bir proje belgesi silinmiş. Önce Git değişikliklerini kontrol et.")
    # Dosya içeriklerini veya yerel yolları kopyalama. Yalnızca güvenli adları listele.
    def uygun(ad):
        return bool(re.fullmatch(r"[\w][\w .+-]{0,79}", ad)) and not ad.lower().endswith((".key", ".pem", ".pfx"))

    gizli = {"node_modules", "vendor", "dist", "build", "__pycache__", "target", "venv"}
    adlar = {p.name + ("/" if p.is_dir() else "") for p in hedef.iterdir()
             if uygun(p.name) and p.name not in gizli and not p.is_symlink()
             and p.name not in PROJE_BELGELERI and (p.is_dir() or p.name in yollar)}
    kok = hedef.name if uygun(hedef.name) else "Proje"
    harita = "\n".join(f"- `{ad}`" for ad in sorted(adlar)[:60]) or "Henüz listelenecek bileşen yok."
    if len(adlar) > 60:
        harita += f"\n\nİlk 60 öğe gösterildi. {len(adlar) - 60} öğe daha var."
    teknolojiler = {"package.json": "Node.js", "pyproject.toml": "Python", "requirements.txt": "Python",
                    "Cargo.toml": "Rust", "go.mod": "Go", "pom.xml": "Java", "Dockerfile": "Docker",
                    "composer.json": "PHP", "project.godot": "Godot"}
    bulunan = sorted({teknolojiler[p.split("/")[-1]] for p in yollar if p.split("/")[-1] in teknolojiler})
    tarih = datetime.now().date().isoformat()
    try:
        gecmis = git(hedef, "log", "-10", "--format=%as %h", "--reverse")
    except Hata:
        gecmis = ""  # Henüz commit bulunmayan depolar.
    belgeler = {
        "PROJECT_LOG.md": (
            f"# {kok} · Proje günlüğü\n\n## Project Map\n\n{harita}\n\n"
            "## Activity Log\n\n"
            f"### [{tarih}] İlk proje haritası\n\n"
            "- Change: Harita ve [mimari bağlantısı](PROJECT_ARCHITECTURE.md) oluşturuldu. Kurulum test çalıştırmadı.\n"
            "- Logic: Sonraki çalışmalarda proje geçmişi ortak bir yerde izlenir.\n"
            "- Debt: İlk incelemede bileşenlerin görevlerini ve test komutlarını doğrula.\n\n"
            + ("Son Git kayıtları (eskiden yeniye)\n\n" + "\n".join(f"- `{s}`" for s in gecmis.splitlines()) + "\n" if gecmis else "")),
        "PROJECT_ARCHITECTURE.md": (
            f"# {kok} · Proje mimarisi\n\n## Proje yapısı\n\n{harita}\n\n"
            "## Teknolojiler\n\n" + (", ".join(bulunan) if bulunan else "İzlenen dosyalardan belirlenemedi.") +
            "\n\n## Veri akışı\n\nİlk incelemede giriş noktalarını, bileşenleri ve veri depolarını doğrula.\n\n"
            "## Çalıştırma ve test\n\nProjenin belgelerinden doğrulanan komutları buraya ekle.\n\n"
            "[Proje günlüğü](PROJECT_LOG.md)\n")}
    for ad in eksik:
        with (hedef / ad).open("x", encoding="utf-8", newline="\n") as f:
            f.write(belgeler[ad])
    return eksik


def dislama_dosyasi(kok: Path) -> Path:
    return Path(git(kok, "rev-parse", "--path-format=absolute", "--git-common-dir")) / "info" / "exclude"


def izleniyor(kok: Path, yol: str) -> bool:
    """Dosya depoda izleniyor mu (commit'li ya da eklenmiş)?"""
    try:
        return bool(git(kok, "ls-files", "--", yol))
    except Hata:
        return False


def head_icerigi(kok: Path, yol: str) -> str:
    try:
        return git(kok, "show", f"HEAD:{yol}")
    except Hata:
        return ""


def dislama_yaz(kok: Path, desenler: list[str]) -> Path:
    """Desenleri .git/info/exclude'daki kendi bloğumuza yazar; dosyadaki diğer satırlar olduğu gibi kalır."""
    dosya = dislama_dosyasi(kok)
    eski = dosya.read_text("utf-8") if dosya.exists() else ""
    blok = "\n".join([DISLAMA_BAS, *desenler, DISLAMA_SON])
    if DISLAMA_BAS in eski and DISLAMA_SON in eski:
        bas, kalan = eski.split(DISLAMA_BAS, 1)
        _, son = kalan.split(DISLAMA_SON, 1)
        metin = bas + blok + son
    else:
        metin = (eski.rstrip("\n") + "\n\n" if eski.strip() else "") + blok + "\n"
    dosya.parent.mkdir(parents=True, exist_ok=True)
    yaz_atomik(dosya, metin)
    return dosya


def dislama_var(kok: Path) -> bool:
    try:
        dosya = dislama_dosyasi(kok)
        return dosya.is_file() and DISLAMA_BAS in dosya.read_text("utf-8", errors="replace")
    except Hata:
        return False


def komut_kur(hedef: Path, yerel: bool = False) -> int:
    try:
        hedef = Path(git(hedef.resolve(), "rev-parse", "--show-toplevel"))
    except Hata as e:
        raise Hata(f"{hedef} bir git deposu değil; önce 'git init' ({e})") from e
    if yerel:
        return yerel_kur(hedef)
    proje_belgeleri(hedef)
    arac_ve_skill_yaz(hedef)
    blok = (BURASI / "yonerge.md").read_text("utf-8")
    blok_ekle(hedef / "AGENTS.md", blok, "AGENTS.md")
    if agents_aktarir(hedef / "CLAUDE.md"):
        blok_cikar(hedef / "CLAUDE.md")  # blok AGENTS.md'den gelir; iki kez yüklenmesin
        claude = "CLAUDE.md @AGENTS.md ile aktarıyor"
    else:
        blok_ekle(hedef / "CLAUDE.md", blok, "CLAUDE.md")
        claude = "CLAUDE.md devir bloğu"
    print(f"devir kuruldu: {hedef}")
    print("  Proje belgeleri: " + ", ".join(PROJE_BELGELERI) + " (mevcut içerik korundu)")
    print(f"  tools/devir/, .claude/skills/devir/, .agents/skills/devir/ (Codex, Antigravity), AGENTS.md devir bloğu, {claude}")
    return 0


def arac_ve_skill_yaz(hedef: Path) -> None:
    arac = hedef / "tools" / "devir"
    arac.mkdir(parents=True, exist_ok=True)
    for ad in DAGITIM:
        kaynak = BURASI / ad
        if kaynak.exists() and kaynak.resolve() != (arac / ad).resolve():
            shutil.copy2(kaynak, arac / ad)
    skill = (BURASI / "SKILL.md").read_text("utf-8")
    for klasor in (".claude/skills/devir", ".agents/skills/devir"):
        yaz_atomik(hedef / klasor / "SKILL.md", skill)


def yerel_kur(hedef: Path) -> int:
    """Yalnızca bu bilgisayarda: dosyalar yazılır ve .git/info/exclude ile git dışında bırakılır.
    Depoda izlenen (arkadaşlarınla paylaşılan) CLAUDE.md/AGENTS.md değiştirilmez: Claude için blok
    CLAUDE.local.md'ye yazılır; AGENTS.md izleniyorsa Codex devir'i .agents/skills/devir skill'inden bulur.
    Daha önce izlenen dosyaya eklenip commit'lenmemiş blok oradan alınır."""
    onceki = dislama_dosyasi(hedef)
    dislanan = set()
    if onceki.is_file():
        dislanan = set(onceki.read_text("utf-8").partition(DISLAMA_BAS)[2].partition(DISLAMA_SON)[0].splitlines())
    proje_belgeleri(hedef)
    arac_ve_skill_yaz(hedef)
    blok = (BURASI / "yonerge.md").read_text("utf-8")
    desenler = ["/tools/devir/", "/.claude/skills/devir/", "/.agents/skills/devir/"]
    # Depoda izlenmeyen belgeler (yeni yazılan ya da eski paylaşılan kurulumdan kalan) yerel kalır.
    desenler.extend("/" + ad for ad in PROJE_BELGELERI
                    if "/" + ad in dislanan or ((hedef / ad).is_file() and not izleniyor(hedef, ad)))
    notlar = []
    for ad, yedek in YEREL_DOSYALAR.items():
        if ad == "CLAUDE.md" and agents_aktarir(hedef / ad) and blok_var(hedef, "AGENTS.md"):
            notlar.append("CLAUDE.md ortak yönergeyi AGENTS.md'den alıyor")
            continue
        if not izleniyor(hedef, ad):
            blok_ekle(hedef / ad, blok, ad)
            desenler.append(f"/{ad}")
            continue
        if BLOK_BAS in head_icerigi(hedef, ad):
            notlar.append(f"{ad}: depoda zaten devir bloğu var, dokunulmadı")
            continue
        if blok_cikar(hedef / ad):
            notlar.append(f"{ad}: commit'lenmemiş devir bloğu çıkarıldı (depodaki dosya paylaşılıyor)")
        if yedek:
            blok_ekle(hedef / yedek, blok, yedek)
            desenler.append(f"/{yedek}")
            notlar.append(f"{ad} depoda paylaşılıyor: blok {yedek} dosyasına yazıldı")
        else:
            notlar.append(f"{ad} depoda paylaşılıyor: değiştirilmedi (Codex ve Antigravity devir'i skill'den bulur)")
    dosya = dislama_yaz(hedef, desenler)
    print(f"devir kuruldu (yalnızca bu bilgisayar): {hedef}")
    print(f"  git dışı: {', '.join(d.strip('/') for d in desenler)} ({dosya})")
    for n in notlar:
        print(f"  {n}")
    return 0


def yerel_eksikler(hedef: Path) -> list[str]:
    """Yerel kurulumda eksik olanlar (boşsa tam)."""
    eksik = [p for p in ("tools/devir/devir.py", ".claude/skills/devir/SKILL.md", ".agents/skills/devir/SKILL.md")
             if not (hedef / p).is_file()]
    # Pano eksik dosyaları önce CLAUDE.md, sonra AGENTS.md olarak gösterir.
    for ad, yedek in reversed(YEREL_DOSYALAR.items()):
        if ad == "CLAUDE.md" and agents_aktarir(hedef / ad) and blok_var(hedef, "AGENTS.md"):
            continue
        if izleniyor(hedef, ad):
            if BLOK_BAS in head_icerigi(hedef, ad):
                continue
            if BLOK_BAS in ((hedef / ad).read_text("utf-8", errors="replace") if (hedef / ad).is_file() else ""):
                eksik.append(f"{ad} (paylaşılan dosyada commit'lenmemiş devir bloğu)")
                continue
            ad = yedek
            if ad is None:
                continue
        dosya = hedef / ad
        if not (dosya.is_file() and BLOK_BAS in dosya.read_text("utf-8", errors="replace")):
            eksik.append(ad)
    eksik.extend(ad for ad in PROJE_BELGELERI if not (hedef / ad).is_file())
    if not dislama_var(hedef):
        eksik.append(".git/info/exclude")
    return eksik


# --- makineye kurulum -------------------------------------------------------

def varsayilan_klasor() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "devir"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "devir"


def bin_klasoru(klasor: Path, ozel: bool) -> Path:
    """Windows'ta ve özel klasörde <klasor>/bin; Unix varsayılanında ~/.local/bin (çoğu dağıtımda PATH'te)."""
    if os.name == "nt" or ozel:
        return klasor / "bin"
    return Path.home() / ".local" / "bin"


def baslaticilar(bin_: Path) -> list[Path]:
    return [bin_ / "devir.cmd", bin_ / "devir"] if os.name == "nt" else [bin_ / "devir"]


def _windows_path(bin_: Path, ekle: bool) -> str:
    import ctypes
    import winreg

    hedef = os.path.normcase(str(bin_).rstrip("\\"))
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
        try:
            deger, tur = winreg.QueryValueEx(k, "Path")
        except FileNotFoundError:
            deger, tur = "", winreg.REG_EXPAND_SZ
        parcalar = [p for p in str(deger).split(";") if p]
        var = [p for p in parcalar if os.path.normcase(os.path.expandvars(p).rstrip("\\")) == hedef]
        if ekle and var:
            return "kullanıcı PATH'inde zaten var"
        if not ekle and not var:
            return "kullanıcı PATH'inde yoktu"
        yeni = parcalar + [str(bin_)] if ekle else [p for p in parcalar if p not in var]
        winreg.SetValueEx(k, "Path", 0, tur, ";".join(yeni))
    # Açık pencereler (Gezgin) yeni PATH'i duysun; zaten açık terminaller yeniden açılmalı.
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, None)
    return "kullanıcı PATH'ine eklendi" if ekle else "kullanıcı PATH'inden çıkarıldı"


def _unix_path(bin_: Path, ekle: bool) -> str:
    satir = f'export PATH="{bin_}:$PATH"  {PATH_ISARETI}'
    degisen = []
    for ad in (".bashrc", ".zshrc"):
        dosya = Path.home() / ad
        if not dosya.exists():
            continue
        metin = dosya.read_text("utf-8")
        if ekle and PATH_ISARETI not in metin:
            dosya.write_text(metin.rstrip("\n") + "\n" + satir + "\n", encoding="utf-8")
            degisen.append(ad)
        elif not ekle and PATH_ISARETI in metin:
            dosya.write_text("".join(l for l in metin.splitlines(True) if PATH_ISARETI not in l), encoding="utf-8")
            degisen.append(ad)
    if ekle and str(bin_) in os.environ.get("PATH", "").split(os.pathsep) and not degisen:
        return "PATH'te zaten var"
    return (f"{', '.join(degisen)} güncellendi" if degisen else "değişiklik yok") + ("; yeni terminal aç" if ekle and degisen else "")


def komut_yukle(klasor: Path | None, path_ekle: bool) -> int:
    ozel = klasor is not None
    klasor = (klasor or varsayilan_klasor()).resolve()
    bin_ = bin_klasoru(klasor, ozel)
    klasor.mkdir(parents=True, exist_ok=True)
    bin_.mkdir(parents=True, exist_ok=True)
    for ad in DAGITIM:
        kaynak = BURASI / ad
        if kaynak.exists() and kaynak.resolve() != (klasor / ad).resolve():
            shutil.copy2(kaynak, klasor / ad)

    python = Path(sys.executable).resolve()
    arac = klasor / "devir.py"
    if os.name == "nt":
        yaz_atomik(bin_ / "devir.cmd", f'@"{python}" "{arac}" %*\r\n')
    betik = bin_ / "devir"
    yaz_atomik(betik, f'#!/bin/sh\nexec "{python.as_posix()}" "{arac.as_posix()}" "$@"\n')
    betik.chmod(0o755)

    print(f"devir {SURUM} kuruldu: {klasor}")
    print(f"  komut: {', '.join(str(b) for b in baslaticilar(bin_))}")
    if path_ekle:
        print(f"  PATH: {_windows_path(bin_, True) if os.name == 'nt' else _unix_path(bin_, True)}")
    print("Bir projede: cd <proje> && devir kur   ·   durum: devir durum --ajan <ad>")
    return 0


def komut_kaldir(klasor: Path | None, path_temizle: bool) -> int:
    ozel = klasor is not None
    klasor = (klasor or varsayilan_klasor()).resolve()
    bin_ = bin_klasoru(klasor, ozel)
    for dosya in [*baslaticilar(bin_), *(klasor / ad for ad in DAGITIM)]:
        if dosya.exists():
            dosya.unlink()
    for bos in (bin_, klasor):
        try:
            bos.rmdir()  # yalnızca boşsa; kullanıcının dosyalarına dokunulmaz
        except OSError:
            pass
    print(f"devir kaldırıldı: {klasor}")
    if path_temizle:
        print(f"  PATH: {_windows_path(bin_, False) if os.name == 'nt' else _unix_path(bin_, False)}")
    print("Projelere kurulan tools/devir/ ve .git/devir/ kayıtları yerinde kalır.")
    return 0


def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8")

    p = argparse.ArgumentParser(prog="devir", description="Asistanlar arası iş devri kaydı.")
    p.add_argument("--kok", type=Path, default=Path.cwd(), help="depo içindeki bir klasör (varsayılan: şu anki)")
    p.add_argument("--surum", action="version", version=f"devir {SURUM}")
    alt = p.add_subparsers(dest="komut", required=True)

    d = alt.add_parser("durum", help="kartları, mesajları ve çakışmaları göster")
    d.add_argument("--ajan")
    boy = d.add_mutually_exclusive_group()
    boy.add_argument("--tam", action="store_true", help="bütün kartlar ve mesajlar, kısaltılmadan")
    boy.add_argument("--kisa", action="store_true", help="özette kendi kartını da kısa yaz")
    d.add_argument("--mesaj", type=int, nargs="+", metavar="NO", help="yalnızca bu numaralı mesajların tamamı")
    d.add_argument("--isaretleme", action="store_true", help="mesajları okundu sayma (başkasının kutusuna bakarken)")

    k = alt.add_parser("kaydet", help="kendi iş kartını aç ya da güncelle")
    k.add_argument("--ajan", required=True)
    k.add_argument("--durum", choices=DURUMLAR)
    k.add_argument("--alan", nargs="*", help="üstlenilen dosya desenleri, ör. 'addons/core/**'")
    for alan in METIN_ALANLARI:
        k.add_argument(f"--{alan}")

    al = alt.add_parser("devral", help="kesilen işi devral")
    al.add_argument("--ajan", required=True)
    al.add_argument("--kimden")

    dv = alt.add_parser("devret", help="açık işi başka asistana bırak")
    dv.add_argument("--ajan", required=True)
    dv.add_argument("--kime", required=True)
    for alan in METIN_ALANLARI:
        dv.add_argument(f"--{alan}")

    b = alt.add_parser("birak", help="kartını boşa al, üstlendiğin dosyaları bırak")
    b.add_argument("--ajan", required=True)

    m = alt.add_parser("mesaj", help="başka asistana ya da hepsine mesaj bırak")
    m.add_argument("--ajan", required=True)
    m.add_argument("--kime", required=True)
    m.add_argument("metin", nargs="+")

    kr = alt.add_parser("kur", help="devir düzenini depoya kur ya da yenile")
    kr.add_argument("hedef", type=Path, nargs="?", help="depo (varsayılan: --kok / şu anki klasörün deposu)")
    kr.add_argument("--yerel", action="store_true",
                    help="yalnızca bu bilgisayar: dosyaları .git/info/exclude ile git dışı bırak, paylaşılan "
                         "CLAUDE.md/AGENTS.md'ye dokunma (paylaşılan depolar için)")

    for ad, yardim in (("yukle", "bu makineye kur"), ("kaldir", "bu makineden kaldır")):
        y = alt.add_parser(ad, help=yardim)
        y.add_argument("--klasor", type=Path, help="kurulum klasörü (varsayılan: %%LOCALAPPDATA%%/devir veya ~/.local/share/devir)")
        y.add_argument("--path-ekleme", action="store_true", help="PATH'e dokunma")

    args = p.parse_args(argv)
    try:
        if args.komut == "durum":
            return komut_durum(args.kok, ad_dogrula(args.ajan) if args.ajan else None, args.kisa, not args.isaretleme,
                               args.tam, args.mesaj)
        if args.komut == "kaydet":
            return komut_kaydet(args.kok, ad_dogrula(args.ajan), args)
        if args.komut == "devral":
            return komut_devral(args.kok, ad_dogrula(args.ajan), ad_dogrula(args.kimden) if args.kimden else None)
        if args.komut == "devret":
            return komut_devret(args.kok, ad_dogrula(args.ajan), args.kime, args)
        if args.komut == "birak":
            return komut_birak(args.kok, ad_dogrula(args.ajan))
        if args.komut == "mesaj":
            return komut_mesaj(args.kok, ad_dogrula(args.ajan), args.kime, " ".join(args.metin))
        if args.komut == "kur":
            return komut_kur(args.hedef or args.kok, args.yerel)
        if args.komut == "yukle":
            return komut_yukle(args.klasor, not args.path_ekleme)
        if args.komut == "kaldir":
            return komut_kaldir(args.klasor, not args.path_ekleme)
    except Hata as e:
        print(f"devir: {e}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
