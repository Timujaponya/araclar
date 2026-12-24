"""Devir raporları, asistan karnesi, roller, kalite ölçümü ve Git iş akışı yardımcıları (Orta grup Batch 4)."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import subprocess
import time

from devir import devir as devir_araci
from . import yardimci


ROLLER = {
    "planlayici": {"ad": "Planlayıcı", "aciklama": "Dosyaya dokunmadan kapsam, risk ve adım planı çıkarır."},
    "uygulayici": {"ad": "Uygulayıcı", "aciklama": "Onaylı planı en küçük ve temiz değişikliklerle kodlar."},
    "inceleyici": {"ad": "İnceleyici", "aciklama": "Hata riski, güvenlik ve eksikleri dosya/satırla raporlar."},
    "testci": {"ad": "Testçi", "aciklama": "Kenar durumlarını ve regresyon testlerini yazar ve doğrular."},
}

_TR_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _git(kok: Path, *args: str) -> str:
    try:
        r = subprocess.run(["git", "-C", str(kok), "-c", "core.quotepath=false", *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):  # kilitli ya da çok yavaş depo: bilgi eksik kalır, iş sürer
        return ""
    return r.stdout if r.returncode == 0 else ""


def degisen(kok: Path) -> list[tuple[str, str]]:
    """[(git durum kodu, yol)]. -z: boşluklu ve Türkçe adlar tırnaklanmadan gelir."""
    parcalar = iter(_git(kok, "status", "--porcelain", "-z", "--untracked-files=all").split("\0"))
    sonuc = []
    for p in parcalar:
        if len(p) > 3:
            sonuc.append((p[:2], p[3:]))
            if "R" in p[:2] or "C" in p[:2]:
                next(parcalar, None)  # eski ad
    return sonuc


def ana_dal(kok: Path) -> str:
    uzak = _git(kok, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").strip()
    return next((d for d in ("main", "master", uzak) if d and _git(kok, "rev-parse", "--verify", "--quiet", d).strip()), "main")


def _kartlari_oku(kok: Path) -> list[dict]:
    try:
        kayit = devir_araci.kayit_klasoru(kok)
        sozluk = devir_araci.kartlar(kayit)
    except Exception:
        return []
    return [{**v, "ajan": ad} for ad, v in sozluk.items()]


def _kart_dosyasi(kok: Path, ajan: str) -> Path:
    return devir_araci.kayit_klasoru(kok) / "kartlar" / f"{ajan}.json"


def devir_kalitesi(kart: dict) -> dict:
    """Devir kartının eksiksizliğini 0-100 arası puanlar ve eksikleri listeler (C15)."""
    puan, eksikler = 0, []
    kontroller = (
        ("gorev", 25, "Görev açıklaması eksik"),
        ("alan", 20, "Dokunulan dosya alanı belirtilmemiş"),
        ("test", 25, "Son test sonucu yazılmamış"),
        ("sonraki", 20, "Sıradaki somut adım boş"),
        ("not", 10, "Kısa bağlam notu eklenebilir"),
    )
    for alan, agirlik, mesaj in kontroller:
        deger = kart.get(alan)
        if deger and (not isinstance(deger, list) or len(deger) > 0):
            puan += agirlik
        else:
            eksikler.append(mesaj)
    return {"puan": puan, "eksikler": eksikler, "iyi": puan >= 75}


def eski_kartlar(kok: Path, gun: int = 2) -> list[dict]:
    """İki günden uzun süredir açık/beklemede kalan kartları seçeneklerle listeler (C16)."""
    simdi = time.time()
    esik = gun * 86400
    sonuc = []
    for k in _kartlari_oku(kok):
        if k.get("durum") in ("bitti", "devredildi"):
            continue
        ertele = k.get("ertele_sonu", 0)
        if ertele and ertele > simdi:
            continue
        guncel = k.get("guncellendi_ts")
        if guncel is None and (k.get("guncellendi") or k.get("zaman")):
            try:
                guncel = datetime.fromisoformat((k.get("guncellendi") or k.get("zaman")).replace("Z", "+00:00")).timestamp()
            except ValueError:
                guncel = None
        if guncel is not None and (simdi - guncel) >= esik:
            sonuc.append({
                "ajan": k["ajan"],
                "gorev": k.get("gorev", ""),
                "durum": k.get("durum", ""),
                "gun": round((simdi - guncel) / 86400, 1),
                "secenekler": ["kapat", "devret", "ertele"],
            })
    return sonuc


def kart_islem(kok: Path, ajan: str, eylem: str, hedef_ajan: str = "", ertele_gun: int = 2) -> dict:
    """Eski kart için kapatma, devretme veya erteleme uygular (C16)."""
    dosya = _kart_dosyasi(kok, ajan)
    if not dosya.is_file():
        raise ValueError(f"Kart bulunamadı: {ajan}")
    kart = json.loads(dosya.read_text("utf-8"))
    if eylem == "kapat":
        kart.update(durum="bitti", zaman=devir_araci.simdi(), ogrenim=karttan_ogrenim(kart))
        kart.pop("devredilen", None)
    elif eylem == "ertele":
        kart["ertele_sonu"] = time.time() + max(1, ertele_gun) * 86400
    elif eylem == "devret":
        kart.update(durum="beklemede", zaman=devir_araci.simdi())
        kart.pop("devredilen", None)
        if hedef_ajan:
            kart["devredilen"] = devir_araci.ad_dogrula(hedef_ajan)
    else:
        raise ValueError("Geçersiz kart eylemi.")
    devir_araci.kart_yaz(devir_araci.kayit_klasoru(kok), ajan, kart)
    return kart


def karttan_ogrenim(kart: dict) -> str:
    """Kapanan karttan tekrar kullanılabilir kısa öğrenim özeti çıkarır (C19)."""
    parcalar = []
    if kart.get("gorev"):
        parcalar.append(f"Görev: {kart['gorev']}")
    if kart.get("test"):
        parcalar.append(f"Doğrulama: {kart['test']}")
    if kart.get("karar"):
        parcalar.append(f"Karar: {kart['karar']}")
    if kart.get("not"):
        parcalar.append(f"Not: {kart['not']}")
    return " · ".join(parcalar) or "Özetlenecek alan yok."


def commit_kart_bagla(kok: Path, ajan: str, commit_sha: str) -> dict:
    """Commit ile devir kartı arasında karşılıklı bağlantı kurar (C14)."""
    dosya = _kart_dosyasi(kok, ajan)
    if not dosya.is_file():
        raise ValueError(f"Kart bulunamadı: {ajan}")
    kart = json.loads(dosya.read_text("utf-8"))
    commitler = list(kart.get("commitler") or [])
    if commit_sha and commit_sha not in commitler:
        commitler.append(commit_sha)
    kart["commitler"] = commitler[-50:]
    devir_araci.kart_yaz(devir_araci.kayit_klasoru(kok), ajan, kart)
    return {"ajan": ajan, "commitler": commitler}


def kart_gecmisi(kok: Path, ajan: str, tur_sayisi: int = 0) -> dict:
    """Kartın tur ve commit geçmişini birleştirir (C13)."""
    dosya = _kart_dosyasi(kok, ajan)
    kart = json.loads(dosya.read_text("utf-8")) if dosya.is_file() else {}
    bagli = list(kart.get("commitler") or [])
    son_commitler = [s for s in _git(kok, "log", "-10", "--format=%h %as %s").splitlines() if s.strip()]
    return {"ajan": ajan, "tur_sayisi": tur_sayisi, "bagli_commitler": bagli, "son_commitler": son_commitler}


def ortak_not_oku(kok: Path) -> str:
    """Depo içi ortak proje notlarını okur (C28)."""
    dizin = devir_araci.kayit_klasoru(kok)
    dosya = dizin / "notlar.md"
    return dosya.read_text("utf-8") if dosya.is_file() else ""


def ortak_not_yaz(kok: Path, metin: str) -> str:
    """Depo içi ortak proje notlarını kaydeder (C28)."""
    dizin = devir_araci.kayit_klasoru(kok)
    dizin.mkdir(parents=True, exist_ok=True)
    dosya = dizin / "notlar.md"
    dosya.write_text(metin or "", encoding="utf-8", newline="\n")
    return metin or ""


def kilit_rozetleri(kok: Path) -> list[dict]:
    """Aktif kartların üstlendiği dosya alanlarını kilit rozetleri olarak döndürür (C29)."""
    rozetler = []
    for k in _kartlari_oku(kok):
        if k.get("durum") == "aktif" and k.get("alan"):
            rozetler.append({"ajan": k["ajan"], "alan": k["alan"], "gorev": k.get("gorev", "")})
    return rozetler


def karttan_dal_adi(gorev: str, on_ek: str = "gelistirme") -> str:
    """Kart başlığından geçerli Git dal adı üretir (C34)."""
    temiz = (gorev or "is").translate(_TR_ASCII).lower()
    parcalar = re.findall(r"[a-z0-9]+", temiz)[:6]
    govde = "-".join(parcalar) or "yeni-is"
    on = re.sub(r"[^a-z0-9-]", "", on_ek.translate(_TR_ASCII).lower()) or "gelistirme"
    return f"{on}/{govde}"


def commit_mesaji_oner(kok: Path, gorev: str = "") -> str:
    """Değişen dosyalar ve görevden kısa commit mesajı önerir (C31)."""
    dosyalar = [y for _, y in degisen(kok)]
    alanlar = sorted({d.split("/")[0] for d in dosyalar if "/" in d}) or ["depo"]
    kapsam = alanlar[0] if len(alanlar) == 1 else ", ".join(alanlar[:2])
    ozet = (gorev or "").strip() or (f"{len(dosyalar)} dosya güncellendi" if dosyalar else "değişiklik yok")
    return f"{kapsam}: {ozet[:65]}"


def pr_taslagi(kok: Path, hedef: str = "", gorev: str = "") -> str:
    """Daldaki commit'lerden Markdown PR taslağı üretir (C32)."""
    hedef = hedef or ana_dal(kok)
    commitler = [s for s in _git(kok, "log", f"{hedef}..HEAD", "--format=- %s (`%h`)").splitlines() if s.strip()]
    if not commitler:
        commitler = [s for s in _git(kok, "log", "-5", "--format=- %s (`%h`)").splitlines() if s.strip()]
    baslik = gorev.strip() or (commitler[0][2:].split(" (`")[0] if commitler else "PR Taslağı")
    return (
        f"# {baslik}\n\n"
        "## Özet\n\n"
        + ("\n".join(commitler) if commitler else "- Henüz commit yok.")
        + "\n\n## Doğrulama\n\n- [ ] Testler çalıştırıldı\n- [ ] Değişiklikler gözden geçirildi\n"
    )


