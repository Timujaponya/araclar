"""gelistirici: geliştirici araçlarının kendiliğinden yeniden oluşan önbellekleri ve proje derleme klasörleri.

- Önbellekler: pip, uv, npm, Yarn, Gradle, NuGet, Dart/Flutter pub, Unity, Godot gölgelendirici önbelleği,
  JetBrains ve Android Studio önbellekleri (caches/index/tmp/log; ayarlar ve eklentiler kalır).
- Docker: `docker system prune` (durmuş konteynerler, sahipsiz imajlar, kullanılmayan ağlar, yapı önbelleği;
  birimlere/volume dokunmaz).
- Projeler: Unity Library/Temp/obj/Logs, Godot .godot, Unreal Intermediate/DerivedDataCache, node_modules/.next,
  Flutter build/.dart_tool, Gradle .gradle/build, .NET bin/obj. Yalnızca o türün işaret dosyası olan klasörde.

Hepsi yeniden indirilir ya da derlenir; bu yüzden çöpe taşınmaz, doğrudan silinir (çöpe taşımak yer açmaz;
yine de istersen proje klasörleri için --cope). İlgili program açıksa (Unity, Godot, JetBrains, Android Studio),
klasörde git'in izlediği dosya varsa ya da projede bir asistan çalışıyorsa o aday atlanır.

Seçenekler: --gun N (yalnızca N gündür dokunulmamış projeler) · --sadece onbellek|docker|proje ·
--kok KLASÖR (taranacak ek klasör). Taranan klasörler: pano'nun proje listesi + ayar.json'daki
"gelistirici": {"klasorler": [...], "haric": ["ad"]} (yoksa Belgeler altındaki Unity/Godot/Unreal Projects, GitHub, GameDev).
"""
from __future__ import annotations

import csv
import io
import os
import shutil
import stat
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from merkez import (Arac, Baglam, Eylem, aday_dogrula, aktif_klasorleri_koru, alan_karsilastir, ayar_oku,
                    basarisizlari_yeniden_dene, boyut, gb, geri_donusume_tasi, kardes_yolu, maliyet_sirala)

WINDOWS = os.name == "nt"
EV = Path.home()


def _yerel() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or EV / "AppData" / "Local")


def _dolasan() -> Path:
    return Path(os.environ.get("APPDATA") or EV / "AppData" / "Roaming")


def _xdg_cache() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or EV / ".cache")


def insan(bayt: float) -> str:
    return gb(bayt) if bayt >= 1024 ** 3 else f"{bayt / 1024 ** 2:,.0f} MB"


# --- açık programlar -------------------------------------------------------------------

def calisan_surecler() -> set[str]:
    """Çalışan programların küçük harfli adları (uzantısız)."""
    try:
        if WINDOWS:
            r = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=30,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            adlar = {satir[0] for satir in csv.reader(io.StringIO(r.stdout)) if satir}
        else:
            r = subprocess.run(["ps", "-eo", "comm="], capture_output=True, text=True, timeout=30)
            adlar = set(r.stdout.split())
    except (OSError, subprocess.TimeoutExpired):
        return set()
    return {Path(a).stem.lower() for a in adlar}


def _acik_mi(surecler: set[str], adaylar: tuple[str, ...]) -> str | None:
    for s in surecler:
        if any(s == a or s.startswith(a) for a in adaylar):
            return s
    return None


UNITY = ("unity",)
GODOT = ("godot",)
JETBRAINS = ("idea64", "idea", "pycharm64", "pycharm", "rider64", "rider", "webstorm64", "webstorm", "clion64",
             "clion", "goland64", "goland", "phpstorm64", "phpstorm", "datagrip64", "datagrip", "rustrover64")
ANDROID_STUDIO = ("studio64", "studio")


# --- adaylar ---------------------------------------------------------------------------

MALIYET = {"dusuk": "kolay", "orta": "biraz sürer", "yuksek": "uzun sürer"}


