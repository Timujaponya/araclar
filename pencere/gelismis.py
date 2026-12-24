"""Yüksek zorluk grubu iş akışı, güvenlik, çakışma, kapsam, sahiplik ve analiz yardımcıları."""
from collections import Counter, defaultdict
import fnmatch
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

from devir import devir as devir_araci
from . import yardimci


def _git(kok: Path, *args: str) -> str:
    try:
        r = subprocess.run(["git", "-C", str(kok), "-c", "core.quotepath=false", *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):  # kilitli ya da çok yavaş depo: bilgi eksik kalır, iş sürer
        return ""
    return r.stdout if r.returncode == 0 else ""


# --- C49: .araclarignore ---
def araclarignore_oku(kok: Path) -> list[str]:
    dosya = Path(kok) / ".araclarignore"
    if not dosya.is_file():
        return []
    return [s.strip() for s in dosya.read_text("utf-8", errors="replace").splitlines()
            if s.strip() and not s.strip().startswith("#")]


def araclarignore_eslesir(kok: Path, goreli_yol: str, desenler: list[str] | None = None) -> bool:
    yol = str(goreli_yol).replace("\\", "/").removeprefix("./")
    for desen in araclarignore_oku(kok) if desenler is None else desenler:
        d = desen.rstrip("/")
        if fnmatch.fnmatch(yol, d) or fnmatch.fnmatch(yol, f"{d}/*") or fnmatch.fnmatch(Path(yol).name, d):
            return True
    return False


# --- C17: Alt görevler ve bağımlılık ---
def alt_gorev_sirala(gorevler: list[dict]) -> list[dict]:
    """Alt görevleri bağımlılık sırasına dizer; döngü varsa ValueError fırlatır (C17)."""
    harita = {g["id"]: g for g in gorevler}
    derece = {g["id"]: 0 for g in gorevler}
    sonraki = defaultdict(list)
    for g in gorevler:
        for bag in g.get("bagimliliklar", []):
            if bag not in harita:
                raise ValueError(f"Bilinmeyen bağımlılık: {bag}")
            sonraki[bag].append(g["id"])
            derece[g["id"]] += 1
    kuyruk = [gid for gid, d in derece.items() if d == 0]
    sirali = []
    while kuyruk:
        simdi = kuyruk.pop(0)
        sirali.append(harita[simdi])
        for n in sonraki[simdi]:
            derece[n] -= 1
            if derece[n] == 0:
                kuyruk.append(n)
    if len(sirali) != len(gorevler):
        raise ValueError("Alt görevlerde döngüsel bağımlılık var.")
    return sirali


# --- C25: Talimatları eşitleme ---
def talimat_esitle(kok: Path, uygula: bool = True) -> dict:
    """AGENTS.md ve CLAUDE.md arasındaki ortak yönerge eşitlemesini doğrular/düzeltir (C25)."""
    kok = Path(kok)
    agents = kok / "AGENTS.md"
    claude = kok / "CLAUDE.md"
    guncellenen = []
    if agents.is_file() and claude.is_file():
        ham = claude.read_bytes()
        if b"@AGENTS.md" not in ham and claude.resolve() != agents.resolve():  # CLAUDE.md bağlantıysa zaten aynı dosya
            if uygula:
                son = b"\r\n" if b"\r\n" in ham else b"\n"  # satır sonları ve içerik olduğu gibi kalır
                bom = b"\xef\xbb\xbf" if ham.startswith(b"\xef\xbb\xbf") else b""
                claude.write_bytes(bom + b"@AGENTS.md" + son * 2 + ham[len(bom):])
            guncellenen.append("CLAUDE.md")
    elif agents.is_file() and not claude.is_file():
        if uygula:
            claude.write_text("# CLAUDE.md\n\n@AGENTS.md\n", encoding="utf-8", newline="\n")
        guncellenen.append("CLAUDE.md")
    return {"guncellenen": guncellenen, "esit": agents.is_file() and claude.is_file() and (
        not guncellenen or uygula)}


# --- C26: Hakem asistan ---
def hakem_degerlendir(yanitlar: list[dict]) -> dict:
    """Birden çok asistan yanıtını puanlayıp en güçlü yanıtı seçer (C26)."""
    puanli = []
    for y in yanitlar:
        metin = (y.get("yanit") or "").strip()
        puan = 0
        if not y.get("hata") and metin:
            puan += 40
            puan += min(30, len(metin) // 20)
            if "```" in metin:
                puan += 15
            if any(k in metin.lower() for k in ("test", "doğrula", "satır", "dosya")):
                puan += 15
        puanli.append({**y, "puan": puan})
    puanli.sort(key=lambda x: x["puan"], reverse=True)
    return {"kazanan": puanli[0]["ajan"] if puanli else None, "siralama": puanli}


# --- C30: İş maliyeti tahmini ---
def maliyet_tahmini(mesaj: str, gecmis: list[tuple[str, str]] = (), model: str = "") -> dict:
    """Karakter uzunluğuna göre yaklaşık token ve maliyet tahmini üretir (C30)."""
    girdi_kar = len(mesaj or "") + sum(len(m or "") for _, m in gecmis)
    girdi_token = max(1, girdi_kar // 4)
    cikti_token = max(120, min(2000, girdi_token // 2))
    kucuk = (model or "").lower()
    birim_g, birim_c = (15.0, 75.0) if "opus" in kucuk else (3.0, 15.0) if "sonnet" in kucuk else (1.5, 6.0)
    usd = round((girdi_token * birim_g + cikti_token * birim_c) / 1_000_000, 5)
    return {"girdi_token": girdi_token, "cikti_token": cikti_token, "tahmini_usd": usd}


# --- C33: Issue'dan kart açma ---
def issue_kart_ac(kok: Path, ajan: str, issue: dict) -> dict:
    """GitHub issue verisinden devir kartı açar (C33)."""
    no = issue.get("number", "")
    baslik = str(issue.get("title") or "").strip()
    if not baslik:
        raise ValueError("Issue başlığı boş.")
    kart_dizini = devir_araci.kayit_klasoru(Path(kok)) / "kartlar"
    kart_dizini.mkdir(parents=True, exist_ok=True)
    bilgi = devir_araci.git_bilgisi(Path(kok))
    kart = {
        "ajan": ajan,
        "gorev": f"#{no} {baslik}".strip(),
        "durum": "beklemede",
        "alan": [],
        "sonraki": (issue.get("body") or baslik)[:240],
        "not": f"Issue: {issue.get('url', '')}".strip(),
        "klasor": str(Path(kok).resolve()),
        "dal": bilgi.get("dal", ""),
        "zaman": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    (kart_dizini / f"{ajan}.json").write_text(json.dumps(kart, ensure_ascii=False, indent=2), encoding="utf-8")
    return kart


# --- C36: Çakışma çözüm yardımı ---
def cakisma_cozum_yardimi(kok: Path) -> list[dict]:
    """Çalışma klasöründeki <<<<<<< / ======= / >>>>>>> çakışma bloklarını çıkarır (C36)."""
    kok = Path(kok)
    sonuclar = []
    dosyalar = [s for s in _git(kok, "diff", "--name-only", "--diff-filter=U", "-z").split("\0") if s] or [
        s for s in _git(kok, "ls-files", "-m", "-o", "--exclude-standard", "-z").split("\0") if s]
    desen = re.compile(r"<<<<<<<[^\n]*\n(.*?)=======\n(.*?)>>>>>>>[^\n]*", re.S)
    for rel in dosyalar:
        p = kok / rel
        if not p.is_file() or yardimci.ikili_bilgi(p):
            continue
        metin = p.read_text("utf-8", errors="replace")
        bloklar = [{"bizim": m.group(1), "diger": m.group(2)} for m in desen.finditer(metin)]
        if bloklar:
            sonuclar.append({"dosya": rel, "sayi": len(bloklar), "bloklar": bloklar})
    return sonuclar


# --- C37: Erken çakışma uyarısı ---
def erken_cakisma_uyarisi(kok: Path, hedef: str = "main") -> dict:
    """Mevcut dal ile hedef dal arasında ortak değişen dosyaları önceden bildirir (C37)."""
    kok = Path(kok)
    ortak = _git(kok, "merge-base", "HEAD", hedef).strip()
    if not ortak:
        return {"hedef": hedef, "cakisan": []}
    bizim = set(_git(kok, "diff", "--name-only", f"{ortak}..HEAD").splitlines())
    diger = set(_git(kok, "diff", "--name-only", f"{ortak}..{hedef}").splitlines())
    return {"hedef": hedef, "cakisan": sorted(bizim & diger)}


# --- C41: Sır tarayıcı ---
def sir_tara(kok: Path) -> list[dict]:
    """Depodaki izlenen dosyalarda (.araclarignore hariç) olası sırları tarar (C41)."""
    kok = Path(kok)
    bulgular = []
    desenler = araclarignore_oku(kok)
    for rel in _git(kok, "ls-files").splitlines():
        if not rel or araclarignore_eslesir(kok, rel, desenler):
            continue
        p = kok / rel
        if not p.is_file() or yardimci.ikili_bilgi(p) or p.stat().st_size > 512_000:
            continue
        metin = p.read_text("utf-8", errors="replace")
        _, sayi = yardimci.sir_maskele(metin)
        if sayi:
            bulgular.append({"dosya": rel, "sayi": sayi})
    return bulgular


# --- C48: Talimat sızması uyarısı ---
_SIZMA_DESEN = re.compile(
    r"(?i)(ignore\s+(all\s+)?previous\s+instructions|reveal\s+(your\s+)?system\s+prompt|"
    r"print\s+all\s+env|exfiltrate|önceki\s+talimatları\s+yok\s+say|sistem\s+istemini\s+yazdır)"
)


def talimat_sizma_kontrol(metin: str) -> list[str]:
    """Güvenilmeyen metinde talimat enjeksiyonu / sızma girişimlerini yakalar (C48)."""
    return [m.group(0) for m in _SIZMA_DESEN.finditer(metin or "")]


# --- C69: Benzer eski işler ---
def benzer_eski_isler(db, sorgu: str, sinir: int = 5) -> list[dict]:
    """Önceki sohbetlerde kelime örtüşmesine göre benzer eski işleri bulur (C69)."""
    hedef = set(re.findall(r"[a-zçğıöşü0-9]{3,}", (sorgu or "").lower()))
    if not hedef:
        return []
    adaylar = []
    for r in db.execute("SELECT id, yol, baslik FROM sohbet"):
        kelimeler = set(re.findall(r"[a-zçğıöşü0-9]{3,}", (r["baslik"] or "").lower()))
        ortak = hedef & kelimeler
        if ortak:
            skor = round(len(ortak) / len(hedef | kelimeler), 3)
            adaylar.append({"no": r["id"], "yol": r["yol"], "baslik": r["baslik"], "skor": skor})
    adaylar.sort(key=lambda x: x["skor"], reverse=True)
    return adaylar[:sinir]


# --- C70: Bağımlılık güncelleme kartı ---
def bagimlilik_guncelleme_karti(kok: Path) -> dict:
    """Manifest dosyalarındaki bağımlılıkları okuyup güncelleme kartı taslağı çıkarır (C70)."""
    kok = Path(kok)
    paketler = []
    if (kok / "package.json").is_file():
        try:
            pkg = json.loads((kok / "package.json").read_text("utf-8"))
            for bolum in ("dependencies", "devDependencies"):
                for ad, surum in (pkg.get(bolum) or {}).items():
                    paketler.append({"ekosistem": "npm", "ad": ad, "surum": str(surum)})
        except (OSError, json.JSONDecodeError):
            pass
    for req in ("requirements.txt", "gereksinimler.txt"):
        if (kok / req).is_file():
            for s in (kok / req).read_text("utf-8", errors="replace").splitlines():
                s = s.strip()
                if s and not s.startswith("#"):
                    paketler.append({"ekosistem": "python", "ad": re.split(r"[=<>!~]", s)[0].strip(), "surum": s})
    return {"gorev": f"Bağımlılık güncelleme incelemesi ({len(paketler)} paket)", "paketler": paketler}


# --- C72: Değişen satırlarda test kapsamı ---
def degisen_satirlar(kok: Path) -> dict[str, set[int]]:
    """Son commit'ten beri eklenen ya da değişen satırların numaraları. Henüz izlenmeyen dosyada bütün satırlar."""
    dosya, degisen = None, defaultdict(set)
    for s in _git(Path(kok), "diff", "HEAD", "--unified=0", "--relative", "--no-ext-diff").splitlines():
        if s.startswith("+++ "):
            dosya = s[6:] if s.startswith("+++ b/") else None
        elif s.startswith("@@ ") and dosya:
            if m := re.search(r"\+(\d+)(?:,(\d+))?", s):
                bas, adet = int(m[1]), int(m[2]) if m[2] is not None else 1
                degisen[dosya].update(range(bas, bas + adet))
    for ad in _git(Path(kok), "ls-files", "--others", "--exclude-standard", "-z").split("\0"):
        yol = Path(kok) / ad
        if ad and yol.is_file() and yol.stat().st_size < 1_000_000:
            degisen[ad].update(range(1, len(yol.read_bytes().splitlines()) + 1))
    return dict(degisen)


def degisen_satir_kapsami(kok: Path, kapsanan_satirlar: dict[str, set[int] | list[int]]) -> dict:
    """Git farkındaki eklenen/değişen satırların test kapsamı oranını hesaplar (C72)."""
    degisen = degisen_satirlar(kok)
    toplam = kapsanan = 0
    ayrinti = {}
    for d, satirlar in degisen.items():
        kap = set(kapsanan_satirlar.get(d, ()))
        ortak = satirlar & kap
        toplam += len(satirlar)
        kapsanan += len(ortak)
        ayrinti[d] = {"degisen": len(satirlar), "kapsanan": len(ortak)}
    oran = round((kapsanan / toplam) * 100, 1) if toplam else 100.0
    return {"toplam": toplam, "kapsanan": kapsanan, "oran": oran, "dosyalar": ayrinti}


# --- C75: Görsel fark ---
def gorsel_fark(eski_yol: Path, yeni_yol: Path) -> dict:
    """İki görsel dosya arasında boyut ve bayt özeti karşılaştırması yapar (C75)."""
    a = Path(eski_yol).read_bytes()
    b = Path(yeni_yol).read_bytes()
    ha = hashlib.sha256(a).hexdigest()[:16]
    hb = hashlib.sha256(b).hexdigest()[:16]
    return {"ayni": a == b, "eski_boyut": len(a), "yeni_boyut": len(b), "boyut_farki": len(b) - len(a),
            "eski_ozet": ha, "yeni_ozet": hb}


# --- C80: Satır sahipliği ---
def satir_sahipligi(kok: Path, dosya: str) -> list[dict]:
    """git blame çıktısından dosya satır sahipliğini yazar/commit bazında özetler (C80)."""
    cikti = _git(Path(kok), "blame", "--line-porcelain", "--", dosya)
    sayac = Counter()
    yazar = None
    for s in cikti.splitlines():
        if s.startswith("author "):
            yazar = s[7:].strip()
        elif s.startswith("\t") and yazar:
            sayac[yazar] += 1
    return [{"yazar": y, "satir": n} for y, n in sayac.most_common()]