def bugunku_degisiklikler(kok: Path) -> dict:
    """Bugün yapılan commit'leri ve commit edilmemiş dosyaları özetler (C38)."""
    bugun = datetime.now().date().isoformat()
    commitler = [s for s in _git(kok, "log", f"--since={bugun} 00:00", "--format=%h %s").splitlines() if s.strip()]
    acik = [f"{kod.strip()} {yol}" for kod, yol in degisen(kok)]
    return {"tarih": bugun, "commitler": commitler, "acik_dosyalar": acik}


def surum_notlari(kok: Path, son: int = 20) -> str:
    """Son commit'leri kategorili sürüm notlarına dönüştürür (C39)."""
    satirlar = [s for s in _git(kok, "log", f"-{son}", "--format=%s (%h)").splitlines() if s.strip()]
    gruplar = defaultdict(list)
    for s in satirlar:
        kucuk = s.lower()
        if any(k in kucuk for k in ("düzelt", "fix", "hata")):
            gruplar["Düzeltmeler"].append(s)
        elif any(k in kucuk for k in ("test", "ci", "sına")):
            gruplar["Test ve Altyapı"].append(s)
        else:
            gruplar["Yenilikler ve İyileştirmeler"].append(s)
    cikti = ["# Sürüm Notları"]
    for baslik in ("Yenilikler ve İyileştirmeler", "Düzeltmeler", "Test ve Altyapı"):
        if gruplar[baslik]:
            cikti.append(f"\n## {baslik}\n")
            cikti.extend(f"- {x}" for x in gruplar[baslik])
    return "\n".join(cikti) + "\n"


