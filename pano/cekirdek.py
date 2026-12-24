"""
pano çekirdeği: proje listesi, yol çevirme, git çıktısı ayrıştırma ve proje özetleri.

Yalnızca Python standart kütüphanesi kullanır (arayüz ayrı modülde, Textual ile). Hiçbir yazan git
komutu çalıştırmaz; yazan işler lazygit'te yapılır.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

BURASI = Path(__file__).resolve().parent
POSIX = os.name != "nt"


def _wsl_mi() -> bool:
    try:
        return POSIX and "microsoft" in Path("/proc/version").read_text().lower()
    except OSError:
        return False


WSL = _wsl_mi()
EN_FAZLA_ONIZLEME = 400  # izlenmeyen dosya için gösterilen satır


class Hata(Exception):
    pass


# --- devir'i yeniden kullan ---------------------------------------------------

def _devir_yukle():
    """Kardeş klasördeki devir.py (depoda ve kurulumda aynı düzen: <kök>/devir/devir.py)."""
    yol = BURASI.parent / "devir" / "devir.py"
    spec = importlib.util.spec_from_file_location("devir_arac", yol)
    if spec is None or not yol.exists():
        raise ImportError(f"devir.py bulunamadı: {yol}")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


devir = _devir_yukle()
wsl_yolu = devir.wsl_yolu


# --- yollar ------------------------------------------------------------------

def windows_yolu(yol: str) -> str | None:
    """'/mnt/c/a/b' -> 'C:/a/b'. WSL sürücü yolu değilse None."""
    m = re.match(r"^/mnt/([A-Za-z])(?:/(.*))?$", yol.strip())
    if not m:
        return None
    return f"{m.group(1).upper()}:/" + (m.group(2) or "")


def uzun_yol(yol: str) -> str:
    """Windows'un kısa adlarını (RUNNER~1) açar; git hep uzun adı yazar. Olmayan klasörde var olan üst kısmı açar."""
    if POSIX or not re.search(r"~\d", yol):
        return yol
    import ctypes
    p, kalan = Path(yol), []
    while p != p.parent:
        tampon = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.kernel32.GetLongPathNameW(str(p), tampon, len(tampon)):
            return str(Path(tampon.value, *reversed(kalan)))
        kalan.append(p.name)
        p = p.parent
    return yol


def saklama_yolu(yol: str) -> str:
    """Ayar dosyasındaki ortak biçim: Windows sürücüleri 'C:/a/b', Linux yolları olduğu gibi."""
    yol = yol.strip()
    if w := windows_yolu(yol):
        yol = w
    m = re.match(r"^([A-Za-z]):[\\/]*(.*)$", yol)
    if m:
        if (uzun := uzun_yol(yol)) != yol:
            return saklama_yolu(uzun) if not re.search(r"~\d", uzun) else uzun.replace("\\", "/")
        govde = m.group(2).replace("\\", "/").rstrip("/")
        return f"{m.group(1).upper()}:/{govde}"
    return yol.rstrip("/") or "/"


def yerel_yol(saklanan: str, posix: bool = POSIX) -> str | None:
    """Ortak biçimi bu ortamda açılabilir yola çevirir; erişilemiyorsa (Windows'tan Linux yolu) None."""
    s = saklama_yolu(saklanan)
    if re.match(r"^[A-Z]:/", s):
        return wsl_yolu(s) if posix else s
    return s if posix else None


def ayni_yol(a: str, b: str) -> bool:
    sa, sb = saklama_yolu(a), saklama_yolu(b)
    if re.match(r"^[A-Z]:/", sa):  # Windows yolları büyük/küçük harfe duyarsız
        return sa.lower() == sb.lower()
    return sa == sb


# --- ayar (proje listesi) ----------------------------------------------------

def ayar_dosyasi() -> Path:
    """PANO_AYAR > ~/.config/pano/projeler.json. WSL kurulumu PANO_AYAR'ı Windows'takine yönlendirir."""
    if ozel := os.environ.get("PANO_AYAR"):
        return Path(ozel)
    return Path.home() / ".config" / "pano" / "projeler.json"


@dataclass
class Proje:
    ad: str
    yol: str  # saklama biçimi
    arsiv: bool = False

    @property
    def yerel(self) -> str | None:
        return yerel_yol(self.yol)


