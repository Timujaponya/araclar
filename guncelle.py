"""GitHub'daki kararlı Araçlar paketini denetleme ve yerinde güncelleme."""
import argparse
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import sqlite3
import stat
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from contextlib import closing, contextmanager, nullcontext
from pathlib import Path

DEPO = "Timujaponya/araclar"
API = f"https://api.github.com/repos/{DEPO}/releases/latest"
KOK = Path(__file__).resolve().parent
DIZINLER = ("asistanlar", "bakim", "devir", "pano", "pencere")
SINIR = 32 * 1024 * 1024


class Hata(Exception):
    pass


def _al(url, sinir):
    istek = urllib.request.Request(url, headers={"User-Agent": "Araclar-Guncelle"})
    try:
        with urllib.request.urlopen(istek, timeout=25) as yanit:
            if not yanit.geturl().startswith("https://"):
                raise Hata("Güvenli indirme bağlantısı kurulamadı.")
            veri = yanit.read(sinir + 1)
    except urllib.error.HTTPError as hata:
        if hata.code in (403, 429):
            raise Hata("GitHub istek sınırına ulaşıldı. Daha sonra tekrar dene.") from hata
        raise Hata(f"GitHub isteği başarısız oldu (HTTP {hata.code}).") from hata
    except (OSError, http.client.HTTPException) as hata:
        raise Hata("GitHub’a ulaşılamadı. İnternet bağlantını kontrol et.") from hata
    if len(veri) > sinir:
        raise Hata("İndirme boyut sınırını aştı.")
    return veri


def _numara(surum):
    if not isinstance(surum, str) or not re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}", surum):
        raise Hata("Geçersiz sürüm numarası.")
    return tuple(map(int, surum.split(".")))


def yerinde(kok):
    # Kaynak ağacını veya pip'in paylaşılan paket dizinini değiştirme.
    return (not (kok / ".git").exists() and not (kok / "pyproject.toml").exists()
            and kok.name.lower() not in ("site-packages", "dist-packages")
            and all((kok / ad).is_file() for ad in ("araclar.py", "kur.py", "gereksinimler.txt", "REHBER.md")))


def kontrol(mevcut):
    try:
        yayin = json.loads(_al(API, 1024 * 1024))
        etiket = yayin["tag_name"]
        if yayin["draft"] or yayin["prerelease"] or not isinstance(etiket, str) or not etiket.startswith("v"):
            raise Hata("Kararlı bir sürüm bulunamadı.")
        son = etiket[1:]
        yeni = _numara(son) > _numara(mevcut)
        ad = f"araclar-{son}-tasinabilir.zip"
        paket = next(a for a in yayin["assets"] if a["name"] == ad)
        ozet = paket["digest"]
        if not isinstance(ozet, str) or not re.fullmatch("sha256:[a-f0-9]{64}", ozet):
            raise Hata("GitHub paketinin SHA-256 özeti eksik.")
    except (ValueError, TypeError, KeyError, StopIteration) as hata:
        raise Hata("GitHub sürüm bilgisi veya ZIP paketi eksik.") from hata
    return {"mevcut": mevcut, "son": son, "yeni": yeni, "ad": ad, "sha256": ozet[7:]}


def _indir(bilgi):
    url = f"https://github.com/{DEPO}/releases/download/v{bilgi['son']}/{bilgi['ad']}"
    veri = _al(url, SINIR)
    if hashlib.sha256(veri).hexdigest() != bilgi["sha256"]:
        raise Hata("SHA-256 doğrulaması başarısız. Paket kullanılmadı.")
    return veri


def indir(bilgi, dizin):
    veri = _indir(bilgi)
    yol = dizin / bilgi["ad"]
    try:
        dizin.mkdir(parents=True, exist_ok=True)
        with yol.open("xb") as dosya:
            dosya.write(veri)
    except FileExistsError as hata:
        raise Hata("Aynı adlı ZIP zaten var. Mevcut dosyayı taşıyıp tekrar dene.") from hata
    except OSError as hata:
        raise Hata("ZIP dosyası kaydedilemedi. Yazma iznini ve disk alanını kontrol et.") from hata
    return str(yol)