def test_silme_uyarisi(kok: Path) -> list[str]:
    """Commit edilmemiş farkta silinen test dosyalarını veya test işlevlerini yakalar (C74)."""
    uyarilar = []
    for kod, yol in degisen(kok):
        if "D" in kod:
            if re.search(r"(?i)(^|/)test_|\.test\.|\.spec\.", yol):
                uyarilar.append(f"Test dosyası silinmiş: {yol}")
    fark = _git(kok, "diff", "HEAD", "--unified=0")
    for s in fark.splitlines():
        if s.startswith("-") and not s.startswith("---") and re.search(r"^\-\s*(def\s+test_|test\(|it\()", s):
            uyarilar.append(f"Test kaldırılmış: {s[1:].strip()[:80]}")
    return uyarilar


def bicim_kontrol(kok: Path, dosyalar: list[str] | None = None) -> list[dict]:
    """Değişen metin dosyalarında sondaki boşluk ve eksik son satır sorunlarını bulur (C73)."""
    if dosyalar is None:
        dosyalar = [y for _, y in degisen(kok)]
    oneriler = []
    for rel in dosyalar:
        p = Path(kok) / rel
        if not p.is_file() or yardimci.ikili_bilgi(p):
            continue
        try:
            ham = p.read_bytes()
            metin = ham.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        sorunlar = []
        if metin and not metin.endswith("\n"):
            sorunlar.append("Dosya sonunda yeni satır eksik")
        bosluklu = [i + 1 for i, s in enumerate(metin.splitlines()) if s.endswith((" ", "\t"))]
        if bosluklu:
            sorunlar.append(f"Satır sonu boşluğu (satır: {', '.join(map(str, bosluklu[:5]))})")
        if sorunlar:
            oneriler.append({"dosya": rel, "sorunlar": sorunlar})
    return oneriler


