"""sistem: Windows bakımı (eski scripts\\bakim.ps1'in yerini alır).

Silinenler önce ~\\.trash\\<tarih> klasörüne taşınır; kalıcı silme yalnızca `cop` ile ve onayla.
PATH düzeltmeden önce yedek alınır (~\\.trash\\path-yedekleri, çöp boşaltılırken korunur).
"""
from __future__ import annotations

import ctypes
import os
import shutil
import string
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from merkez import Arac, Baglam, Eylem, boyut, cop_klasoru, cope_tasi, gb

WINDOWS = os.name == "nt"
EV = Path.home()
COP_KOK = EV / ".trash"
YEDEK = COP_KOK / "path-yedekleri"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
SISTEM_SURUCU = (os.environ.get("SystemDrive") or "C:") + "\\"
ONAY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"


def _yerel() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or EV / "AppData" / "Local")


def _temp() -> Path:
    return Path(os.environ.get("TEMP") or tempfile.gettempdir())


# --- durum ------------------------------------------------------------------------

def sanal_diskler() -> list[Path]:
    y = _yerel()
    return sorted([*y.glob("Packages/Canonical*/LocalState/ext4.vhdx"), *y.glob("Docker/wsl/*/*.vhdx")])


def yonetici_mi() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def _anahtar_var(kok, yol: str) -> bool:
    import winreg
    try:
        winreg.CloseKey(winreg.OpenKey(kok, yol))
        return True
    except OSError:
        return False