def _surum(kok):
    eslesen = re.search(r'^SURUM = "([0-9.]+)"$', (kok / "araclar.py").read_text("utf-8"), re.M)
    if not eslesen:
        raise Hata("Uygulama sürümü okunamadı.")
    return eslesen[1]


def _ac(veri, son, hedef):
    import kur
    with zipfile.ZipFile(io.BytesIO(veri)) as z:
        if len(z.infolist()) > 3000 or sum(f.file_size for f in z.infolist()) > 4 * SINIR:
            raise Hata("Paket boyut sınırını aştı.")
        for f in z.infolist():
            parcalar = f.filename.rstrip("/").split("/")
            if (parcalar[0] != "araclar-" + son or stat.S_ISLNK(f.external_attr >> 16)
                    or any(not a or a.endswith((" ", ".")) or "\\" in a or ":" in a
                           or re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", a)
                           for a in parcalar)):
                raise Hata("ZIP içinde geçersiz bir dosya yolu var.")
            if f.is_dir():
                continue
            yol = hedef.joinpath(*parcalar[1:])
            yol.parent.mkdir(parents=True, exist_ok=True)
            with z.open(f) as kaynak, yol.open("xb") as cikti:
                shutil.copyfileobj(kaynak, cikti)
    if (hedef / "araclar.sh").is_file():
        (hedef / "araclar.sh").chmod(0o755)
    gereken = [*kur.KOK_DOSYALARI, "pencere/web/pencere.js", "pencere/web/pencere.css", "pencere/web/index.html", "pencere/merkez.py", "asistanlar/temel.py",
               "pano/__main__.py", "bakim/__main__.py", "devir/devir.py"]
    if any(not (hedef / ad).is_file() for ad in gereken) or _surum(hedef) != son:
        raise Hata("Paket eksik veya sürümü uyuşmuyor.")
    for dosya in hedef.rglob("*.py"):
        compile(dosya.read_bytes(), str(dosya), "exec")


@contextmanager
def _kilit(yol):
    try:
        with closing(sqlite3.connect(yol, timeout=0)) as bag:
            bag.execute("BEGIN EXCLUSIVE")
            yield
    except sqlite3.Error as hata:
        raise Hata("Uygulama veya başka bir güncelleme açık. Kapatıp tekrar dene.") from hata