def commit_oncesi_kontrol(kok: Path) -> dict:
    """Commit öncesi sır, çakışma işareti, test silme ve biçim kontrolleri (C35)."""
    uyarilar = []
    fark = _git(kok, "diff") + "\n" + _git(kok, "diff", "--cached")
    eklenen = "\n".join(s[1:] for s in fark.splitlines() if s.startswith("+") and not s.startswith("+++"))
    _, sir_sayisi = yardimci.sir_maskele(eklenen)
    if sir_sayisi:
        uyarilar.append(f"Değişikliklerde {sir_sayisi} olası sır/anahtar bulundu.")
    if re.search(r"^(<{7}|={7}|>{7})", eklenen, re.M):
        uyarilar.append("Çözülmemiş birleştirme çakışması işareti (<<<<<<<) bulundu.")
    uyarilar.extend(test_silme_uyarisi(kok))
    bicim = bicim_kontrol(kok)
    return {"temiz": not uyarilar, "uyarilar": uyarilar, "bicim": bicim}


def asistan_karnesi(db) -> list[dict]:
    """Asistan bazında biten işler, kesintiler ve hata türleri (C27 · C55)."""
    istatistik = defaultdict(lambda: {"biten": 0, "kesinti": 0, "hata": 0, "hata_turleri": Counter()})
    for r in db.execute("SELECT ajan, durum FROM tur"):
        ad = r["ajan"] or "Bilinmeyen"
        durum = r["durum"] or ""
        if durum == "tamam":
            istatistik[ad]["biten"] += 1
        elif durum in ("yarım", "Durduruldu"):
            istatistik[ad]["kesinti"] += 1
        elif durum.startswith("Hata"):
            istatistik[ad]["hata"] += 1
            tur = yardimci.hata_siniflandir(durum)["tur"]
            istatistik[ad]["hata_turleri"][tur] += 1
    return [{"ajan": ad, "biten": v["biten"], "kesinti": v["kesinti"], "hata": v["hata"],
             "hata_turleri": dict(v["hata_turleri"])} for ad, v in sorted(istatistik.items())]


def asistan_oner(gorev: str, karneler: list[dict], kotalar: dict, kurulu: list[str]) -> dict:
    """Görev, karne ve mevcut kotaya göre uygun asistanı önerir (C21)."""
    karne_map = {k["ajan"].lower(): k for k in karneler}
    en_iyi, en_puan, gerekce = None, -10**9, ""
    for ad in kurulu:
        puan = 50
        nedenler = []
        kota_list = kotalar.get(ad, [])
        if any(k.get("kullanilan", 0) >= 100 for k in kota_list):
            puan -= 100
            nedenler.append("kotası dolu")
        elif any(k.get("kullanilan", 0) >= 80 for k in kota_list):
            puan -= 20
            nedenler.append("kotası düşük")
        else:
            puan += 15
            nedenler.append("kotası uygun")
        k = karne_map.get(ad.lower(), {})
        puan += k.get("biten", 0) * 2 - k.get("hata", 0) * 5 - k.get("kesinti", 0) * 3
        if puan > en_puan:
            en_iyi, en_puan, gerekce = ad, puan, ", ".join(nedenler)
    return {"ajan": en_iyi, "puan": en_puan, "gerekce": gerekce}


def _yerel_gun(kart: dict) -> str:
    try:
        return datetime.fromisoformat(kart["zaman"].replace("Z", "+00:00")).astimezone().date().isoformat()
    except (KeyError, AttributeError, ValueError):
        return ""