@dataclass
class Aday:
    grup: str  # "önbellek" | "docker" | "proje"
    ad: str
    yollar: list[Path] = field(default_factory=list)
    boyut: int = 0
    not_: str = ""
    engel: str = ""
    komut: list[str] | None = None  # varsa silmek yerine bu çalıştırılır
    boyut_metni: str = ""
    son: float = 0.0  # proje için son değişiklik (epoch)
    maliyet: str = "dusuk"  # yeniden oluşturması: dusuk | orta | yuksek
    acilan: int = 0  # temizlikten sonra ölçülen
    zamanlar: dict[Path, float] = field(default_factory=dict)  # taramadaki değişiklik zamanları

    @property
    def etiket(self) -> str:
        b = self.boyut_metni or insan(self.boyut)
        ek = f" · {self.not_}" if self.not_ else ""
        return f"{b:>10}  {self.ad}{ek}" + ("" if self.maliyet == "dusuk" else f" · yeniden oluşması {MALIYET[self.maliyet]}")


@dataclass
class Onbellek:
    ad: str
    yollar: Callable[[], list[Path]]
    not_: str = ""
    surecler: tuple[str, ...] = ()
    komut: Callable[[], list[str] | None] | None = None


def _var(*yollar: Path) -> list[Path]:
    return [y for y in yollar if y.exists()]


def _ide_onbellekleri() -> list[Onbellek]:
    """JetBrains ve Android Studio: her sürümün caches/index/tmp/log klasörleri ayrı aday."""
    sonuc = []
    kokler = [(_yerel() / "JetBrains", JETBRAINS), (_yerel() / "Google", ANDROID_STUDIO)] if WINDOWS else [
        (_xdg_cache() / "JetBrains", JETBRAINS), (_xdg_cache() / "Google", ANDROID_STUDIO)]
    for kok, surecler in kokler:
        if not kok.is_dir():
            continue
        for urun in sorted(kok.iterdir()):
            if not urun.is_dir() or (surecler is ANDROID_STUDIO and not urun.name.startswith("AndroidStudio")):
                continue
            alt = [urun / a for a in ("caches", "index", "tmp", "log")]
            if any(a.exists() for a in alt):
                sonuc.append(Onbellek(f"{urun.name} önbellekleri", lambda alt=alt: _var(*alt),
                                      "ayarlar ve eklentiler kalır; açılışta yeniden dizinler", surecler))
    return sonuc


def onbellekler() -> list[Onbellek]:
    y, d, c = _yerel(), _dolasan(), _xdg_cache()
    uv = shutil.which("uv")
    dotnet = shutil.which("dotnet")
    liste = [
        Onbellek("pip önbelleği", lambda: _var(y / "pip" / "cache") if WINDOWS else _var(c / "pip")),
        Onbellek("uv önbelleği", lambda: _var(y / "uv" / "cache") if WINDOWS else _var(c / "uv"),
                 komut=lambda: [uv, "cache", "clean"] if uv else None),
        Onbellek("npm önbelleği", lambda: _var(y / "npm-cache", d / "npm-cache") if WINDOWS else _var(EV / ".npm" / "_cacache")),
        Onbellek("Yarn önbelleği", lambda: _var(y / "Yarn" / "Cache") if WINDOWS else _var(c / "yarn")),
        Onbellek("Gradle önbelleği", lambda: _var(EV / ".gradle" / "caches"),
                 "Android Studio/Gradle kapalıyken; bağımlılıklar yeniden indirilir", ANDROID_STUDIO + JETBRAINS),
        Onbellek("NuGet paketleri", lambda: _var(EV / ".nuget" / "packages", y / "NuGet" / "v3-cache"),
                 "dotnet restore ile yeniden indirilir",
                 komut=lambda: [dotnet, "nuget", "locals", "all", "--clear"] if dotnet else None),
        Onbellek("Dart/Flutter pub önbelleği", lambda: _var(y / "Pub" / "Cache") if WINDOWS else _var(EV / ".pub-cache"),
                 "projelerde sonra flutter pub get"),
        Onbellek("Unity önbelleği", lambda: _var(y / "Unity" / "cache") if WINDOWS else _var(c / "unity3d"),
                 "paket ve varlık önbelleği", UNITY),
        Onbellek("Godot gölgelendirici önbelleği",
                 lambda: _var(d / "Godot" / "shader_cache") if WINDOWS else _var(c / "godot"), "", GODOT),
    ]
    return liste + _ide_onbellekleri()