def _yerlestir(kok, kaynak):
    """Aynı diskte taşı. Hata olursa tamamlanan adımları ters sırada geri al."""
    import kur
    adlar = [*DIZINLER, *kur.KOK_DOSYALARI, "kurulum.json"]
    # Yeni sürümlerin eklediği kök modülleri eski kur.py henüz tanımayabilir.
    for modul in kaynak.glob("*.py"):
        if modul.name not in adlar and modul.stem.isidentifier() and not modul.name.startswith("test_"):
            if (kok / modul.name).exists():
                raise Hata("Yeni modülle aynı adı taşıyan yerel bir dosya var. Güncelleme durduruldu.")
            adlar.append(modul.name)
    for ad in ("README.md", "LICENSE", "Araclar.cmd", "Kur.cmd", "araclar.sh"):
        if (kok / ad).is_file() and (kaynak / ad).is_file():
            adlar.append(ad)
    yedek = kok / ".onceki-surum"
    eski = kaynak.parent / "eski-yedek"
    islemler = []

    def tasi(a, b):
        a.rename(b)
        islemler.append((a, b))

    if any(p.is_symlink() or (os.name == "nt" and p.exists() and
                              p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
           for p in [yedek, *(kok / a for a in adlar)]):
        raise Hata("Bağlantılı kurulum dosyaları yerinde güncellenemez.")
    try:
        if yedek.exists():
            tasi(yedek, eski)
        bos = kaynak.parent / "bos"
        bos.mkdir()
        tasi(bos, yedek)
        for ad in adlar:
            if (kok / ad).exists():
                tasi(kok / ad, yedek / ad)
            if (kaynak / ad).exists():
                tasi(kaynak / ad, kok / ad)
    except BaseException:
        for a, b in reversed(islemler):
            b.rename(a)
        raise


def uygula(bilgi, kok=KOK, *, merkez=None):
    if not yerinde(kok):
        raise Hata("Kaynak kod ve pip kurulumlarında yerinde güncelleme yapılmaz. ZIP paketini indir.")
    if not bilgi["yeni"] or _numara(bilgi["son"]) <= _numara(bilgi["mevcut"]):
        return
    if merkez and merkez.mesgul():
        raise Hata("Güncellemeden önce çalışan görevlerin bitmesini bekle.")
    veri = _indir(bilgi)
    pencere = Path.home() / ".config" / "araclar" / "pencere.kilit"
    try:
        with _kilit(kok / ".guncelle.kilit"), tempfile.TemporaryDirectory(dir=kok, ignore_cleanup_errors=True) as tmp:
            kaynak = Path(tmp) / "paket"
            _ac(veri, bilgi["son"], kaynak)
            kilit = merkez.kilit if merkez else nullcontext()
            if not merkez and pencere.exists():
                kilit = _kilit(pencere)
            with kilit:
                if merkez and merkez.mesgul():
                    raise Hata("Güncellemeden önce çalışan görevlerin bitmesini bekle.")
                if _surum(kok) != bilgi["mevcut"]:
                    raise Hata("Sürüm değişti. Araçlar’ı yeniden aç.")
                _yerlestir(kok, kaynak)
    except (zipfile.BadZipFile, SyntaxError, ValueError, RuntimeError, EOFError) as hata:
        raise Hata("Güncelleme paketi geçersiz veya Python sürümüyle uyumsuz.") from hata
    except OSError as hata:
        raise Hata("Güncelleme yazılamadı. Dosya izinlerini ve disk alanını kontrol et.") from hata


def main(argv, mevcut):
    p = argparse.ArgumentParser(prog="araclar guncelle", description="GitHub’daki son kararlı Araçlar sürümünü yükler.")
    secim = p.add_mutually_exclusive_group()
    secim.add_argument("--kontrol", action="store_true", help="Yalnızca sürümü kontrol et")
    secim.add_argument("--indir", action="store_true", help="Doğrulanmış ZIP’i geçerli klasöre indir")
    p.add_argument("--evet", "-y", action="store_true", help="Yükleme sorusunu atla")
    a = p.parse_args(argv)
    try:
        bilgi = kontrol(mevcut)
        print(f"Mevcut v{mevcut} · Son kararlı v{bilgi['son']}")
        if a.indir:
            print(indir(bilgi, Path.cwd()))
        elif not bilgi["yeni"]:
            print("Araçlar güncel.")
        elif a.kontrol:
            print("Güncelleme var. Yüklemek için araclar guncelle çalıştır.")
        elif not yerinde(KOK):
            raise Hata("Bu kopya yerinde güncellenemez. Paketi almak için araclar guncelle --indir çalıştır.")
        else:
            if not a.evet:
                if not sys.stdin or not sys.stdin.isatty():
                    raise Hata("Etkileşimsiz yükleme için --evet ver.")
                if input("Önceki sürüm yedeklenip güncelleme yüklensin mi? [e/H] ").strip().lower() not in ("e", "evet"):
                    return 0
            uygula(bilgi)
            print(f"Araçlar v{bilgi['son']} yüklendi. Araçlar’ı yeniden aç.")
    except (Hata, EOFError, KeyboardInterrupt) as hata:
        print(str(hata) or "Güncelleme iptal edildi.", file=sys.stderr)
        return 1
    return 0