def proje_isleri(kok: Path, turlar: dict[str, int] | None = None) -> list[dict]:
    """Projenin kartları: devir kalitesi, bağlı commit'ler, tur sayısı ve biten işin dersi (C13 · C14 · C15 · C19)."""
    sonuc = []
    kartlar = [k for k in sorted(_kartlari_oku(kok), key=lambda k: k.get("zaman") or "", reverse=True) if k.get("durum") != "devredildi"][:15]
    commitler = {k["ajan"]: [str(sha) for sha in list(k.get("commitler") or [])[-8:] if re.fullmatch("[0-9a-f]{7,64}", str(sha))] for k in kartlar}
    istenen = list(dict.fromkeys(sha for liste in commitler.values() for sha in liste))
    # Bütün kartların commit'leri tek süreçte okunur; silinmiş commit atlanır.
    okunan = [s.split(" ", 1) for s in _git(kok, "log", "--no-walk=unsorted", "--ignore-missing", "--format=%H %h %s", *istenen, "--").splitlines()] if istenen else []
    for k in kartlar:
        konular = [satir for sha in commitler[k["ajan"]] if (satir := next((m for tam, m in okunan if tam.startswith(sha)), None))]
        kalite = devir_kalitesi(k)
        sonuc.append({"kart": k["ajan"], "gorev": k.get("gorev", ""), "durum": k.get("durum", ""), "zaman": k.get("zaman", ""),
                      "sonraki": k.get("sonraki", ""), "kalite": kalite["puan"], "eksikler": kalite["eksikler"],
                      "commitler": konular, "turlar": (turlar or {}).get(k["ajan"].rpartition("-")[2], 0),
                      "ders": karttan_ogrenim(k) if k.get("durum") == "bitti" else ""})
    return sonuc


def ortak_dosyalar(kok: Path) -> list[dict]:
    """Bu klasördeki commit edilmemiş dosyaları başka klasörde de değiştiren açık kartlar (C37)."""
    burada = {y for _, y in degisen(kok)}
    sonuc = []
    for k in _kartlari_oku(kok):
        yol = k.get("klasor")
        if k.get("durum") != "aktif" or not yol or Path(devir_araci.yerel_klasor(yol)).resolve() == Path(kok).resolve():
            continue
        ortak = sorted(y for y in burada if any(devir_araci.desenler_kesisir(y, d) for d in [*k.get("alan", []), *k.get("degisen", [])]))
        if ortak:
            sonuc.append({"kart": k["ajan"], "dosyalar": ortak[:20]})
    return sonuc


def rapor_gunluk_haftalik(kokler: list[Path], db=None) -> dict:
    """Proje ve asistan bazında günlük devir özeti ve haftalık çalışma raporu (C12 · C59)."""
    bugun = datetime.now().date().isoformat()
    hafta_bas = (datetime.now() - timedelta(days=7)).date().isoformat()
    projeler = []
    for kok in kokler:
        p = Path(kok)
        kartlar = _kartlari_oku(p)
        haftalik_commit = [s for s in _git(p, "log", f"--since={hafta_bas}", "--format=%h %as %an %s").splitlines() if s.strip()]
        projeler.append({
            "proje": p.name,
            "yol": str(p),
            "kart_sayisi": len(kartlar),
            "bugun_biten": [k.get("gorev") or k["ajan"] for k in kartlar if k.get("durum") == "bitti" and _yerel_gun(k) == bugun],
            "aktif_kartlar": [k["ajan"] for k in kartlar if k.get("durum") == "aktif"],
            "haftalik_commit_sayisi": len(haftalik_commit),
        })
    karne = asistan_karnesi(db) if db is not None else []
    return {"tarih": bugun, "hafta_baslangic": hafta_bas, "projeler": projeler, "asistanlar": karne}


def pano_gorunumu(kokler: list[Path]) -> dict:
    """Tüm projelerdeki devir kartlarını pano sütunlarına ayırır (C89)."""
    sutunlar = {"beklemede": [], "aktif": [], "bitti": []}
    for kok in kokler:
        p = Path(kok)
        for k in sorted(_kartlari_oku(p), key=lambda k: k.get("zaman") or "", reverse=True):
            durum = k.get("durum")
            if durum not in sutunlar or (durum == "bitti" and len(sutunlar["bitti"]) >= 20):
                continue
            sutunlar[durum].append({
                "proje": p.name, "yol": str(p), "ajan": k["ajan"],
                "gorev": k.get("gorev", ""), "sonraki": k.get("sonraki", ""),
                "kalite": devir_kalitesi(k)["puan"],
            })
    return sutunlar
