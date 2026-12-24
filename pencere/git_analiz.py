"""Seçili proje için salt okunur Git analizörü (dallar, commit geçmişi, sıcak dosyalar, yazarlar, stash).

Yalnızca standart kütüphane kullanır; Windows'ta konsol penceresi açmaz.
"""
from __future__ import annotations

import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from baglanti import gizli_surec_secenekleri

_HASH_DESEN = re.compile(r"^[0-9a-fA-F]{6,40}$")
_DURUM_ETIKET = {
    "M": "Değişti",
    "A": "Eklendi",
    "D": "Silindi",
    "R": "Taşındı",
    "C": "Kopyalandı",
    "?": "İzlenmiyor",
    "U": "Çakışma",
}


def _git(kok: Path, *arglar: str, zaman_asimi: int = 15) -> tuple[int, str, str]:
    try:
        r = subprocess.run(
            ["git", "-C", str(kok), "-c", "core.quotePath=false", *arglar],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=zaman_asimi, stdin=subprocess.DEVNULL, **gizli_surec_secenekleri(),
        )
        return r.returncode, r.stdout, r.stderr
    except (OSError, subprocess.TimeoutExpired) as err:
        return 1, "", str(err)


def _ana_dal(kok: Path, dallar: list[str]) -> str:
    kod, cikti, _ = _git(kok, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if kod == 0 and cikti.strip():
        hedef = cikti.strip().removeprefix("origin/")
        if hedef in dallar:
            return hedef
    for aday in ("main", "master"):
        if aday in dallar:
            return aday
    return dallar[0] if dallar else ""


def _kopyalar(kok: Path) -> list[dict]:
    kod, cikti, _ = _git(kok, "worktree", "list", "--porcelain")
    if kod != 0:
        return []
    liste: list[dict] = []
    mevcut: dict = {}
    for satir in cikti.splitlines() + [""]:
        if not satir.strip():
            if mevcut.get("yol"):
                liste.append(mevcut)
            mevcut = {}
            continue
        if satir.startswith("worktree "):
            mevcut["yol"] = satir[9:].strip()
        elif satir.startswith("branch "):
            mevcut["dal"] = satir[7:].strip().removeprefix("refs/heads/")
        elif satir == "detached":
            mevcut["dal"] = "(ayrık HEAD)"
    if liste:
        liste[0]["ana"] = True
    for k in liste[1:]:
        k["ana"] = False
    return liste


def _dallar(kok: Path, aktif_dal: str, kopyalar: list[dict]) -> tuple[str, list[dict]]:
    kod, cikti, _ = _git(
        kok, "for-each-ref", "--sort=-committerdate",
        "--format=%(refname:short)\t%(committerdate:unix)\t%(committerdate:relative)\t%(subject)",
        "refs/heads",
    )
    if kod != 0:
        return "", []
    ham = []
    for satir in cikti.splitlines():
        if not satir.strip():
            continue
        parcalar = satir.split("\t", 3)
        ad = parcalar[0]
        ham.append({
            "ad": ad,
            "zaman": int(parcalar[1]) if len(parcalar) > 1 and parcalar[1].isdigit() else 0,
            "tarih": parcalar[2] if len(parcalar) > 2 else "",
            "konu": parcalar[3] if len(parcalar) > 3 else "",
        })
    adlar = [d["ad"] for d in ham]
    ana = _ana_dal(kok, adlar)
    birlesmis: set[str] = set()
    if ana:
        bk, bc, _ = _git(kok, "branch", "--merged", ana, "--format=%(refname:short)")
        if bk == 0:
            birlesmis = {s.strip() for s in bc.splitlines() if s.strip() and s.strip() != ana}
    # Bütün dalların farkı tek süreçte (git 2.41+); eski git'te aşağıda dal dal sorulur.
    fark: dict[str, tuple[int, int]] = {}
    fk, fc, _ = _git(kok, "for-each-ref", f"--format=%(refname:short)\t%(ahead-behind:refs/heads/{ana})", "refs/heads") if ana else (1, "", "")
    if fk == 0:
        for satir in fc.splitlines():
            ad, _, sayilar = satir.partition("\t")
            if len(sayilar.split()) == 2:
                fark[ad] = (int(sayilar.split()[0]), int(sayilar.split()[1]))
    kopya_dal = {k.get("dal"): k.get("yol") for k in kopyalar if k.get("dal")}
    sonuc = []
    for d in ham:
        ad = d["ad"]
        onde = geride = 0
        if ad in fark:
            onde, geride = fark[ad]
        elif ana and ad != ana:
            ak, ac, _ = _git(kok, "rev-list", "--left-right", "--count", f"{ana}...{ad}")
            if ak == 0 and len(ac.split()) == 2:
                geride, onde = int(ac.split()[0]), int(ac.split()[1])
        sonuc.append({
            **d,
            "aktif": ad == aktif_dal,
            "ana": ad == ana,
            "birlesmis": ad in birlesmis,
            "onde": onde,
            "geride": geride,
            "kopya": kopya_dal.get(ad, ""),
        })
    return ana, sonuc


def _degisenler(kok: Path) -> list[dict]:
    kod, cikti, _ = _git(kok, "status", "--porcelain=v1", "-z", "-uall")
    if kod != 0:
        return []
    liste = []
    kayitlar = iter(cikti.split("\0"))
    for satir in kayitlar:
        if len(satir) < 4:
            continue
        x, y = satir[0], satir[1]
        dosya = satir[3:]
        if x in "RC" or y in "RC":
            next(kayitlar, None)  # -z biçiminde yeni yolun ardından eski yol gelir.
        if "U" in (x, y) or (x == "A" and y == "A") or (x == "D" and y == "D"):
            durum, hazir = "U", False
        elif x == "?" and y == "?":
            durum, hazir = "?", False
        elif x != " " and y == " ":
            durum, hazir = x, True
        else:
            durum, hazir = (y if y != " " else x), (x != " ")
        liste.append({
            "dosya": dosya,
            "durum": durum,
            "hazir": hazir,
            "etiket": _DURUM_ETIKET.get(durum, durum),
        })
    return liste


def _stashler(kok: Path) -> list[dict]:
    kod, cikti, _ = _git(kok, "stash", "list", "--format=%gd\t%cr\t%gs")
    if kod != 0 or not cikti.strip():
        return []
    sonuc = []
    for satir in cikti.splitlines():
        p = satir.split("\t", 2)
        sonuc.append({
            "ref": p[0],
            "zaman": p[1] if len(p) > 1 else "",
            "mesaj": p[2] if len(p) > 2 else "",
        })
    return sonuc


def _commitler(kok: Path, dal: str, limit: int, dosya: str = "") -> list[dict]:
    arg = ["log", f"-n{max(1, min(int(limit or 120), 300))}", "--topo-order",
           "--format=COMMIT\t%H\t%h\t%an\t%ct\t%cr\t%D\t%P\t%s", "--shortstat"]
    if dal and not dal.startswith("-"):
        arg.append(dal)
    else:
        arg.extend(["HEAD", "--branches", "--remotes"])
    if dosya:
        arg.extend(["--", ":(literal)" + dosya])
    kod, cikti, _ = _git(kok, *arg)
    if kod != 0:
        if dosya:
            raise ValueError("Dosya geçmişi okunamadı.")
        return []
    sonuc: list[dict] = []
    mevcut: dict | None = None
    for satir in cikti.splitlines():
        if satir.startswith("COMMIT\t"):
            p = satir.split("\t", 8)
            ebeveyn = p[7].split() if len(p) > 7 and p[7] else []
            mevcut = {
                "hash": p[1],
                "kisa": p[2],
                "yazar": p[3],
                "zaman": int(p[4]) if p[4].isdigit() else 0,
                "tarih": p[5],
                "dallar": [x.strip() for x in p[6].split(",") if x.strip()] if len(p) > 6 and p[6] else [],
                "ebeveynler": ebeveyn,
                "birlestirme": len(ebeveyn) > 1,
                "konu": p[8] if len(p) > 8 else "",
                "dosya_sayisi": 0,
                "eklenen": 0,
                "silinen": 0,
            }
            sonuc.append(mevcut)
        elif mevcut and ("file changed" in satir or "files changed" in satir):
            if m := re.search(r"(\d+)\s+files?\s+changed", satir):
                mevcut["dosya_sayisi"] = int(m[1])
            if m := re.search(r"(\d+)\s+insertion", satir):
                mevcut["eklenen"] = int(m[1])
            if m := re.search(r"(\d+)\s+deletion", satir):
                mevcut["silinen"] = int(m[1])
    return sonuc


def _gunluk_aktivite(kok: Path, dal: str, gun: int = 30) -> list[dict]:
    bugun = date.today()
    harita = {(bugun - timedelta(days=i)).isoformat(): 0 for i in reversed(range(gun))}
    arg = ["log", f"--since={gun} days ago", "--format=%cd", "--date=short"]
    if dal and not dal.startswith("-"):
        arg.append(dal)
    else:
        arg.extend(["HEAD", "--branches", "--remotes"])
    kod, cikti, _ = _git(kok, *arg)
    if kod == 0:
        for s in cikti.splitlines():
            t = s.strip()
            if t in harita:
                harita[t] += 1
    return [{"tarih": t, "sayi": n} for t, n in harita.items()]


def _sicak_dosyalar_ve_yazarlar(kok: Path, dal: str, gun: int = 90) -> tuple[list[dict], list[dict]]:
    arg = ["log", f"--since={gun} days ago", "--format=YAZAR\t%an", "--name-only"]
    if dal and not dal.startswith("-"):
        arg.append(dal)
    else:
        arg.extend(["HEAD", "--branches", "--remotes"])
    kod, cikti, _ = _git(kok, *arg)
    if kod != 0:
        return [], []
    dosya_say = Counter()
    yazar_say = Counter()
    for satir in cikti.splitlines():
        if satir.startswith("YAZAR\t"):
            yazar = satir[6:].strip()
            if yazar:
                yazar_say[yazar] += 1
        elif satir.strip():
            dosya_say[satir.strip()] += 1
    toplam_yazar = sum(yazar_say.values()) or 1
    sicak = [{"dosya": d, "sayi": n} for d, n in dosya_say.most_common(60)]
    yazarlar = [
        {"yazar": y, "sayi": n, "oran": round(n * 100 / toplam_yazar, 1)}
        for y, n in yazar_say.most_common(25)
    ]
    return sicak, yazarlar


def analiz(kok: Path, *, dal: str = "", gun: int = 90, limit: int = 120) -> dict:
    kok = Path(kok).resolve()
    if not kok.is_dir():
        raise ValueError("Proje klasörü bulunamadı.")
    tk, tc, _ = _git(kok, "rev-parse", "--show-toplevel")
    if tk != 0 or not tc.strip():
        return {"git": False, "yol": str(kok)}
    hk, _, _ = _git(kok, "rev-parse", "--verify", "HEAD")
    aktif_dal = _git(kok, "branch", "--show-current")[1].strip() or "(ayrık HEAD)"
    if hk != 0:
        degisenler = _degisenler(kok)
        return {
            "git": True,
            "bos": True,
            "yol": str(kok),
            "dal": aktif_dal,
            "ana_dal": "",
            "uzak": {"var": False, "onde": 0, "geride": 0},
            "ozet": {
                "toplam_commit": 0, "dal_sayisi": 0, "birlesmis_dal": 0, "kopya_sayisi": 1,
                "stash_sayisi": 0, "degisen_sayisi": len(degisenler),
                "hazirlanan_sayisi": sum(1 for x in degisenler if x["hazir"]),
                "izlenmeyen_sayisi": sum(1 for x in degisenler if x["durum"] == "?"),
                "cakisma_sayisi": sum(1 for x in degisenler if x["durum"] == "U"),
            },
            "gunluk": [], "dallar": [], "commitler": [], "sicak_dosyalar": [], "yazarlar": [],
            "degisenler": degisenler, "kopyalar": [], "stashler": [],
        }

    hedef_dal = dal.strip() if dal and not dal.strip().startswith("-") else ""
    kopyalar = _kopyalar(kok)
    ana_dal, dallar = _dallar(kok, aktif_dal, kopyalar)
    if hedef_dal and not any(d["ad"] == hedef_dal for d in dallar):
        hedef_dal = ""
    # Git okuyan bölümler birbirini beklemesin; hepsi salt okunur.
    with ThreadPoolExecutor(7) as havuz:
        okuma = [havuz.submit(*is_) for is_ in (
            (_degisenler, kok), (_stashler, kok), (_commitler, kok, hedef_dal, limit), (_gunluk_aktivite, kok, hedef_dal, 30),
            (_sicak_dosyalar_ve_yazarlar, kok, hedef_dal, max(7, min(int(gun or 90), 365))),
            (_git, kok, "rev-list", "--count", *([hedef_dal] if hedef_dal else ["HEAD", "--branches", "--remotes"])),
            (_git, kok, "rev-list", "--left-right", "--count", "@{u}...HEAD"))]
        degisenler, stashler, commitler, gunluk, (sicak, yazarlar), (toplam_k, toplam_c, _), (uk, uc, _) = (o.result() for o in okuma)
    toplam_commit = int(toplam_c.strip()) if toplam_k == 0 and toplam_c.strip().isdigit() else 0

    uzak = {"var": False, "onde": 0, "geride": 0}
    if uk == 0 and len(uc.split()) == 2:
        uzak = {"var": True, "geride": int(uc.split()[0]), "onde": int(uc.split()[1])}

    return {
        "git": True,
        "bos": False,
        "yol": str(kok),
        "dal": aktif_dal,
        "secili_dal": hedef_dal,
        "ana_dal": ana_dal,
        "uzak": uzak,
        "ozet": {
            "toplam_commit": toplam_commit,
            "dal_sayisi": len(dallar),
            "birlesmis_dal": sum(1 for d in dallar if d["birlesmis"]),
            "kopya_sayisi": len(kopyalar),
            "stash_sayisi": len(stashler),
            "degisen_sayisi": len(degisenler),
            "hazirlanan_sayisi": sum(1 for x in degisenler if x["hazir"]),
            "izlenmeyen_sayisi": sum(1 for x in degisenler if x["durum"] == "?"),
            "cakisma_sayisi": sum(1 for x in degisenler if x["durum"] == "U"),
        },
        "gunluk": gunluk,
        "dallar": dallar,
        "commitler": commitler,
        "sicak_dosyalar": sicak,
        "yazarlar": yazarlar,
        "degisenler": degisenler,
        "kopyalar": kopyalar,
        "stashler": stashler,
    }


def commit_ayrinti(kok: Path, hash_: str) -> dict:
    kok = Path(kok).resolve()
    if not _HASH_DESEN.fullmatch((hash_ or "").strip()):
        raise ValueError("Geçersiz commit kimliği.")
    kod, baslik_c, _ = _git(kok, "show", "-s", "--format=%H\t%an\t%cr\t%s\n%b", hash_.strip())
    if kod != 0 or not baslik_c.strip():
        raise ValueError("Commit bulunamadı.")
    ilk, _, govde = baslik_c.partition("\n")
    p = ilk.split("\t", 3)
    nk, nc, _ = _git(kok, "show", "--numstat", "--format=", hash_.strip())
    dosyalar = []
    if nk == 0:
        for s in nc.splitlines():
            parca = s.split("\t", 2)
            if len(parca) == 3:
                dosyalar.append({
                    "eklenen": int(parca[0]) if parca[0].isdigit() else 0,
                    "silinen": int(parca[1]) if parca[1].isdigit() else 0,
                    "dosya": parca[2],
                })
    dk, dc, _ = _git(kok, "show", "--format=", "--patch", "--no-color", hash_.strip())
    satirlar = dc.splitlines() if dk == 0 else []
    kalan = max(0, len(satirlar) - 240)
    return {
        "hash": p[0],
        "yazar": p[1] if len(p) > 1 else "",
        "tarih": p[2] if len(p) > 2 else "",
        "konu": p[3] if len(p) > 3 else "",
        "govde": govde.strip(),
        "dosyalar": dosyalar,
        "fark": "\n".join(satirlar[:240]),
        "kalan": kalan,
    }


def fetch_yap(kok: Path) -> dict:
    kok = Path(kok).resolve()
    kod, _, hata = _git(kok, "fetch", "--prune", zaman_asimi=40)
    if kod != 0:
        raise RuntimeError(hata.strip() or "Fetch tamamlanamadı.")
    return analiz(kok)


def _dosya_yolu(kok: Path, dosya: str) -> str:
    rel = (dosya or "").replace("\\", "/")
    if not rel or rel.startswith("/") or ":" in rel or "\0" in rel or ".." in rel.split("/"):
        raise ValueError("Geçersiz dosya yolu.")
    hedef = (kok / rel).resolve()
    if not hedef.is_relative_to(kok):
        raise ValueError("Dosya proje klasörü dışında.")
    return rel


def dosya_gecmisi(kok: Path, dosya: str, dal: str = "") -> list[dict]:
    """Seçilen yola ait son 60 commiti oku. Dosya silinmiş de olabilir."""
    kok = Path(kok).resolve()
    rel = _dosya_yolu(kok, dosya)
    if dal:
        ref = "refs/heads/" + dal
        if _git(kok, "show-ref", "--verify", "--quiet", ref)[0]:
            raise ValueError("Dal bulunamadı.")
        dal = ref
    return _commitler(kok, dal, 60, rel)


def dosya_farki(kok: Path, dosya: str) -> dict:
    """Çalışma ağacındaki tek bir dosyanın canlı farkını (staged + unstaged veya yeni dosya) döndürür."""
    kok = Path(kok).resolve()
    rel = _dosya_yolu(kok, dosya)
    hedef = kok / rel
    yol = ":(literal)" + rel
    ek, ec, _ = _git(kok, "diff", "--no-color", "HEAD", "--", yol)
    fark = ec if ek == 0 and ec.strip() else ""
    if not fark:
        ek2, ec2, _ = _git(kok, "diff", "--no-color", "--", yol)
        fark = ec2 if ek2 == 0 and ec2.strip() else ""
    if not fark and hedef.is_file() and _git(kok, "ls-files", "--error-unmatch", "--", yol)[0] == 1:
        try:
            ham = hedef.read_bytes()
            if b"\x00" in ham[:4096]:
                return {"dosya": rel, "fark": "(İkili dosya önizlenemiyor.)", "kalan": 0, "yeni": True}
            satirlar = ham.decode("utf-8", errors="replace").splitlines()
            fark = "\n".join("+" + s for s in satirlar[:240])
            return {"dosya": rel, "fark": fark, "kalan": max(0, len(satirlar) - 240), "yeni": True}
        except OSError as err:
            raise ValueError(f"Dosya okunamadı: {err}") from err
    satirlar = fark.splitlines()
    return {"dosya": rel, "fark": "\n".join(satirlar[:260]), "kalan": max(0, len(satirlar) - 260), "yeni": False}


def dal_sil(kok: Path, dal: str) -> dict:
    """Yalnızca ana dala birleşmiş dalı güvenli biçimde (git branch -d, --force yok) siler."""
    kok = Path(kok).resolve()
    ad = (dal or "").strip()
    if not ad or ad.startswith("-") or ad in ("main", "master"):
        raise ValueError("Bu dal silinemez.")
    aktif = _git(kok, "branch", "--show-current")[1].strip()
    if ad == aktif:
        raise ValueError("Aktif dal silinemez.")
    kod, _, hata = _git(kok, "branch", "-d", ad)
    if kod != 0:
        raise RuntimeError(hata.strip() or f"{ad} silinemedi (dal henüz birleşmemiş olabilir).")
    return analiz(kok)