def durum(b: Baglam) -> int:
    import winreg
    b.baslik("Disk")
    for harf in string.ascii_uppercase:
        kok = f"{harf}:\\"
        if os.path.exists(kok):
            try:
                u = shutil.disk_usage(kok)
            except OSError:
                continue
            print(f"{harf}: {gb(u.used)} dolu, {gb(u.free)} boş")
    b.baslik("Sanal diskler (WSL / Docker)")
    for v in sanal_diskler() or []:
        print(f"{gb(v.stat().st_size):>10}  {str(v).replace(str(_yerel()), '%LOCALAPPDATA%')}")
    if not sanal_diskler():
        print("bulunamadı")
    b.baslik("Klasörler")
    print(f"{gb(boyut(EV / 'Downloads')):>10}  Downloads")
    print(f"{gb(boyut(_temp())):>10}  Temp")
    print(f"{gb(boyut(COP_KOK)) if COP_KOK.exists() else gb(0):>10}  .trash (çöp)")
    b.baslik("Başlangıç programları")
    bl = baslangic_listesi()
    acik = sum(1 for x in bl if x.acik)
    print(f"{acik} açık, {len(bl) - acik} kapalı (ayrıntı: bakim baslangic)")
    b.baslik("PATH")
    r = path_analiz()
    print(f"Kullanıcı PATH: {r.toplam} giriş, {len(r.olu)} ölü, {len(r.tekrar)} tekrar")
    b.baslik("Sistem")
    k32 = ctypes.windll.kernel32
    k32.GetTickCount64.restype = ctypes.c_ulonglong
    ms = k32.GetTickCount64()
    gun, kalan = divmod(ms // 1000, 86400)
    print(f"Açık kalma süresi: {gun} gün {kalan // 3600} saat")
    yb = any(_anahtar_var(winreg.HKEY_LOCAL_MACHINE, k) for k in (
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired",
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending"))
    print(f"Yeniden başlatma bekleniyor: {'EVET' if yb else 'hayır'}")
    return 0


# --- temizlik --------------------------------------------------------------------

@dataclass
class Aday:
    tur: str
    yol: Path
    boyut: int


def indirme_adaylari(klasor: Path, simdi: float | None = None) -> list[Aday]:
    eski = (simdi or time.time()) - 30 * 86400
    sonuc = []
    for f in sorted(klasor.iterdir()) if klasor.is_dir() else []:
        if not f.is_file():
            continue
        st = f.stat()
        uz = f.suffix.lower()
        if uz == ".crdownload" or uz == ".part":
            sonuc.append(Aday("yarım indirme", f, st.st_size))
        elif uz == ".zip" and (klasor / f.stem).is_dir():
            sonuc.append(Aday("açılmış zip", f, st.st_size))
        elif uz in (".exe", ".msi") and any(k in f.name.lower() for k in ("setup", "install")) and st.st_mtime < eski:
            sonuc.append(Aday("eski yükleyici", f, st.st_size))
    return sonuc


def eski_temp(klasor: Path, gun: int = 7) -> list[Path]:
    sinir = time.time() - gun * 86400
    sonuc = []
    for kok, _, dosyalar in os.walk(klasor):
        for d in dosyalar:
            p = os.path.join(kok, d)
            try:
                if os.lstat(p).st_mtime < sinir:
                    sonuc.append(Path(p))
            except OSError:
                pass
    return sonuc


def temizle(b: Baglam) -> int:
    b.baslik("Downloads")
    adaylar = indirme_adaylari(EV / "Downloads")
    secilen = []
    if adaylar:
        secilen = b.sec([f"{gb(a.boyut):>10}  {a.tur:<15} {a.yol.name}" for a in adaylar],
                        "Hangileri çöpe taşınsın?")
    else:
        print("Downloads temiz.")
    for n in secilen:
        cope_tasi(adaylar[n].yol, "Downloads")
    if secilen:
        print(f"{len(secilen)} dosya çöpe taşındı: {cop_klasoru() / 'Downloads'}")

    b.baslik("Temp")
    eski = eski_temp(_temp())
    toplam = 0
    for p in eski:
        try:
            toplam += p.stat().st_size
        except OSError:
            pass
    print(f"7 günden eski {len(eski)} dosya, {gb(toplam)} (doğrudan silinir; kullanımdakiler atlanır)")
    if eski and b.onay("Temp temizlensin mi?"):
        silinen = 0
        for p in eski:
            try:
                p.unlink()
                silinen += 1
            except OSError:
                pass
        print(f"Temp: {silinen} dosya silindi")
    print("Kalıcı silmek için: bakim cop")
    return 0


# --- PATH ------------------------------------------------------------------------

@dataclass
class PathRaporu:
    eski: str
    tur: int
    toplam: int
    olu: list[str]
    tekrar: list[str]
    temiz: list[str]
    makine_olu: list[str]


def path_ayristir(deger: str, var_mi=os.path.exists) -> tuple[list[str], list[str], list[str]]:
    """(ölü, tekrar, temiz). %DEĞİŞKEN%'ler açılarak denetlenir; temizde girişler olduğu gibi kalır."""
    olu, tekrar, temiz, gorulen = [], [], [], set()
    for g in (p for p in deger.split(";") if p.strip()):
        acik = os.path.expandvars(g.strip())
        anahtar = os.path.normcase(acik.rstrip("\\/"))
        if not var_mi(acik):
            olu.append(g)
        elif anahtar in gorulen:
            tekrar.append(g)
        else:
            gorulen.add(anahtar)
            temiz.append(g)
    return olu, tekrar, temiz


def _path_oku(kok, yol: str) -> tuple[str, int]:
    import winreg
    try:
        with winreg.OpenKey(kok, yol) as k:
            deger, tur = winreg.QueryValueEx(k, "Path")
            return str(deger), tur
    except OSError:
        return "", winreg.REG_EXPAND_SZ


def path_analiz() -> PathRaporu:
    import winreg
    eski, tur = _path_oku(winreg.HKEY_CURRENT_USER, "Environment")
    olu, tekrar, temiz = path_ayristir(eski)
    makine, _ = _path_oku(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")
    m_olu, _, _ = path_ayristir(makine)
    return PathRaporu(eski, tur, len(olu) + len(tekrar) + len(temiz), olu, tekrar, temiz, m_olu)


def path(b: Baglam) -> int:
    import winreg
    b.baslik("PATH sağlığı")
    r = path_analiz()
    print(f"Kullanıcı PATH: {r.toplam} giriş")
    for g in r.olu:
        print(f"  ÖLÜ     {g}")
    for g in r.tekrar:
        print(f"  TEKRAR  {g}")
    for g in r.makine_olu:
        print(f"  ÖLÜ (makine PATH'i, yönetici gerekir, dokunulmaz)  {g}")
    if not r.olu and not r.tekrar:
        print("Kullanıcı PATH temiz.")
        return 0
    if not b.onay("Ölü ve tekrar eden girişler kaldırılsın mı?"):
        return 0
    YEDEK.mkdir(parents=True, exist_ok=True)
    yedek = YEDEK / f"user-path-{datetime.now():%Y%m%d-%H%M%S}.txt"
    yedek.write_text(r.eski, encoding="utf-8")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "Path", 0, r.tur, ";".join(r.temiz))
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, None)
    print(f"Düzeltildi: {r.toplam} -> {len(r.temiz)} giriş. Yedek: {yedek}")
    print("Açık terminallerde değişiklik yeni pencerede görünür.")
    return 0


# --- başlangıç programları ------------------------------------------------------------

@dataclass
class Baslangic:
    ad: str
    kaynak: str  # HKCU | HKLM
    acik: bool
    komut: str


def onay_acik_mi(deger) -> bool:
    """StartupApproved değeri: ilk bayt tekse kapalı (Görev Yöneticisi'nin yazdığı biçim)."""
    return not (isinstance(deger, (bytes, bytearray)) and deger and deger[0] % 2 == 1)


def baslangic_listesi() -> list[Baslangic]:
    import winreg
    sonuc = []
    for ad, kok in (("HKCU", winreg.HKEY_CURRENT_USER), ("HKLM", winreg.HKEY_LOCAL_MACHINE)):
        onaylar = {}
        try:
            with winreg.OpenKey(kok, ONAY) as k:
                for i in range(winreg.QueryInfoKey(k)[1]):
                    n, v, _ = winreg.EnumValue(k, i)
                    onaylar[n] = v
        except OSError:
            pass
        try:
            with winreg.OpenKey(kok, RUN) as k:
                for i in range(winreg.QueryInfoKey(k)[1]):
                    n, v, _ = winreg.EnumValue(k, i)
                    sonuc.append(Baslangic(n, ad, onay_acik_mi(onaylar.get(n)), str(v)))
        except OSError:
            pass
    return sonuc


def baslangic(b: Baglam) -> int:
    import winreg
    while True:
        b.baslik("Başlangıç programları")
        bl = baslangic_listesi()
        for i, x in enumerate(bl, 1):
            print(f"{i:>2}) [{'AÇIK' if x.acik else 'KAPALI':<6}] {x.ad:<28} ({x.kaynak})")
        if not b.etkilesimli:
            return 0
        s = b.sor("\nAçıp/kapatmak için numara (boş = çık): ")
        if not s:
            return 0
        if not s.isdigit() or not 1 <= int(s) <= len(bl):
            print("Geçersiz numara.")
            continue
        x = bl[int(s) - 1]
        kok = winreg.HKEY_CURRENT_USER if x.kaynak == "HKCU" else winreg.HKEY_LOCAL_MACHINE
        if x.kaynak == "HKLM" and not yonetici_mi():
            print("Bu kayıt tüm kullanıcılar için (HKLM); değiştirmek yönetici ister: Görev Yöneticisi > Başlangıç.")
            continue
        deger = bytes([3 if x.acik else 2] + [0] * 11)
        with winreg.CreateKeyEx(kok, ONAY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, x.ad, 0, winreg.REG_BINARY, deger)


# --- WSL / Docker disk küçültme -------------------------------------------------------

def yonetici_olarak_yeniden(eylem: str) -> None:
    betik = Path(__file__).resolve().parent.parent  # bakim/
    params = f'"{betik}" sistem {eylem} --evet --bekle'
    print("Yönetici izni gerekiyor, UAC penceresi açılıyor…")
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)


def _wsl_metni(veri: bytes) -> str:
    """wsl.exe çıktısı çoğunlukla UTF-16LE'dir."""
    if b"\x00" in veri[:20]:
        return veri.decode("utf-16-le", errors="replace")
    return veri.decode("utf-8", errors="replace")


def wsl_kapanmasini_bekle(sure: int = 60) -> bool:
    for _ in range(sure // 2):
        r = subprocess.run(["wsl", "--list", "--running", "--quiet"], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if not _wsl_metni(r.stdout).strip(" \r\n\x00"):
            time.sleep(3)  # hizmet diski bıraksın
            return True
        time.sleep(2)
    return False


def _ps(komut: str) -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-Command", komut], capture_output=True, text=True, timeout=120,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.stdout.strip()


def bagli_mi(v: Path) -> bool:
    yol = str(v).replace("'", "''")
    return _ps(f"(Get-DiskImage -ImagePath '{yol}' -ErrorAction SilentlyContinue).Attached") == "True"


def ayir(v: Path) -> None:
    yol = str(v).replace("'", "''")
    _ps(f"Dismount-DiskImage -ImagePath '{yol}' -ErrorAction SilentlyContinue | Out-Null")


def wsl_kapat() -> None:
    subprocess.run(["wsl", "--shutdown"], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if not wsl_kapanmasini_bekle():
        print("WSL 60 saniyede kapanmadı; disk kullanımda olabilir.")


def seyrek_mi(v: Path) -> bool:
    return bool(getattr(v.stat(), "st_file_attributes", 0) & 0x200)  # FILE_ATTRIBUTE_SPARSE_FILE


def kullanimda_mi(diskpart_ciktisi: str) -> bool:
    k = diskpart_ciktisi.lower()
    return any(s in k for s in ("başka bir işlem tarafından kullanıldığından", "being used by another process"))


def diskpart_kucult(v: Path) -> str:
    fd, betik = tempfile.mkstemp(suffix=".txt")
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(f'select vdisk file="{v}"\nattach vdisk readonly\ncompact vdisk\ndetach vdisk\nexit\n')
    try:
        r = subprocess.run(["diskpart", "/s", betik], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    finally:
        os.unlink(betik)
    veri = r.stdout + r.stderr
    for kod in ("utf-8", "cp857", "cp1254"):
        try:
            return veri.decode(kod)
        except UnicodeDecodeError:
            continue
    return veri.decode("utf-8", errors="replace")


KUCULTME_GUNLUGU = Path.home() / ".config" / "bakim" / "son-wsl-kucult.txt"


class _Cift:
    """Ekrana ve günlük dosyasına birlikte yazar (yönetici penceresinin çıktısı kaybolmasın)."""

    def __init__(self, ekran, dosya):
        self.ekran, self.dosya = ekran, dosya

    def write(self, s):
        self.ekran.write(s)
        self.dosya.write(s)
        self.dosya.flush()

    def flush(self):
        self.ekran.flush()


def wsl_kucult(b: Baglam) -> int:
    if not yonetici_mi():
        yonetici_olarak_yeniden("wsl-kucult")
        print(f"Sonuç yönetici penceresinde ve şu dosyada: {KUCULTME_GUNLUGU}")
        return 0
    KUCULTME_GUNLUGU.parent.mkdir(parents=True, exist_ok=True)
    with open(KUCULTME_GUNLUGU, "w", encoding="utf-8") as f:
        eski = sys.stdout
        sys.stdout = _Cift(eski, f)
        try:
            print(f"# {datetime.now():%Y-%m-%d %H:%M:%S}")
            return _wsl_kucult(b)
        except Exception as e:  # noqa: BLE001 - günlüğe de düşsün
            print(f"HATA: {e!r}")
            raise
        finally:
            print("# bitti")
            sys.stdout = eski


def _wsl_kucult(b: Baglam) -> int:
    b.baslik("WSL / Docker disklerini küçült")
    diskler = sanal_diskler()
    if not diskler:
        print("Disk bulunamadı.")
        return 0
    if not b.onay("WSL kapatılacak (açık WSL terminalleri kapanır). Devam?"):
        return 0
    print("!! Bitene kadar BU PENCEREYİ KAPATMA: yarıda kesilirse disk Windows'a bağlı kalır ve WSL açılmaz\n"
          "!! (düzeltmek için yeniden başlatmak gerekebilir). Büyük disklerde birkaç dakika sürer.")
    for v in diskler:  # önceki yarıda kalmış çalıştırmadan bağlı kalan disk varsa ayır
        if bagli_mi(v):
            print(f"{v.name} önceki çalıştırmadan bağlı kalmış; ayrılıyor")
            ayir(v)
    once = shutil.disk_usage(SISTEM_SURUCU).free
    print("WSL içinde boş alan iade ediliyor (fstrim)…")
    r = subprocess.run(["wsl", "-u", "root", "--", "fstrim", "-av"], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    print("  " + (_wsl_metni(r.stdout).strip() or _wsl_metni(r.stderr).strip() or "fstrim çıktı vermedi"))
    # Seyrek disk küçülmez. `wsl --manage` WSL'i yeniden başlatıp diski tuttuğu için kapatmadan ÖNCE ve
    # yalnızca gerekiyorsa çalıştırılır.
    for v in diskler:
        if seyrek_mi(v) and "Canonical" in str(v):
            print(f"{v.name} seyrek; seyreklik kapatılıyor")
            subprocess.run(["wsl", "--manage", "Ubuntu", "--set-sparse", "false"], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    wsl_kapat()
    for v in diskler:
        b0 = v.stat().st_size
        cikti = ""
        for _ in range(3):
            cikti = diskpart_kucult(v)
            if "successfully compacted" in cikti or v.stat().st_size < b0:
                break
            if not kullanimda_mi(cikti):
                break
            print(f"{v.name} kullanımda; WSL yeniden kapatılıp tekrar deneniyor")
            wsl_kapat()
        print(f"{v.name}: {gb(b0)} -> {gb(v.stat().st_size)}")
        if "successfully compacted" not in cikti:
            print("  diskpart çıktısı:\n    " + "\n    ".join(
                s for s in cikti.splitlines() if s.strip() and "percent completed" not in s))
    print(f"C: kazanç: {gb(shutil.disk_usage(SISTEM_SURUCU).free - once)}")
    print("Not: WSL kapatıldı; ilk wsl komutunda kendiliğinden açılır.")
    return 0


# --- çöp -------------------------------------------------------------------------

def cop(b: Baglam) -> int:
    b.baslik("Çöp klasörü")
    kl = [k for k in sorted(COP_KOK.iterdir()) if k.is_dir() and k.name != YEDEK.name] if COP_KOK.is_dir() else []
    if not kl:
        print("Çöp boş.")
        return 0
    for k in kl:
        print(f"{gb(boyut(k)):>10}  {k.name}")
    print("PATH yedekleri (path-yedekleri) korunur.")
    if not b.onay("Hepsi KALICI olarak silinsin mi? Geri alınamaz."):
        return 0
    once = shutil.disk_usage(str(EV)).free
    for k in kl:
        shutil.rmtree(k, ignore_errors=True)
    print(f"Silindi. Kazanç: {gb(shutil.disk_usage(str(EV)).free - once)}")
    return 0


ARAC = Arac(
    ad="sistem",
    baslik="Windows bakımı",
    aciklama="Disk, Downloads/Temp, PATH, başlangıç programları, WSL diski, çöp (önce ~\\.trash'e taşır)",
    eylemler=[
        Eylem("durum", "disk, klasör, PATH ve sistem özeti", durum, yazar=False),
        Eylem("temizle", "Downloads (çöpe) + 7 günden eski Temp", temizle),
        Eylem("path", "ölü ve tekrar eden kullanıcı PATH girişleri (yedekli)", path),
        Eylem("baslangic", "açılışta başlayan programları aç/kapat", baslangic),
        Eylem("wsl-kucult", "WSL/Docker sanal diskini küçült (yönetici)", wsl_kucult, pencerede=False),
        Eylem("cop", "~\\.trash'i kalıcı boşalt", cop),
    ],
    uygunluk=lambda: None if WINDOWS else "yalnızca Windows'ta (WSL'den: Windows terminalinde bakim)",
    sira=30,
)