def projeleri_oku(dosya: Path | None = None, arsivli: bool = False) -> list[Proje]:
    dosya = dosya or ayar_dosyasi()
    try:
        veri = json.loads(dosya.read_text("utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, json.JSONDecodeError) as e:
        raise Hata(f"ayar dosyası okunamadı: {dosya} ({e})") from e
    sonuc = []
    for p in veri.get("projeler", []):
        if isinstance(p, dict) and p.get("yol"):
            arsiv = bool(p.get("arsiv", False))
            if arsiv and not arsivli:
                continue
            sonuc.append(Proje(ad=str(p.get("ad") or Path(saklama_yolu(p["yol"])).name),
                               yol=saklama_yolu(p["yol"]), arsiv=arsiv))
    return sonuc


def projeleri_yaz(projeler: list[Proje], dosya: Path | None = None) -> None:
    dosya = dosya or ayar_dosyasi()
    veri = {"surum": 1, "projeler": [
        {"ad": p.ad, "yol": saklama_yolu(p.yol), **({"arsiv": True} if p.arsiv else {})}
        for p in projeler
    ]}
    dosya.parent.mkdir(parents=True, exist_ok=True)
    fd, gecici = tempfile.mkstemp(dir=dosya.parent, prefix=".yaz-")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(veri, ensure_ascii=False, indent=2) + "\n")
    os.replace(gecici, dosya)


def proje_arsivle(yol: str | Path, arsiv: bool = True, dosya: Path | None = None) -> Proje:
    """Projeyi silmeden listeden arşivler veya arşivden geri alır (Y44)."""
    hedef = saklama_yolu(str(yol))
    projeler = projeleri_oku(dosya, arsivli=True)
    bulunan = None
    for p in projeler:
        if p.ad == str(yol) or ayni_yol(p.yol, hedef):
            p.arsiv = bool(arsiv)
            bulunan = p
            break
    if not bulunan:
        raise Hata(f"Kayıtlı proje bulunamadı: {yol}")
    projeleri_yaz(projeler, dosya)
    return bulunan


def calisan_sohbetler(kok: str | Path, sohbet_db: Path | None = None) -> list[dict]:
    """Dal değiştirmeden önce klasörde çalışan sohbetleri ve aktif kartları bildirir (Y47)."""
    hedef = str(Path(kok).resolve())
    bulunan = []
    try:
        for ad, k in devir.kartlar(devir.kayit_klasoru(Path(kok))).items():
            if k.get("durum") == "aktif" and k.get("klasor") and ayni_yol(devir.yerel_klasor(k["klasor"]), hedef):
                bulunan.append({"kaynak": "devir", "ajan": ad, "gorev": k.get("gorev", "")})
    except Exception:
        pass
    db_yolu = sohbet_db or (Path.home() / ".config" / "araclar" / "sohbetler.sqlite3")
    if db_yolu.is_file():
        import sqlite3
        try:
            with closing(sqlite3.connect(db_yolu, timeout=1)) as db:
                db.row_factory = sqlite3.Row
                # Yarıda kapanan pencerenin satırı da 'çalışıyor' kalır; pencere açılınca düzeltir.
                for r in db.execute(
                    "SELECT s.id, s.yol, s.baslik, t.ajan FROM sohbet s JOIN tur t ON t.sohbet=s.id WHERE t.durum='çalışıyor'"
                ):
                    if ayni_yol(r["yol"], hedef):
                        bulunan.append({"kaynak": "sohbet", "no": r["id"], "ajan": r["ajan"], "gorev": r["baslik"]})
        except sqlite3.Error:
            pass
    return bulunan


def proje_profili(kok: str | Path) -> dict:
    """Projenin dilini, giriş noktalarını, test ve derleme komutlarını çıkarır (C61 · C62)."""
    p = Path(kok)
    diller, giris, testler, derlemeler = [], [], [], []
    if (p / "package.json").is_file():
        diller.append("JavaScript/TypeScript")
        try:
            pkg = json.loads((p / "package.json").read_text("utf-8"))
            if pkg.get("main"):
                giris.append(str(pkg["main"]))
            scripts = pkg.get("scripts") or {}
            if "test" in scripts:
                testler.append("npm test")
            if "build" in scripts:
                derlemeler.append("npm run build")
        except (OSError, json.JSONDecodeError):
            pass
    if (p / "pyproject.toml").is_file() or (p / "requirements.txt").is_file() or any(p.glob("*.py")):
        diller.append("Python")
        for aday in ("main.py", "app.py", "manage.py", "araclar.py"):
            if (p / aday).is_file():
                giris.append(aday)
        if any(p.glob("test_*.py")) or (p / "tests").is_dir():
            testler.append("python -m unittest")
    if (p / "Cargo.toml").is_file():
        diller.append("Rust")
        if (p / "src/main.rs").is_file():
            giris.append("src/main.rs")
        testler.append("cargo test")
        derlemeler.append("cargo build")
    if (p / "go.mod").is_file():
        diller.append("Go")
        if (p / "main.go").is_file():
            giris.append("main.go")
        testler.append("go test ./...")
        derlemeler.append("go build ./...")
    if (p / "Makefile").is_file():
        derlemeler.append("make")
    return {
        "diller": sorted(set(diller)),
        "giris_noktalari": sorted(set(giris)),
        "test_komutlari": sorted(set(testler)),
        "derleme_komutlari": sorted(set(derlemeler)),
    }


class DepoDegil(Hata):
    """Klasör (ve üstleri) git deposu değil; `depo_yap` ile depo yapılabilir."""

    def __init__(self, yol: str) -> None:
        self.yol = yol
        super().__init__(f"{yol} bir git deposu değil")


def depo_yap(yol: str, dal: str = "main") -> str:
    """Klasörü boş bir git deposu yapar (`git init -b main`); dosyalara dokunmaz, commit atmaz.
    Ev klasörü ve sürücü kökü reddedilir (bütün ev klasörünü depo yapmamak için)."""
    kok = Path(yerel_yol(yol) or yol).resolve()
    if not kok.is_dir():
        raise Hata(f"klasör yok: {yol}")
    if kok == Path.home().resolve() or kok == Path(kok.anchor) or str(kok) in ("/mnt/c", "/home"):
        raise Hata(f"{kok}: ev klasörü ya da sürücü kökü depo yapılmaz; proje klasörünü ver")
    if (kok / ".git").exists():
        raise Hata(f"{kok}: zaten .git var")
    r = subprocess.run(["git", "-C", str(kok), "init", "-q", "-b", dal], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise Hata(f"git init: {r.stderr.decode('utf-8', 'replace').strip() or 'başarısız'}")
    return str(kok)


def ana_klasor(yol: str) -> str:
    """Depo içindeki herhangi bir klasörden (worktree dahil) ana çalışma klasörünü bulur."""
    kok = Path(yol)
    if not kok.is_dir():
        raise Hata(f"klasör yok: {yol}")
    try:
        ortak, ust = git(kok, "rev-parse", "--path-format=absolute", "--git-common-dir", "--show-toplevel").splitlines()
    except Hata as e:
        if "not a git repository" in str(e):
            raise DepoDegil(yol) from e
        raise Hata(f"{yol} okunamadı ({e})") from e
    ortak_yerel = yerel_yol(ortak) or ortak
    if Path(ortak_yerel).name == ".git":
        return str(Path(ortak_yerel).parent)
    return yerel_yol(ust) or ust  # çıplak/alışılmadık düzen: en azından bulunduğu worktree


def proje_ekle(yol: str, ad: str | None = None, dosya: Path | None = None) -> Proje:
    yerel = yerel_yol(yol) or yol
    kok = saklama_yolu(ana_klasor(yerel))
    projeler = projeleri_oku(dosya, arsivli=True)
    for p in projeler:
        if ayni_yol(p.yol, kok):
            if p.arsiv:  # arşivdeki projeyi yeniden eklemek onu geri getirir
                return proje_arsivle(p.yol, arsiv=False, dosya=dosya)
            raise Hata(f"zaten kayıtlı: {p.ad} ({p.yol})")
    ad = ad or Path(kok).name
    if any(p.ad == ad for p in projeler):
        raise Hata(f"bu adda proje var: {ad} (--ad ile başka ad ver)")
    yeni = Proje(ad=ad, yol=kok)
    projeleri_yaz([*projeler, yeni], dosya)
    return yeni


def proje_cikar(ad_veya_yol: str, dosya: Path | None = None) -> Proje:
    projeler = projeleri_oku(dosya, arsivli=True)
    for p in projeler:
        if p.ad == ad_veya_yol or ayni_yol(p.yol, ad_veya_yol):
            projeleri_yaz([q for q in projeler if q is not p], dosya)
            return p
    raise Hata(f"kayıtlı değil: {ad_veya_yol}")


# --- git ---------------------------------------------------------------------

def git_ortami(kok: Path) -> dict[str, str]:
    return devir.git_ortami(kok)


def git(kok: Path | str, *args: str, hata_yok: bool = False) -> str:
    """Salt okunur git çağrısı. Çıktı olduğu gibi döner (porcelain baştaki boşluğu korunur)."""
    kok = Path(kok)
    ek = git_ortami(kok)
    ortam = {**os.environ, **ek, "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"}
    on = ["git", "-C", str(kok)]
    if POSIX and str(kok).startswith("/mnt/"):
        # Windows'un açtığı checkout CRLF içerir; Windows git gibi karşılaştır ki her dosya değişmiş görünmesin.
        on += ["-c", "core.autocrlf=input"]
    try:
        r = subprocess.run([*on, *args], capture_output=True, env=ortam,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError as e:
        raise Hata("git bulunamadı") from e
    cikti = r.stdout.decode("utf-8", errors="replace")
    if r.returncode != 0 and not hata_yok:
        raise Hata(f"git {' '.join(args)}: {r.stderr.decode('utf-8', 'replace').strip() or 'başarısız'}")
    return cikti


# --- ayrıştırıcılar (saf) ----------------------------------------------------

@dataclass
class Durum:
    dal: str = ""  # "" = ayrık HEAD
    oid: str = ""
    upstream: str = ""
    onde: int | None = None
    geride: int | None = None
    dosyalar: list[tuple[str, str]] = field(default_factory=list)  # (kod, yol)

    @property
    def degisen(self) -> int:
        return len(self.dosyalar)

    @property
    def cakisma(self) -> int:
        return sum(1 for k, _ in self.dosyalar if k == "UU" or "U" in k)


def durum_ayristir(metin: str) -> Durum:
    """`git status --porcelain=v2 --branch -z` çıktısı."""
    d = Durum()
    parcalar = metin.split("\0")
    i = 0
    while i < len(parcalar):
        s = parcalar[i]
        i += 1
        if not s:
            continue
        if s.startswith("# branch.oid "):
            oid = s.split(" ", 2)[2]
            d.oid = "" if oid == "(initial)" else oid
        elif s.startswith("# branch.head "):
            bas = s.split(" ", 2)[2]
            d.dal = "" if bas == "(detached)" else bas
        elif s.startswith("# branch.upstream "):
            d.upstream = s.split(" ", 2)[2]
        elif s.startswith("# branch.ab "):
            m = re.match(r"# branch\.ab \+(\d+) -(\d+)", s)
            if m:
                d.onde, d.geride = int(m.group(1)), int(m.group(2))
        elif s.startswith("1 "):
            alan = s.split(" ", 8)
            d.dosyalar.append((alan[1], alan[8]))
        elif s.startswith("2 "):
            alan = s.split(" ", 9)
            d.dosyalar.append((alan[1], alan[9]))
            i += 1  # ardından eski ad gelir
        elif s.startswith("u "):
            alan = s.split(" ", 10)
            d.dosyalar.append((alan[1], alan[10]))
        elif s.startswith("? "):
            d.dosyalar.append(("??", s[2:]))
    return d


@dataclass
class Worktree:
    yol: str
    head: str = ""
    dal: str = ""
    ayrik: bool = False
    ciplak: bool = False
    kilitli: bool = False
    budanabilir: bool = False
    durum: Durum | None = None
    hata: str = ""
    ham_yol: str = ""  # git'in yazdığı biçim (öteki ortamın yolu olabilir)
    ana_onde: int | None = None  # ana dala göre
    ana_geride: int | None = None
    ana_birlesti: bool = False
    son_zaman: str = ""  # en son değişiklik (değişen dosya ya da commit), ISO

    @property
    def erisilebilir(self) -> bool:
        return Path(self.yol).is_dir()

    @property
    def yerli(self) -> bool:
        """Bu ortamın git'i mi açmış? Öteki ortamın worktree'si (WSL'de 'C:/..', Windows'ta '/mnt/..')
        buradan silinmez: git yolu çözemez."""
        if not self.ham_yol:
            return True
        if POSIX:
            return not re.match(r"^[A-Za-z]:[\\/]", self.ham_yol)
        return not self.ham_yol.startswith("/")


def worktree_ayristir(metin: str, posix: bool = POSIX) -> list[Worktree]:
    """`git worktree list --porcelain`. Yollar bu ortama çevrilir (Windows git 'C:/..' yazar)."""
    sonuc: list[Worktree] = []
    for blok in re.split(r"\n\s*\n", metin.strip()):
        w: Worktree | None = None
        for satir in blok.splitlines():
            anahtar, _, deger = satir.partition(" ")
            if anahtar == "worktree":
                w = Worktree(yol=yerel_yol(deger, posix) or deger, ham_yol=deger)
            elif w is None:
                continue
            elif anahtar == "HEAD":
                w.head = deger
            elif anahtar == "branch":
                w.dal = deger.removeprefix("refs/heads/")
            elif anahtar == "detached":
                w.ayrik = True
            elif anahtar == "bare":
                w.ciplak = True
            elif anahtar == "locked":
                w.kilitli = True
            elif anahtar == "prunable":
                w.budanabilir = True
        if w:
            sonuc.append(w)
    return sonuc


@dataclass
class Dal:
    ad: str
    oid: str = ""
    tarih: str = ""  # ISO
    konu: str = ""
    upstream: str = ""
    onde: int | None = None   # ana dala göre
    geride: int | None = None
    birlesti: bool = False
    gecerli: bool = False


DAL_BICIMI = "%(refname:short)%00%(objectname:short)%00%(committerdate:iso-strict)%00%(upstream:short)%00%(HEAD)%00%(subject)"


def dallar_ayristir(metin: str) -> list[Dal]:
    sonuc = []
    for satir in metin.splitlines():
        alan = satir.split("\0")
        if len(alan) < 6:
            continue
        sonuc.append(Dal(ad=alan[0], oid=alan[1], tarih=alan[2], upstream=alan[3], gecerli=alan[4] == "*", konu=alan[5]))
    return sonuc


def onde_geride_ayristir(metin: str) -> tuple[int, int]:
    """`git rev-list --left-right --count A...B` -> (A'da olup B'de olmayan, B'de olup A'da olmayan)."""
    a, b = metin.split()
    return int(a), int(b)


@dataclass
class Commit:
    oid: str
    konu: str
    yazar: str
    goreli: str
    tarih: str


def son_commit_ayristir(metin: str) -> Commit | None:
    alan = metin.rstrip("\n").split("\0")
    if len(alan) < 5 or not alan[0]:
        return None
    return Commit(*alan[:5])


# --- veri toplama ------------------------------------------------------------

def durum_oku(kok: str | Path) -> Durum:
    return durum_ayristir(git(kok, "status", "--porcelain=v2", "--branch", "-z", "--untracked-files=all"))


def son_commit(kok: str | Path, ref: str = "HEAD") -> Commit | None:
    return son_commit_ayristir(git(kok, "log", "-1", "--format=%h%x00%s%x00%an%x00%cr%x00%cI", ref, "--", hata_yok=True))


def worktreeler(kok: str | Path) -> list[Worktree]:
    liste = worktree_ayristir(git(kok, "worktree", "list", "--porcelain"))
    for w in liste:
        if w.budanabilir and w.erisilebilir:
            w.budanabilir = False  # öteki ortamın yolu yüzünden "bulunamadı" sanıldı; klasör yerinde
    return liste


def ana_dal(kok: str | Path) -> str:
    """origin/HEAD > main > master > geçerli dal."""
    uzak = git(kok, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD", hata_yok=True).strip()
    if uzak.startswith("origin/"):
        ad = uzak.removeprefix("origin/")
        if git(kok, "rev-parse", "--verify", "--quiet", f"refs/heads/{ad}", hata_yok=True).strip():
            return ad
    for ad in ("main", "master"):
        if git(kok, "rev-parse", "--verify", "--quiet", f"refs/heads/{ad}", hata_yok=True).strip():
            return ad
    return git(kok, "branch", "--show-current", hata_yok=True).strip()


def onde_geride(kok: str | Path, dal: str, ana: str) -> tuple[int, int] | None:
    cikti = git(kok, "rev-list", "--left-right", "--count", f"refs/heads/{dal}...refs/heads/{ana}", hata_yok=True)
    try:
        return onde_geride_ayristir(cikti)
    except ValueError:
        return None


def dallar(kok: str | Path, ana: str | None = None) -> list[Dal]:
    ana = ana or ana_dal(kok)
    liste = dallar_ayristir(git(kok, "for-each-ref", "--sort=-committerdate", f"--format={DAL_BICIMI}", "refs/heads"))
    birlesmis = set()
    if ana:
        birlesmis = set(git(kok, "branch", "--format=%(refname:short)", "--merged", f"refs/heads/{ana}", hata_yok=True).split())
    for d in liste:
        if ana and d.ad != ana:
            if og := onde_geride(kok, d.ad, ana):
                d.onde, d.geride = og
            d.birlesti = d.ad in birlesmis
    return liste


def fark(kok: str | Path, yol: str, kod: str) -> str:
    """Değişen bir dosyanın fark önizlemesi (yalnızca okur)."""
    if kod == "??":
        dosya = Path(kok) / yol
        if dosya.is_dir():
            return f"(izlenmeyen klasör) {yol}"
        try:
            with open(dosya, "rb") as f:
                ham = f.read(200_000)
        except OSError as e:
            return f"(okunamadı: {e})"
        if b"\0" in ham[:8000]:
            return f"(izlenmeyen ikili dosya, {dosya.stat().st_size} bayt)"
        satirlar = ham.decode("utf-8", "replace").splitlines()
        govde = "\n".join("+" + s for s in satirlar[:EN_FAZLA_ONIZLEME])
        ek = f"\n… ({len(satirlar) - EN_FAZLA_ONIZLEME} satır daha)" if len(satirlar) > EN_FAZLA_ONIZLEME else ""
        return f"(yeni, izlenmeyen dosya) {yol}\n{govde}{ek}"
    if git(kok, "rev-parse", "--verify", "--quiet", "HEAD", hata_yok=True).strip():
        metin = git(kok, "diff", "--no-color", "--no-ext-diff", "HEAD", "--", yol, hata_yok=True)
    else:
        metin = git(kok, "diff", "--no-color", "--no-ext-diff", "--cached", "--", yol, hata_yok=True)
    return metin or "(metin farkı yok: yalnızca kip/izin değişmiş olabilir)"


# --- devir kayıtları ---------------------------------------------------------

@dataclass
class DevirOzeti:
    kartlar: dict[str, dict] = field(default_factory=dict)
    okunmamis: dict[str, int] = field(default_factory=dict)
    uyarilar: list[str] = field(default_factory=list)
    mesajlar: list[dict] = field(default_factory=list)  # son mesajlar; "yeni": okumamış alıcılar

    @property
    def toplam_okunmamis(self) -> int:
        return sum(self.okunmamis.values())


def okunmamis_say(mesajlar: list[dict], okundu: dict[str, int], ajanlar: set[str]) -> dict[str, int]:
    sonuc = {}
    for ajan in sorted(ajanlar):
        bas = okundu.get(ajan, 0)
        sonuc[ajan] = sum(1 for m in mesajlar[bas:] if m.get("kime") in (ajan, "hepsi") and m.get("kimden") != ajan)
    return sonuc


def mesajlari_isaretle(mesajlar: list[dict], okundu: dict[str, int], ajanlar: set[str], son: int = 20) -> list[dict]:
    """Son `son` mesaj; her birine onu henüz okumamış alıcıların listesi ("yeni") eklenir."""
    sonuc = []
    bas = max(0, len(mesajlar) - son)
    for i, m in enumerate(mesajlar[bas:], start=bas):
        alicilar = ajanlar - {m.get("kimden")} if m.get("kime") == "hepsi" else {m.get("kime")}
        yeni = sorted(a for a in alicilar if a and i >= okundu.get(a, 0))
        sonuc.append({**m, "yeni": yeni})
    return sonuc


def devir_oku(kok: str | Path) -> DevirOzeti:
    ortak = git(kok, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    kayit = Path(yerel_yol(ortak) or ortak) / "devir"
    if not kayit.is_dir():
        return DevirOzeti()
    kartlar = devir.kartlar(kayit)
    mesajlar = devir.mesajlar(kayit)
    okundu = {}
    for dosya in (kayit / "okundu").glob("*.txt") if (kayit / "okundu").is_dir() else []:
        try:
            okundu[dosya.stem] = int(dosya.read_text("utf-8").strip())
        except (OSError, ValueError):
            pass
    ajanlar = set(kartlar) | set(okundu) | {m.get("kime") for m in mesajlar if m.get("kime") not in (None, "hepsi")}
    uyarilar = [u for ad, k in kartlar.items() for u in devir.cakismalar(ad, k, kartlar)]
    return DevirOzeti(kartlar=kartlar, okunmamis=okunmamis_say(mesajlar, okundu, ajanlar), uyarilar=uyarilar,
                      mesajlar=mesajlari_isaretle(mesajlar, okundu, ajanlar))


# --- devir'in projeye kurulumu ---------------------------------------------

DEVIR_PARCALARI = ("tools/devir/devir.py", ".claude/skills/devir/SKILL.md", ".agents/skills/devir/SKILL.md",
                   "CLAUDE.md", "AGENTS.md", *devir.PROJE_BELGELERI)


def devir_eksikleri(kok: str | Path, yerel: bool | None = None) -> list[str]:
    """Projede eksik devir parçaları. yerel=True: yalnızca bu bilgisayar kurulumuna göre (.git/info/exclude
    dahil); False: paylaşılan (commit'lenecek) kuruluma göre; None: ikisinden biri tamsa eksik yok,
    değilse yerel kurulumun eksikleri."""
    if yerel is None:
        # paylaşılan kurulum ancak commit'lendiyse tamam sayılır; yoksa dosyalar push'lanmaya açık durur
        if not devir_eksikleri(kok, False) and devir.izleniyor(Path(kok), "tools/devir/devir.py"):
            return []
        return devir_eksikleri(kok, True)
    if yerel:
        try:
            return devir.yerel_eksikler(Path(kok))
        except devir.Hata as e:
            raise Hata(str(e)) from e
    eksik = []
    for parca in DEVIR_PARCALARI:
        dosya = Path(kok) / parca
        if parca.endswith(("CLAUDE.md", "AGENTS.md")) and "/" not in parca:
            if not devir.blok_var(Path(kok), parca):
                eksik.append(parca)
        elif not dosya.is_file():
            eksik.append(parca)
    return eksik


def devir_kur(kok: str | Path, yerel: bool = True) -> str:
    """devir'i projeye kurar: tools/devir/, iki skill, CLAUDE.md ve AGENTS.md bloğu. Var olan içerik korunur;
    yeniden kurulumda blok güncellenir, çoğalmaz.
    yerel=True (varsayılan): yalnızca bu bilgisayar; dosyalar .git/info/exclude ile git dışı kalır, push'lanmaz,
    paylaşılan CLAUDE.md/AGENTS.md'ye dokunulmaz. yerel=False: dosyalar commit'lenmek üzere yazılır."""
    import contextlib
    import io
    cikti = io.StringIO()
    with contextlib.redirect_stdout(cikti):
        try:
            devir.komut_kur(Path(kok), yerel)
        except devir.Hata as e:
            raise Hata(str(e)) from e
    if yerel:
        return cikti.getvalue().strip()
    return "devir kuruldu: " + ", ".join(DEVIR_PARCALARI) + " (commit'lemeyi unutma)"


# --- proje özeti -------------------------------------------------------------

@dataclass
class ProjeOzeti:
    proje: Proje
    hata: str = ""
    durum: Durum | None = None
    son: Commit | None = None
    ana: str = ""  # ana dal
    worktreeler: list[Worktree] = field(default_factory=list)
    devir: DevirOzeti = field(default_factory=DevirOzeti)
    devir_eksik: list[str] = field(default_factory=list)  # projede kurulu olmayan devir parçaları

    def ana_worktree(self) -> Worktree | None:
        kok = self.proje.yerel or ""
        return next((w for w in self.worktreeler if ayni_yol(w.yol, kok)), None)


def iso_simdi_degil(zaman: float) -> str:
    return datetime.fromtimestamp(zaman, timezone.utc).isoformat(timespec="seconds")


def son_degisiklik(w: Worktree, en_fazla: int = 300) -> str:
    """Değişen dosyaların en yenisinin zamanı; temizse HEAD commit'inin zamanı."""
    enyeni = 0.0
    for _, yol in (w.durum.dosyalar if w.durum else [])[:en_fazla]:
        try:
            enyeni = max(enyeni, (Path(w.yol) / yol).stat().st_mtime)
        except OSError:
            pass
    if enyeni:
        return iso_simdi_degil(enyeni)
    return git(w.yol, "log", "-1", "--format=%cI", hata_yok=True).strip()


def proje_ozeti(proje: Proje) -> ProjeOzeti:
    oz = ProjeOzeti(proje=proje)
    yerel = proje.yerel
    if yerel is None:
        oz.hata = "bu ortamdan erişilemez (Linux yolu)"
        return oz
    if not Path(yerel).is_dir():
        oz.hata = f"klasör yok: {yerel}"
        return oz
    try:
        oz.durum = durum_oku(yerel)
        oz.son = son_commit(yerel)
        oz.ana = ana_dal(yerel)
        birlesmis = set()
        if oz.ana:
            birlesmis = set(git(yerel, "branch", "--format=%(refname:short)", "--merged", f"refs/heads/{oz.ana}",
                                hata_yok=True).split())
        oz.worktreeler = worktreeler(yerel)

        def doldur(w):
            if w.ciplak:
                return
            if w.dal and oz.ana and w.dal != oz.ana:
                if og := onde_geride(yerel, w.dal, oz.ana):
                    w.ana_onde, w.ana_geride = og
                w.ana_birlesti = w.dal in birlesmis
            if not w.erisilebilir:
                w.hata = "klasör yok (budanabilir)"
                return
            try:
                w.durum = oz.durum if ayni_yol(w.yol, yerel) else durum_oku(w.yol)
                w.son_zaman = son_degisiklik(w)
            except Hata as e:
                w.hata = str(e)

        # Her kopya için 3 git süreci var; kopyalar birbirini beklemesin.
        with ThreadPoolExecutor(min(8, len(oz.worktreeler) or 1)) as havuz:
            list(havuz.map(doldur, oz.worktreeler))
        oz.devir = devir_oku(yerel)
        oz.devir_eksik = devir_eksikleri(yerel)
    except Hata as e:
        oz.hata = str(e)
    return oz


# --- okunur gösterim ---------------------------------------------------------

def kisa_ad(wt_yol: str, proje_yol: str) -> str:
    """'.../.claude/worktrees/upbeat-x' -> 'claude · upbeat-x'; proje içindeyse göreli yol; ana klasör 'ana klasör'."""
    if ayni_yol(wt_yol, proje_yol):
        return "ana klasör"
    s = saklama_yolu(wt_yol)
    m = re.search(r"/\.([A-Za-z0-9_-]+)/worktrees/([^/]+)$", s)
    if m:
        return f"{m.group(1)} · {m.group(2)}"
    p = saklama_yolu(proje_yol).rstrip("/") + "/"
    if s.lower().startswith(p.lower()):
        return s[len(p):]
    return s


def uzak_metni(d: Durum | None) -> str:
    if d is None:
        return "?"
    if not d.upstream:
        return "uzak yok"
    if d.onde is None:
        return f"{d.upstream} (yok)"
    if not d.onde and not d.geride:
        return "eşit"
    return f"↑{d.onde} ↓{d.geride}"


@dataclass(order=True)
class Oneri:
    seviye: int  # 0 temiz, 1 bilgi, 2 iş bekliyor, 3 sorun
    metin: str = field(compare=False)


TEMIZ, BILGI, IS, SORUN = 0, 1, 2, 3


def worktree_onerileri(w: Worktree, ana: str, ana_klasor: bool = False) -> list[Oneri]:
    """Worktree için "ne yapmalı?" listesi, en önemlisi başta."""
    o: list[Oneri] = []
    if w.hata:
        o.append(Oneri(SORUN, w.hata))
    d = w.durum
    if d:
        if d.cakisma:
            o.append(Oneri(SORUN, f"{d.cakisma} dosyada çakışma: çöz"))
        degisen = d.degisen - d.cakisma
        if degisen:
            o.append(Oneri(IS, f"{degisen} dosya commit bekliyor"))
        if d.onde:
            o.append(Oneri(IS, f"{d.onde} commit gönderilmedi (push)"))
        if d.geride:
            o.append(Oneri(IS, f"{d.geride} commit çekilmedi (pull)"))
    if not w.dal and not w.ciplak and not w.hata:
        o.append(Oneri(BILGI, "ayrık HEAD (dalda değil)"))
    elif w.dal and ana and w.dal != ana and not ana_klasor:
        if w.ana_birlesti and d and not d.degisen:
            o.append(Oneri(BILGI, "ana dala girmiş: silinebilir"))
        elif w.ana_onde:
            o.append(Oneri(BILGI, f"ana dala göre {w.ana_onde} commit önde: birleştirilebilir"))
        elif w.ana_geride:
            o.append(Oneri(BILGI, f"ana daldan {w.ana_geride} commit geride"))
    o.sort(reverse=True)
    return o or [Oneri(TEMIZ, "temiz")]


def proje_onerileri(oz: ProjeOzeti) -> list[Oneri]:
    if oz.hata:
        return [Oneri(SORUN, oz.hata)]
    kok = oz.proje.yerel or ""
    o: list[Oneri] = []
    for w in oz.worktreeler:
        ana_mi = ayni_yol(w.yol, kok)
        for x in worktree_onerileri(w, oz.ana, ana_mi):
            if x.seviye > TEMIZ:
                o.append(x if ana_mi else Oneri(x.seviye, f"{kisa_ad(w.yol, kok)}: {x.metin}"))
    if oz.devir.uyarilar:
        o.append(Oneri(SORUN, "devir: iki asistan aynı alanda"))
    for ajan, n in oz.devir.okunmamis.items():
        if n:
            o.append(Oneri(BILGI, f"{ajan} için {n} okunmamış mesaj"))
    if oz.devir_eksik:
        o.append(Oneri(BILGI, "devir dosyaları eksik: i ile kur"))
    o.sort(reverse=True)
    return o or [Oneri(TEMIZ, "temiz")]


# --- rehber -----------------------------------------------------------------

REHBER = BURASI.parent / "REHBER.md"  # depoda ve kurulumda aynı yer


def rehber_metni() -> str:
    try:
        return REHBER.read_text("utf-8")
    except OSError as e:
        raise Hata(f"rehber bulunamadı: {REHBER}") from e


# --- lazygit -----------------------------------------------------------------

LAZYGIT_AYARI = BURASI / "lazygit.yml"


def lazygit_yolu() -> str | None:
    bulunan = shutil.which("lazygit")
    if bulunan:
        return bulunan
    adaylar = []
    if os.name == "nt":
        yerel = os.environ.get("LOCALAPPDATA", "")
        adaylar.append(Path(yerel) / "Microsoft" / "WinGet" / "Links" / "lazygit.exe")
    else:
        adaylar.append(Path.home() / ".local" / "bin" / "lazygit")
    return next((str(a) for a in adaylar if a.exists()), None)


def lazygit_kurulum_yardimi() -> str:
    if os.name == "nt":
        return "lazygit bulunamadı. Kurmak için (PowerShell):  winget install --id JesseDuffield.lazygit -e"
    return ("lazygit bulunamadı. Ubuntu için resmi yöntem (README 'lazygit' bölümüne bakın):\n"
            "  https://github.com/jesseduffield/lazygit#ubuntu")


def lazygit_komutu(kok: str, exe: str | None = None, panel: str | None = None) -> tuple[list[str], dict[str, str]]:
    """lazygit'i kullanıcının kendi ayarı + pano eklemeleriyle (customCommands) açan komut ve ortam.
    panel: açılışta odaklanacak panel (status, branch, log, stash)."""
    exe = exe or lazygit_yolu()
    if not exe:
        raise Hata(lazygit_kurulum_yardimi())
    ortam = {**os.environ, **git_ortami(Path(kok))}
    ayarlar = []
    if ortam.get("LG_CONFIG_FILE"):
        ayarlar = [a for a in ortam["LG_CONFIG_FILE"].split(",") if a]
    else:
        try:
            ayar_klasoru = subprocess.run([exe, "--print-config-dir"], capture_output=True, text=True, timeout=10,
                                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            ayar_klasoru = ""
        if ayar_klasoru and (Path(ayar_klasoru) / "config.yml").exists():
            ayarlar.append(str(Path(ayar_klasoru) / "config.yml"))
    if LAZYGIT_AYARI.exists() and str(LAZYGIT_AYARI) not in ayarlar:
        ayarlar.append(str(LAZYGIT_AYARI))
    if ayarlar:
        ortam["LG_CONFIG_FILE"] = ",".join(ayarlar)
    argv = [exe, "-p", kok] if "GIT_DIR" not in ortam else [exe]
    return argv + ([panel] if panel else []), ortam


def worktree_grupla(ozetler: list[ProjeOzeti]) -> list[dict]:
    """Çalışma kopyalarını ana projede gruplar ve kullanılmayanlarda kayıtsız değişiklikleri işaretler (Y48 · Y49)."""
    gruplar = []
    for oz in ozetler:
        aktif_klasorler = {k.get("klasor", "") for k in oz.devir.kartlar.values() if k.get("durum") == "aktif"}
        kopyalar = []
        for w in oz.worktreeler:
            kullanimda = any(ayni_yol(w.yol, ak) for ak in aktif_klasorler if ak)
            kayitsiz = bool(w.durum and w.durum.dosyalar)
            kopyalar.append({"yol": w.yol, "dal": w.dal, "kullanimda": kullanimda, "kayitsiz": kayitsiz,
                             "uyari": (not kullanimda and kayitsiz)})
        gruplar.append({"proje": oz.proje.ad, "ana_yol": oz.proje.yol, "kopyalar": kopyalar})
    return gruplar