def onbellek_adaylari(surecler: set[str]) -> list[Aday]:
    sonuc = []
    for o in onbellekler():
        yollar = o.yollar()
        if not yollar:
            continue
        a = Aday("önbellek", o.ad, yollar, sum(boyut(p) for p in yollar), o.not_,
                 komut=o.komut() if o.komut else None)
        if a.boyut == 0:
            continue
        a.maliyet = "orta" if o.ad.startswith(("Gradle", "NuGet")) else "dusuk"
        a.zamanlar = _zamanlar(yollar)
        if acik := _acik_mi(surecler, o.surecler):
            a.engel = f"{acik} açık; kapatıp yeniden dene"
        sonuc.append(a)
    return sonuc


def docker_adayi() -> Aday | None:
    docker = shutil.which("docker")
    if not docker:
        return None
    try:
        r = subprocess.run([docker, "system", "df", "--format", "{{.Type}}\t{{.Reclaimable}}"],
                           capture_output=True, text=True, timeout=30,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return Aday("docker", "Docker", engel="Docker yanıt vermedi", boyut_metni="—")
    if r.returncode != 0:
        return Aday("docker", "Docker", engel="Docker çalışmıyor (Docker Desktop'ı aç)", boyut_metni="—")
    ozet = ", ".join(s.replace("\t", ": ") for s in r.stdout.split("\n") if s.strip())
    return Aday("docker", "Docker: durmuş konteyner, sahipsiz imaj, ağ, yapı önbelleği (birimler kalır)",
                not_=f"geri kazanılabilir: {ozet}", komut=[docker, "system", "prune", "-f"],
                boyut_metni="?")


# --- projeler ---------------------------------------------------------------------------

@dataclass
class Kural:
    tur: str
    isaret: Callable[[Path], bool]
    hedefler: tuple[str, ...]
    surecler: tuple[str, ...] = ()
    maliyet: str = "orta"


def _uzanti_var(d: Path, *uzantilar: str) -> bool:
    try:
        return any(p.suffix.lower() in uzantilar for p in d.iterdir() if p.is_file())
    except OSError:
        return False


KURALLAR = (
    Kural("Unity", lambda d: (d / "ProjectSettings" / "ProjectVersion.txt").is_file(),
          ("Library", "Temp", "obj", "Logs"), UNITY, "yuksek"),
    Kural("Godot", lambda d: (d / "project.godot").is_file(), (".godot",), GODOT),
    Kural("Rust", lambda d: (d / "Cargo.toml").is_file(), ("target",)),
    Kural("Python", lambda d: any((d / f).is_file() for f in ("pyproject.toml", "setup.py", "requirements.txt")) or _uzanti_var(d, ".py"),
          ("__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"), (), "dusuk"),
    Kural("Unreal", lambda d: _uzanti_var(d, ".uproject"), ("Intermediate", "DerivedDataCache"), (), "yuksek"),
    Kural("Node", lambda d: (d / "package.json").is_file(), ("node_modules", ".next", ".turbo", ".parcel-cache"), (), "yuksek"),
    Kural("Flutter/Dart", lambda d: (d / "pubspec.yaml").is_file(), ("build", ".dart_tool")),
    Kural("Gradle", lambda d: any((d / f).is_file() for f in (
        "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts")), (".gradle", "build"),
        ANDROID_STUDIO + JETBRAINS),
    Kural(".NET", lambda d: _uzanti_var(d, ".csproj", ".fsproj", ".vbproj"), ("bin", "obj")),
)
ATLA = {".git", ".hg", ".svn", "AppData", "$RECYCLE.BIN"}


def son_degisiklik(d: Path, haric: set[str]) -> float:
    """Projenin üst düzeyindeki (derleme klasörleri hariç) en yeni değişiklik zamanı."""
    en = 0.0
    try:
        for p in d.iterdir():
            if p.name in haric:
                continue
            try:
                en = max(en, p.stat().st_mtime)
            except OSError:
                pass
    except OSError:
        pass
    return en


def _zamanlar(yollar: list[Path]) -> dict[Path, float]:
    sonuc = {}
    for y in yollar:
        try:
            sonuc[y] = y.stat().st_mtime
        except OSError:
            pass
    return sonuc


def haric_ayari() -> list[str]:
    return [str(a) for a in ayar_oku().get("gelistirici", {}).get("haric") or []]


def _devir():
    yol = str(kardes_yolu("devir"))
    if yol not in sys.path:
        sys.path.append(yol)
    try:
        import devir
        return devir if hasattr(devir, "kayit_klasoru") else __import__("devir.devir", fromlist=["devir"])
    except ImportError:
        return None


def aktif_kartlar(kok: Path) -> dict[str, str]:
    """{klasör: kart} - projede son bir günde çalıştığını yazan asistanlar. Daha eski kart unutulmuş sayılır."""
    d = _devir()
    if not d:
        return {}
    sonuc = {}
    try:
        for ad, k in d.kartlar(d.kayit_klasoru(kok)).items():
            zaman = datetime.fromisoformat(str(k.get("zaman", "")).replace("Z", "+00:00"))
            if k.get("durum") == "aktif" and k.get("klasor") and time.time() - zaman.timestamp() < 86400:
                sonuc[d.yerel_klasor(k["klasor"])] = ad
    except (d.Hata, OSError, ValueError):
        pass  # git deposu değil ya da kart okunamadı
    return sonuc


def izlenen_var(yol: Path) -> bool:
    """Klasörde git'in izlediği dosya varsa bu bir çıktı değil, projenin parçasıdır."""
    try:
        r = subprocess.run(["git", "-C", str(yol.parent), "ls-files", "-z", "--", yol.name], capture_output=True, timeout=30,
                           stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return False
    return bool(r.stdout)


def koruma(yol: Path, surecler: set[str] | None = None) -> str:
    """Klasöre dokunmamak için neden; yoksa boş metin."""
    if izlenen_var(yol):
        return "git'in izlediği dosyalar var"
    aktif = aktif_kartlar(yol.parent)
    if aktif and aktif_klasorleri_koru([{"yol": str(yol)}], list(aktif))[1]:
        return f"{', '.join(sorted(set(aktif.values())))} bu projede çalışıyor"
    for k in KURALLAR:
        if surecler and yol.name in k.hedefler and k.isaret(yol.parent) and (acik := _acik_mi(surecler, k.surecler)):
            if k.tur != "Unity" or (yol.parent / "Temp" / "UnityLockfile").exists():
                return f"{acik} açık; projeyi kapatıp yeniden dene"
    return ""


def projeleri_tara(kokler: list[Path], derinlik: int = 4, surecler: set[str] | None = None,
                   dur: Callable[[], bool] = lambda: False, bulundu: Callable[[Aday], None] = lambda a: None) -> list[Aday]:
    surecler = surecler or set()
    haric = set(haric_ayari())
    sonuc: list[Aday] = []
    gorulen: set[str] = set()
    for kok in kokler:
        if not kok.is_dir():
            continue
        for klasor, altlar, _ in os.walk(kok):
            if dur():
                return sonuc
            d = Path(klasor)
            anahtar = os.path.normcase(str(d.resolve()))
            if anahtar in gorulen:
                altlar[:] = []
                continue
            gorulen.add(anahtar)
            hedef_adlari: set[str] = set()
            for k in KURALLAR:
                if not k.isaret(d):
                    continue
                # bir klasörü yalnızca ilk kural alır (Unity'deki .csproj, obj'yi .NET olarak yeniden saymasın)
                hedefler = [d / h for h in k.hedefler if h not in hedef_adlari | haric and (d / h).is_dir() and not (d / h).is_symlink()]
                if not hedefler:
                    continue
                hedef_adlari |= {h.name for h in hedefler}
                a = Aday("proje", f"{k.tur} · {d.name}: {', '.join(h.name for h in hedefler)}", hedefler,
                         sum(boyut(h) for h in hedefler), not_=str(d))
                a.son = son_degisiklik(d, set(k.hedefler))
                a.maliyet, a.zamanlar = k.maliyet, _zamanlar(hedefler)
                if a.boyut:
                    a.engel = next((n for h in hedefler if (n := koruma(h, surecler))), "")
                    sonuc.append(a)
                    bulundu(a)
            seviye = len(d.relative_to(kok).parts)
            altlar[:] = [] if seviye >= derinlik else sorted(
                a for a in altlar if a not in ATLA and a not in haric and a not in hedef_adlari and a != "node_modules")
    return sonuc


def tarama_kokleri(b: Baglam) -> list[Path]:
    kokler: list[Path] = []
    ayar = ayar_oku().get("gelistirici", {})
    belgeler = EV / "Documents"
    varsayilan = [belgeler / a for a in ("Unity Projects", "Godot Projects", "Unreal Projects", "GitHub", "GameDev")]
    for k in ayar.get("klasorler") or varsayilan:
        kokler.append(Path(os.path.expanduser(str(k))))
    if ek := b.secenek("kok"):
        kokler.append(Path(ek))
    try:  # pano'nun proje listesi
        pano = kardes_yolu("pano")
        if str(pano) not in sys.path:
            sys.path.insert(0, str(pano))
        import cekirdek as c
        kokler += [Path(p.yerel) for p in c.projeleri_oku() if p.yerel]
    except Exception:  # noqa: BLE001 - pano yoksa yalnızca klasörler
        pass
    return kokler


# --- toplama ve silme ----------------------------------------------------------------------

def adaylar(b: Baglam) -> list[Aday]:
    sadece = b.secenek("sadece")
    surecler = calisan_surecler()
    sonuc: list[Aday] = []
    if sadece in (None, "onbellek"):
        sonuc += sirala(onbellek_adaylari(surecler))
    if sadece in (None, "docker") and (d := docker_adayi()):
        sonuc.append(d)
    if sadece in (None, "proje"):
        projeler = projeleri_tara(tarama_kokleri(b), surecler=surecler)
        if gun := int(b.secenek("gun", "0")):
            sinir = time.time() - gun * 86400
            projeler = [p for p in projeler if p.son < sinir]
        sonuc += sirala(projeler)
    return sonuc


def sirala(liste: list[Aday]) -> list[Aday]:
    """Önce yeniden oluşması kolay olanlar, aynı kolaylıkta büyükten küçüğe."""
    return [s["aday"] for s in maliyet_sirala([{"aday": a, "boyut": a.boyut, "maliyet": a.maliyet} for a in liste])]


def _salt_okunuru_ac(islev, yol, _hata):
    os.chmod(yol, stat.S_IWRITE)
    islev(yol)


def sil(yol: Path) -> None:
    if yol.is_dir() and not yol.is_symlink():
        if sys.version_info >= (3, 12):
            shutil.rmtree(yol, onexc=_salt_okunuru_ac)
        else:
            shutil.rmtree(yol, onerror=_salt_okunuru_ac)
    else:
        yol.unlink(missing_ok=True)


def uygula(a: Aday, cope: bool = False) -> str:
    for y, zaman in a.zamanlar.items():
        if a.grup == "proje" and y.exists() and (neden := aday_dogrula(y, zaman, 0)["neden"]):
            raise RuntimeError(f"{y.name}: {neden.lower()}; yeniden tara")
    if cope and a.grup == "proje":
        for y in a.yollar:
            if y.exists():
                geri_donusume_tasi(y)
        return f"{a.ad}: çöpe taşındı ({insan(a.boyut)}; yer, çöp boşaltılınca açılır: bakim sistem cop)"
    if a.komut:
        r = subprocess.run(a.komut, capture_output=True, text=True, timeout=1800,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip()[:300] or f"çıkış kodu {r.returncode}")
        son = (r.stdout.strip().splitlines() or [""])[-1]
        if a.yollar:
            return f"{a.ad}: {_acilan(a)}"
        return f"{a.ad}: tamam" + (f" ({son})" if son else "")
    for y in a.yollar:
        sil(y)
        a.zamanlar.pop(y, None)
    return f"{a.ad}: {_acilan(a)}"


def _acilan(a: Aday) -> str:
    """Gerçekten açılan yer; tahminden belirgin farklıysa ikisi birlikte."""
    k = alan_karsilastir(a.boyut, a.boyut - sum(boyut(y) for y in a.yollar if y.exists()))
    a.acilan = k["gercek"]
    return f"{insan(k['gercek'])} açıldı" + (f" (beklenen {insan(k['tahmini'])}, %{k['oran']:.0f})" if abs(k["oran"] - 100) >= 1 else "")


def _yas(son: float) -> str:
    if not son:
        return ""
    gun = int((time.time() - son) // 86400)
    return "bugün" if gun == 0 else f"{gun} gün önce"


def durum(b: Baglam) -> int:
    hepsi = adaylar(b)
    for grup in ("önbellek", "docker", "proje"):
        g = [a for a in hepsi if a.grup == grup]
        if not g:
            continue
        b.baslik(f"{grup} · toplam {gb(sum(a.boyut for a in g))}" if grup != "docker" else grup)
        for a in g[:12]:
            ek = f"  [{_yas(a.son)}]" if a.son else ""
            print(f"{a.etiket}{ek}" + (f"  (atlanır: {a.engel})" if a.engel else ""))
        if len(g) > 12:
            print(f"  … ve {len(g) - 12} tane daha")
    if not hepsi:
        print("Temizlenecek geliştirici önbelleği ya da derleme klasörü yok.")
    return 0


def temizle(b: Baglam) -> int:
    hepsi = adaylar(b)
    for a in hepsi:
        if a.engel:
            print(f"  atlanacak  {a.ad}  ({a.engel})")
    uygun = [a for a in hepsi if not a.engel]
    if not uygun:
        print("Temizlenecek bir şey yok.")
        return 0
    cope = "--cope" in b.args
    print("Bunlar yeniden indirilir ya da derlenir; " + (
        "proje klasörleri çöpe taşınır, önbellekler doğrudan silinir." if cope else "çöpe taşınmaz, doğrudan silinir."))
    etiketler = [a.etiket + (f"  [{_yas(a.son)}]" if a.son else "") for a in uygun]
    secilen = b.sec(etiketler, "Hangileri temizlensin?")

    def dene(s: dict) -> bool:
        try:
            print(uygula(s["aday"], cope))
            return True
        except Exception as e:  # noqa: BLE001
            print(f"{s['aday'].ad}: yapılamadı: {e}", file=sys.stderr)
            return False

    sonuclar = [{"aday": uygun[n], "basarili": False} for n in secilen]
    for s in sonuclar:
        s["basarili"] = dene(s)
    kalan = sum(not s["basarili"] for s in sonuclar)
    if kalan and b.onay(f"{kalan} temizlik yapılamadı. Yalnızca onlar yeniden denensin mi?"):
        sonuclar = basarisizlari_yeniden_dene(sonuclar, dene)
    hata = any(not s["basarili"] for s in sonuclar)
    if secilen:
        print(f"Toplam {insan(sum(s['aday'].acilan for s in sonuclar))} açıldı.")
        if any(a.grup == "docker" for a in (uygun[n] for n in secilen)) and WINDOWS:
            print("Docker'ın sanal diski kendiliğinden küçülmez: bakim wsl-kucult")
    return 1 if hata else 0


ARAC = Arac(
    ad="gelistirici",
    baslik="Geliştirici önbellekleri",
    aciklama="pip/npm/Gradle/NuGet/IDE önbellekleri, Docker, proje derleme klasörleri "
             "(--gun N, --sadece onbellek|docker|proje, --kok KLASÖR, --cope)",
    eylemler=[
        Eylem("durum", "önbellek ve derleme klasörlerinin boyutları", durum, yazar=False),
        Eylem("temizle", "seç ve sil (yeniden oluşurlar)", temizle),
    ],
    sira=25,
)
