#!/usr/bin/env python3
"""
araclar: devir, pano ve bakim'ı bu makineye tek komutla kurar.

  python kur.py yukle  [--klasor DIR] [--path-ekleme] [--evet] [--ayar DOSYA]
  python kur.py kaldir [--klasor DIR] [--path-ekleme] [--evet]
  python kur.py durum  [--klasor DIR]

Windows: %LOCALAPPDATA%\\araclar (venv dahil), komutlar %LOCALAPPDATA%\\araclar\\bin (kullanıcı PATH'ine
eklenir): devir.cmd/pano.cmd/bakim.cmd (PowerShell, cmd) ve araclar/devir/pano/bakim (Git Bash).
WSL/Linux: ~/.local/share/araclar, komutlar ~/.local/bin/{devir,pano,bakim}. WSL'de proje listesi Windows'takiyle
ortaktır (PANO_AYAR -> /mnt/c/Users/<ad>/.config/pano/projeler.json).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

BURASI = Path(__file__).resolve().parent
ISARET = "araclar-baslatici"  # yalnızca bu işareti taşıyan başlatıcılar silinir/üzerine yazılır
DEVIR_DOSYALARI = ("devir.py", "SKILL.md", "yonerge.md", "README.md")
PANO_DOSYALARI = ("__main__.py", "cekirdek.py", "komutlar.py", "arayuz.py", "ekranlar.py", "eylemler.py", "gecmis.py",
                  "gitislem.py", "gitekran.py", "bicim.py", "lazygit.yml", "skill.py", "skill_ekrani.py")
BAKIM_DOSYALARI = ("__main__.py", "merkez.py", "arayuz.py", "eklentiler/pano.py", "eklentiler/devir.py", "eklentiler/sistem.py",
                   "eklentiler/kurulum.py", "eklentiler/gelistirici.py")
KOK_DOSYALARI = ("gereksinimler.txt", "REHBER.md", "KURULUM.md", "kur.py", "araclar.py", "ortak_menu.py", "baglanti.py", "cli_yolu.py", "guncelle.py")
ESKI_DOSYALAR = ("sohbet.py", "degisiklik.py")  # önceki sürümlerin kurduğu, artık dağıtılmayan dosyalar
KOMUTLAR = ("araclar", "devir", "pano", "bakim")
WINDOWS = os.name == "nt"


def _devir():
    spec = importlib.util.spec_from_file_location("devir_arac", BURASI / "devir" / "devir.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Hata(Exception):
    pass


# --- yerler ------------------------------------------------------------------

def varsayilan_klasor() -> Path:
    if WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "araclar"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "araclar"


def bin_klasoru(klasor: Path, ozel: bool) -> Path:
    return klasor / "bin" if WINDOWS or ozel else Path.home() / ".local" / "bin"


def venv_python(klasor: Path) -> Path:
    return klasor / "venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")


def wsl_mi() -> bool:
    try:
        return not WINDOWS and "microsoft" in Path("/proc/version").read_text().lower()
    except OSError:
        return False


def windows_ev_klasoru() -> Path | None:
    """WSL içinden Windows kullanıcı klasörü (/mnt/c/Users/<ad>)."""
    # Windows PATH'i WSL'e aktarılmıyor olabilir (appendWindowsPath=false): tam yolu da dene.
    for cmd in ("cmd.exe", "/mnt/c/Windows/System32/cmd.exe"):
        try:
            r = subprocess.run([cmd, "/c", "echo %USERPROFILE%"], capture_output=True, text=True, timeout=20, cwd="/mnt/c")
        except (OSError, subprocess.TimeoutExpired):
            continue
        yol = _devir().wsl_yolu(r.stdout.strip())
        if yol and Path(yol).is_dir():
            return Path(yol)
    return None


def baslaticilar(bin_: Path) -> list[Path]:
    sonuc = []
    for ad in KOMUTLAR:
        sonuc += [bin_ / f"{ad}.cmd", bin_ / ad] if WINDOWS else [bin_ / ad]
    return sonuc


def bizim_mi(dosya: Path) -> bool:
    try:
        return ISARET in dosya.read_text("utf-8", errors="replace")[:500]
    except OSError:
        return False


# --- adımlar -----------------------------------------------------------------

def onceki_surumu_yedekle(klasor: Path) -> Path | None:
    """Mevcut kurulumu güncelleme öncesi .onceki-surum altına yedekler (Y97)."""
    if not (klasor / "araclar.py").is_file():
        return None
    yedek = klasor / ".onceki-surum"
    shutil.rmtree(yedek, ignore_errors=True)
    yedek.mkdir(parents=True, exist_ok=True)
    for alt in ("devir", "pano", "bakim", "asistanlar", "pencere"):
        kaynak = klasor / alt
        if kaynak.is_dir():
            shutil.copytree(kaynak, yedek / alt, ignore=shutil.ignore_patterns("__pycache__"))
    for ad in (*KOK_DOSYALARI, "kurulum.json"):
        dosya = klasor / ad
        if dosya.is_file():
            shutil.copy2(dosya, yedek / ad)
    return yedek


def onceki_surume_don(klasor: Path) -> bool:
    """Başarısız güncellemede önceki çalışan sürümü geri yükler (Y97)."""
    yedek = klasor / ".onceki-surum"
    if not yedek.is_dir():
        return False
    for alt in ("devir", "pano", "bakim", "asistanlar", "pencere"):
        if (yedek / alt).is_dir():
            shutil.rmtree(klasor / alt, ignore_errors=True)
            shutil.copytree(yedek / alt, klasor / alt, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
    for ad in (*KOK_DOSYALARI, "kurulum.json", "README.md", "LICENSE", "Araclar.cmd", "Kur.cmd", "araclar.sh"):
        if (yedek / ad).is_file():
            shutil.copy2(yedek / ad, klasor / ad)
    return True


def dosyalari_kopyala(klasor: Path, kaynak: Path | None = None) -> None:
    kok = (Path(kaynak) if kaynak is not None else BURASI).resolve()
    hedef_kok = klasor.resolve()
    if kok == hedef_kok:
        for ad in ESKI_DOSYALAR:
            (klasor / ad).unlink(missing_ok=True)
        kaynak_yaz(klasor, kok)
        return
    eklentiler = klasor / "bakim" / "eklentiler"
    if eklentiler.is_dir():  # artık dağıtılmayan yerleşik eklenti kalmasın
        for eski in eklentiler.glob("*.py"):
            if f"eklentiler/{eski.name}" not in BAKIM_DOSYALARI:
                eski.unlink()
    for alt, adlar in (("devir", DEVIR_DOSYALARI), ("pano", PANO_DOSYALARI), ("bakim", BAKIM_DOSYALARI)):
        for ad in adlar:
            hedef = klasor / alt / ad
            hedef.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(kok / alt / ad, hedef)
    for alt in ("asistanlar", "pencere"):
        shutil.rmtree(klasor / alt, ignore_errors=True)  # kaldırılan adaptör ya da sayfa kalmasın
        shutil.copytree(kok / alt, klasor / alt, ignore=shutil.ignore_patterns("__pycache__"))
    for ad in KOK_DOSYALARI:
        dosya = kok / ad
        if dosya.is_file():
            shutil.copy2(dosya, klasor / ad)
    for ad in ESKI_DOSYALAR:
        (klasor / ad).unlink(missing_ok=True)
    kaynak_yaz(klasor, kok)


def kaynak_yaz(klasor: Path, kaynak: Path | None = None) -> None:
    """Kurulan commit'i yazar; pencere depoda daha yeni sürüm olduğunu bununla anlar."""
    kok = Path(kaynak) if kaynak is not None else BURASI
    def git(*args):
        return subprocess.run(["git", "-C", str(kok), *args], capture_output=True, text=True, encoding="utf-8",
                              timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        ortak, commit = git("rev-parse", "--path-format=absolute", "--git-common-dir"), git("rev-parse", "HEAD")
    except (OSError, subprocess.TimeoutExpired):
        return
    if ortak.returncode or commit.returncode:
        return
    veri = {"depo": ortak.stdout.strip(), "commit": commit.stdout.strip()}
    (klasor / "kurulum.json").write_text(json.dumps(veri, ensure_ascii=False) + "\n", encoding="utf-8")


def venv_kur(klasor: Path, pip: bool, python_yolu: str | Path | None = None) -> None:
    py = venv_python(klasor)
    ana_py = str(python_yolu or sys.executable)
    if not py.exists():
        print("  venv oluşturuluyor…")
        argv = [ana_py, "-m", "venv", str(klasor / "venv")] + ([] if pip else ["--without-pip"])
        if subprocess.run(argv, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode != 0:
            raise Hata("venv oluşturulamadı (Ubuntu'da: sudo apt install python3-venv)")
    if pip:
        print("  Textual kuruluyor (venv içine)…")
        r = subprocess.run([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check",
                            "-r", str(klasor / "gereksinimler.txt")],
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode != 0:
            raise Hata("pip install başarısız")


def baslaticilari_yaz(klasor: Path, bin_: Path, ayar: str | None, python_yolu: str | Path | None = None) -> list[Path]:
    bin_.mkdir(parents=True, exist_ok=True)
    venv = venv_python(klasor)
    sistem_py = Path(python_yolu or sys.executable).resolve()
    # bakim venv'i kullanmaz (yalnızca standart kütüphane): kurulumu kaldırırken kendi python'unu silmeye
    # çalışmasın. Satır tek başına biter (& exit /b): .cmd kendini silse de cmd yakınmaz.
    hedefler = {"araclar": (venv, klasor / "araclar.py"), "devir": (venv, klasor / "devir" / "devir.py"), "pano": (venv, klasor / "pano"),
                "bakim": (sistem_py, klasor / "bakim")}
    yazilan = []
    for ad, (py, hedef) in hedefler.items():
        if WINDOWS:
            cmd = bin_ / f"{ad}.cmd"
            cmd.write_text(f'@rem {ISARET}\r\n@"{py}" "{hedef}" %* & exit /b\r\n', encoding="utf-8")
            yazilan.append(cmd)
        sh = bin_ / ad
        if sh.exists() and not bizim_mi(sh):
            raise Hata(f"{sh} başka bir araca ait; üzerine yazılmadı (--klasor ile başka yere kur)")
        ortam = f': "${{PANO_AYAR:={ayar}}}"; export PANO_AYAR\n' if ayar and ad in ("pano", "bakim", "araclar") else ""
        sh.write_text(f'#!/bin/sh\n# {ISARET}\n{ortam}exec "{py.as_posix()}" "{hedef.as_posix()}" "$@"\n',
                      encoding="utf-8", newline="\n")
        sh.chmod(0o755)
        yazilan.append(sh)
    return yazilan


def wt_parca_dosyasi() -> Path:
    """Windows Terminal "fragment": profilleri kullanıcının settings.json'una dokunmadan ekler."""
    yerel = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    return yerel / "Microsoft" / "Windows Terminal" / "Fragments" / "araclar" / "araclar.json"


def wt_profilleri(bin_: Path, wsl_var: bool) -> dict:
    import uuid
    profiller = [{"guid": "{%s}" % uuid.uuid5(uuid.NAMESPACE_URL, "araclar/pano"), "name": "pano",
                  "commandline": f'"{bin_ / "pano.cmd"}"', "startingDirectory": "%USERPROFILE%", "icon": "🗂️"}]
    if wsl_var:
        profiller.append({"guid": "{%s}" % uuid.uuid5(uuid.NAMESPACE_URL, "araclar/pano-wsl"), "name": "pano (WSL)",
                          "commandline": "wsl.exe -e bash -lc pano", "icon": "🗂️"})
    return {"profiles": profiller}


def wt_profili_yaz(bin_: Path) -> str:
    dosya = wt_parca_dosyasi()
    if not dosya.parent.parent.is_dir():
        return "Windows Terminal yok, profil eklenmedi"
    dosya.parent.mkdir(parents=True, exist_ok=True)
    wsl_var = shutil.which("wsl") is not None
    dosya.write_text(json.dumps(wt_profilleri(bin_, wsl_var), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return "Windows Terminal'e 'pano'" + (" ve 'pano (WSL)'" if wsl_var else "") + " profili eklendi (açılır menüde)"


def wt_profili_sil() -> None:
    dosya = wt_parca_dosyasi()
    dosya.unlink(missing_ok=True)
    try:
        dosya.parent.rmdir()
    except OSError:
        pass


def baslat_kisayolu() -> Path:
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Araçlar.lnk"


def masaustu_kisayolu() -> Path:
    return Path.home() / "Desktop" / "Araçlar.lnk"


def kisayol_yaz(dosya: Path, klasor: Path) -> str:
    """Sohbet penceresini konsol göstermeden açan kısayol."""
    ico = klasor / "pencere" / "web" / "araclar.ico"
    betik = ("$k = (New-Object -ComObject WScript.Shell).CreateShortcut($env:KISAYOL); $k.TargetPath = $env:HEDEF; "
             "$k.Arguments = '\"' + $env:BETIK + '\" sohbet'; $k.WorkingDirectory = $env:USERPROFILE; "
             "if ($env:SIMGE -and (Test-Path $env:SIMGE)) { $k.IconLocation = $env:SIMGE + ',0' }; "
             "$k.Description = 'Araçlar sohbet penceresi'; $k.Save()")
    ortam = {**os.environ, "KISAYOL": str(dosya), "HEDEF": str(venv_python(klasor).with_name("pythonw.exe")),
             "BETIK": str(klasor / "araclar.py"), "SIMGE": str(ico) if ico.is_file() else ""}
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", betik], env=ortam,
                           capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return "Başlat menüsü kısayolu oluşturulamadı"
    return "Başlat menüsüne 'Araçlar' eklendi" if r.returncode == 0 and dosya.exists() else "Başlat menüsü kısayolu oluşturulamadı"


def path_te_mi(bin_: Path) -> bool:
    if str(bin_) in os.environ.get("PATH", "").split(os.pathsep):
        return True
    if WINDOWS:
        return False
    try:  # oturum açılışında (.profile) ekleniyor mu?
        r = subprocess.run(["bash", "-lc", 'printf %s "$PATH"'], capture_output=True, text=True, timeout=20)
        return str(bin_) in r.stdout.split(":")
    except (OSError, subprocess.TimeoutExpired):
        return False


def path_guncelle(bin_: Path, ekle: bool) -> str:
    d = _devir()
    if WINDOWS:
        return d._windows_path(bin_, ekle)
    if ekle and path_te_mi(bin_):
        return "PATH'te zaten var"
    return d._unix_path(bin_, ekle)


def lazygit_durumu() -> str:
    sys.path.insert(0, str(BURASI / "pano"))
    import cekirdek
    yol = cekirdek.lazygit_yolu()
    if yol:
        try:
            surum = subprocess.run([yol, "--version"], capture_output=True, text=True, timeout=20,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            surum = next((p.split("=", 1)[1] for p in surum.split(", ") if p.startswith("version=")), "?")
        except (OSError, subprocess.TimeoutExpired):
            surum = "?"
        return f"lazygit {surum}: {yol}"
    return cekirdek.lazygit_kurulum_yardimi()


def onay(soru: str, evet: bool) -> None:
    if evet:
        return
    if not sys.stdin.isatty():
        raise Hata("onay gerekli: etkileşimsiz çalıştırmada --evet ver")
    try:
        cevap = input(f"{soru} [e/H] ")
    except EOFError:  # Windows'ta NUL da "tty" sayılır
        raise Hata("onay gerekli: etkileşimsiz çalıştırmada --evet ver") from None
    if cevap.strip().lower() not in ("e", "evet", "y", "yes"):
        raise Hata("vazgeçildi")


# --- komutlar ----------------------------------------------------------------

def komut_yukle(args) -> int:
    klasor = (args.klasor or varsayilan_klasor()).resolve()
    ozel = args.klasor is not None and klasor != varsayilan_klasor().resolve()
    bin_ = bin_klasoru(klasor, ozel)
    ayar = args.ayar
    if ayar is None and wsl_mi():
        ev = windows_ev_klasoru()
        ayar = str(ev / ".config" / "pano" / "projeler.json") if ev else None
    plan = [f"araçlar: {klasor}", f"komutlar: {bin_} ({', '.join(KOMUTLAR)})",
            "bağımlılık: " + ("Textual, ayrı venv'e (pip, internet gerekir)" if not args.pip_yok else "yok (--pip-yok)")]
    if ayar:
        plan.append(f"proje listesi: {ayar}")
    if not args.path_ekleme:
        plan.append(f"PATH: {bin_} " + ("kullanıcı PATH'ine eklenecek" if WINDOWS else "PATH'te değilse ~/.bashrc'ye eklenecek"))
    if WINDOWS and not ozel and not args.terminal_profili_yok:
        plan.append(f"Windows Terminal profili: {wt_parca_dosyasi()}")
    if WINDOWS and not ozel and not getattr(args, "kisayol_yok", False):
        plan.append(f"Başlat menüsü kısayolu: {baslat_kisayolu()}")
    print("Kurulum planı:\n  " + "\n  ".join(plan))
    onay("Devam edilsin mi?", args.evet)

    klasor.mkdir(parents=True, exist_ok=True)
    yedek = onceki_surumu_yedekle(klasor)
    try:
        dosyalari_kopyala(klasor)
        venv_kur(klasor, not args.pip_yok)
        yazilan = baslaticilari_yaz(klasor, bin_, ayar)
    except Exception:
        if yedek and onceki_surume_don(klasor):
            print("Güncelleme başarısız oldu; önceki çalışan sürüm geri getirildi.", file=sys.stderr)
        raise
    print(f"Kuruldu: {klasor}")
    print("  komutlar: " + ", ".join(str(y) for y in yazilan))
    if not args.path_ekleme:
        print(f"  PATH: {path_guncelle(bin_, True)}")
    if WINDOWS and not ozel and not args.terminal_profili_yok:
        print(f"  {wt_profili_yaz(bin_)}")
    if WINDOWS and not ozel:
        if not getattr(args, "kisayol_yok", False):
            print(f"  {kisayol_yaz(baslat_kisayolu(), klasor)}")
        if getattr(args, "masaustu_kisayolu", False):
            print(f"  {kisayol_yaz(masaustu_kisayolu(), klasor).replace('Başlat menüsüne', 'Masaüstüne')}")
    print(f"  {lazygit_durumu()}")
    print("Yeni bir terminal aç; ana menü için araclar yaz")
    return 0


def komut_kaldir(args) -> int:
    klasor = (args.klasor or varsayilan_klasor()).resolve()
    ozel = args.klasor is not None and klasor != varsayilan_klasor().resolve()
    bin_ = bin_klasoru(klasor, ozel)
    print(f"Kaldırılacak: {klasor} (devir/, pano/, bakim/, asistanlar/, pencere/, venv/) ve {bin_} içindeki araclar/devir/pano/bakim başlatıcıları")
    onay("Devam edilsin mi?", args.evet)
    for b in baslaticilar(bin_):
        if b.exists() and bizim_mi(b):
            b.unlink()
    for alt in ("devir", "pano", "bakim", "asistanlar", "pencere", "venv"):
        shutil.rmtree(klasor / alt, ignore_errors=True)
    for ad in (*KOK_DOSYALARI, *ESKI_DOSYALAR, "kurulum.json"):
        (klasor / ad).unlink(missing_ok=True)
    for bos in (klasor / "bin", klasor):
        try:
            bos.rmdir()
        except OSError:
            pass
    if WINDOWS and not ozel:
        wt_profili_sil()
        baslat_kisayolu().unlink(missing_ok=True)
        masaustu_kisayolu().unlink(missing_ok=True)
    print("Kaldırıldı. Proje listesi (pano ayar) ve projelerdeki .git/devir/ kayıtları yerinde kalır.")
    if not args.path_ekleme and (WINDOWS or ozel):
        print(f"  PATH: {path_guncelle(bin_, False)}")
    return 0


def komut_durum(args) -> int:
    ozel = args.klasor is not None
    klasor = (args.klasor or varsayilan_klasor()).resolve()
    bin_ = bin_klasoru(klasor, ozel)
    print(f"kurulum: {klasor} ({'var' if (klasor / 'pano').is_dir() else 'yok'})")
    for b in baslaticilar(bin_):
        print(f"  {b}: {'var' if b.exists() else 'yok'}")
    print(f"  PATH: {'evet' if path_te_mi(bin_) else 'hayır'}")
    print(f"  {lazygit_durumu()}")
    return 0


def komut_gerial(args) -> int:
    klasor = (args.klasor or varsayilan_klasor()).resolve()
    if not onceki_surume_don(klasor):
        raise Hata(f"Geri yüklenecek önceki sürüm yedeği bulunamadı: {klasor / '.onceki-surum'}")
    print(f"Önceki çalışan sürüm geri getirildi: {klasor}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="kur.py", description="Araçlar kurulumu: sohbet penceresi, pano, bakım ve devir")
    alt = p.add_subparsers(dest="komut", required=True)
    for ad, yardim in (("yukle", "bu makineye kur ya da güncelle"), ("kaldir", "bu makineden kaldır"),
                       ("durum", "kurulumun yerini ve komutları göster"), ("gerial", "önceki kurulu sürüme dön")):
        a = alt.add_parser(ad, help=yardim)
        a.add_argument("--klasor", type=Path, help="kurulum klasörü (komutlar <klasor>/bin)")
        if ad not in ("durum", "gerial"):
            a.add_argument("--path-ekleme", action="store_true", help="PATH'e dokunma")
            a.add_argument("--evet", action="store_true", help="onay sorma")
        if ad == "yukle":
            a.add_argument("--ayar", help="pano proje listesi dosyası (WSL varsayılanı: Windows'taki)")
            a.add_argument("--pip-yok", action="store_true", help=argparse.SUPPRESS)  # testler için
            a.add_argument("--terminal-profili-yok", action="store_true", help="Windows Terminal profili ekleme")
            a.add_argument("--kisayol-yok", action="store_true", help="Başlat menüsü kısayolu oluşturma")
            a.add_argument("--masaustu-kisayolu", action="store_true", help="Windows masaüstüne kısayol ekle")
    args = p.parse_args(argv)
    try:
        return {"yukle": komut_yukle, "kaldir": komut_kaldir, "durum": komut_durum, "gerial": komut_gerial}[args.komut](args)
    except Hata as e:
        print(f"kur: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
