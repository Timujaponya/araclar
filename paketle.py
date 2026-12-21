#!/usr/bin/env python3
"""Araçlar sürüm paketleyici: taşınabilir ZIP, Windows kurulum sihirbazı (.exe) ve SHA256SUMS.

Kullanım:
  python paketle.py --zip        dist/araclar-<surum>-tasinabilir.zip üretir
  python paketle.py --setup      dist/Araclar-Kurulum-<surum>.exe üretir (PyInstaller gerekir)
  python paketle.py --hepsi      her ikisini ve dist/SHA256SUMS.txt dosyasını üretir
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import araclar
import kur

KOK = Path(__file__).resolve().parent
DIST = KOK / "dist"
SURUM = araclar.SURUM
EK_BELGELER = ("README.md", "KURULUM.md", "LICENSE")


def _atla(ad: str) -> bool:
    return ad == "__pycache__" or ad.endswith((".pyc", ".pyo")) or ad.startswith("test_")


def calisma_dosyalarini_hazirla(hedef: Path, kaynak: Path = KOK) -> list[Path]:
    """Yalnızca ürünün çalışması için gerekli temiz dosyaları hedef klasöre kopyalar (test/yerel dosya yok)."""
    hedef.mkdir(parents=True, exist_ok=True)
    kopyalanan: list[Path] = []

    def ekle(src: Path, dst: Path):
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        kopyalanan.append(dst)

    for alt, adlar in (("devir", kur.DEVIR_DOSYALARI), ("pano", kur.PANO_DOSYALARI), ("bakim", kur.BAKIM_DOSYALARI)):
        for ad in adlar:
            ekle(kaynak / alt / ad, hedef / alt / ad)

    for alt in ("asistanlar", "pencere"):
        for dosya in sorted((kaynak / alt).rglob("*")):
            if not dosya.is_file():
                continue
            goreli = dosya.relative_to(kaynak / alt)
            if any(_atla(p) for p in goreli.parts):
                continue
            ekle(dosya, hedef / alt / goreli)

    for ad in (*kur.KOK_DOSYALARI, *EK_BELGELER):
        src = kaynak / ad
        if src.is_file():
            ekle(src, hedef / ad)

    return kopyalanan


def tasinabilir_baslaticilari_yaz(hedef: Path) -> None:
    """Taşınabilir ZIP için çift tıkla çalışan Windows ve Unix başlatıcılarını yazar."""
    (hedef / "Araclar.cmd").write_text(
        "@echo off\r\n"
        "setlocal\r\n"
        "set \"KOK=%~dp0\"\r\n"
        "where pythonw >nul 2>&1 && (start \"\" pythonw \"%KOK%araclar.py\" sohbet & exit /b 0)\r\n"
        "where py >nul 2>&1 && (start \"\" pyw -3 \"%KOK%araclar.py\" sohbet & exit /b 0)\r\n"
        "echo Python 3.10+ bulunamadi. Kurulum icin: winget install Python.Python.3.12\r\n"
        "pause\r\n",
        encoding="utf-8",
    )
    (hedef / "Kur.cmd").write_text(
        "@echo off\r\n"
        "setlocal\r\n"
        "set \"KOK=%~dp0\"\r\n"
        "python \"%KOK%kur.py\" yukle --masaustu-kisayolu\r\n"
        "pause\r\n",
        encoding="utf-8",
    )
    sh = hedef / "araclar.sh"
    sh.write_text(
        "#!/bin/sh\n"
        "KOK=\"$(CDPATH= cd -- \"$(dirname -- \"$0\")\" && pwd)\"\n"
        "exec python3 \"$KOK/araclar.py\" \"$@\"\n",
        encoding="utf-8",
        newline="\n",
    )
    try:
        sh.chmod(0o755)
    except OSError:
        pass


def zip_paketle(cikti_klasor: Path = DIST, kaynak: Path = KOK) -> Path:
    """Kurulumsuz aç-çalıştır taşınabilir ZIP arşivi üretir."""
    cikti_klasor.mkdir(parents=True, exist_ok=True)
    hedef_zip = cikti_klasor / f"araclar-{SURUM}-tasinabilir.zip"
    kok_ad = f"araclar-{SURUM}"
    with tempfile.TemporaryDirectory(prefix="araclar-zip-") as gecici:
        icerik = Path(gecici) / kok_ad
        calisma_dosyalarini_hazirla(icerik, kaynak=kaynak)
        tasinabilir_baslaticilari_yaz(icerik)
        with zipfile.ZipFile(hedef_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for dosya in sorted(icerik.rglob("*")):
                if dosya.is_file():
                    z.write(dosya, dosya.relative_to(Path(gecici)).as_posix())
    return hedef_zip


def inno_bul() -> Path | None:
    """Kurulu Inno Setup 6 (ISCC.exe) derleyicisini bulur."""
    if yol := shutil.which("iscc") or shutil.which("ISCC"):
        return Path(yol)
    yerel = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    for aday in (
        yerel / "Programs" / "Inno Setup 6" / "ISCC.exe",
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    ):
        if aday.is_file():
            return aday
    return None


def _inno_betigi_yaz(hedef_iss: Path, staging: Path, cikti_klasor: Path, ad: str, ico: Path, lisans: Path) -> None:
    """Inno Setup 6 .iss kurulum betiğini üretir (yerel kullanıcı kurulumu, Türkçe sihirbaz, PE sürüm bilgisi)."""
    def q(p: Path) -> str:
        return str(p).replace('"', '""')

    ico_satir = f'SetupIconFile={q(ico)}\nUninstallDisplayIcon={{app}}\\pencere\\web\\araclar.ico\n' if ico.is_file() else ""
    lisans_satir = f'LicenseFile={q(lisans)}\n' if lisans.is_file() else ""
    iss = f"""; Araçlar {SURUM} Windows Kurulum Sihirbazı (Inno Setup 6)
[Setup]
AppId={{{{B7D5A8E2-4C21-4F6D-9B0A-1E8D3A7C9012}}}}
AppName=Araçlar
AppVersion={SURUM}
AppVerName=Araçlar {SURUM}
AppPublisher=Araçlar
AppPublisherURL=https://github.com/Timujaponya/araclar
AppSupportURL=https://github.com/Timujaponya/araclar/issues
AppUpdatesURL=https://github.com/Timujaponya/araclar/releases
DefaultDirName={{localappdata}}\\araclar
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir={q(cikti_klasor)}
OutputBaseFilename={ad}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
VersionInfoVersion={SURUM}.0
VersionInfoCompany=Araçlar
VersionInfoDescription=Araçlar {SURUM} Kurulum Sihirbazı
VersionInfoProductName=Araçlar
VersionInfoProductVersion={SURUM}.0
VersionInfoCopyright=MIT Lisansı - Araçlar
{ico_satir}{lisans_satir}
[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "path"; Description: "Komutları kullanıcı PATH'ine ekle (araclar, pano, devir, bakim)"; GroupDescription: "Kurulum seçenekleri:"
Name: "venv"; Description: "Terminal arayüzü (Textual) için ayrı Python ortamı kur (önerilir)"; GroupDescription: "Kurulum seçenekleri:"
Name: "baslat"; Description: "Başlat menüsüne Araçlar kısayolu ekle"; GroupDescription: "Kısayollar:"
Name: "masaustu"; Description: "Masaüstüne Araçlar kısayolu ekle"; GroupDescription: "Kısayollar:"
Name: "wt"; Description: "Windows Terminal'e pano profili ekle"; GroupDescription: "Kısayollar:"

[Files]
Source: "{q(staging)}\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Run]
Filename: "{{code:PythonYolu}}"; Parameters: "{{code:KurParametreleri}}"; WorkingDir: "{{app}}"; StatusMsg: "Python ortamı ve başlatıcılar hazırlanıyor..."; Flags: runhidden waituntilterminated; Check: PythonVarMi
Filename: "{{code:PythonWYolu}}"; Parameters: "\"\"{{app}}\\araclar.py\"\" sohbet"; WorkingDir: "{{userdocs}}"; Description: "Araçlar sohbet penceresini şimdi başlat"; Flags: postinstall nowait skipifsilent runhidden; Check: PythonVarMi

[UninstallRun]
Filename: "{{code:PythonYolu}}"; Parameters: "\"\"{{app}}\\kur.py\"\" kaldir --evet --klasor \"\"{{app}}\"\""; RunOnceId: "AraclarKaldir"; Flags: runhidden waituntilterminated; Check: PythonVarMi

[Code]
var
  BulunanPython: String;
  BulunanPythonW: String;

function YoluDene(const Aday: String): Boolean;
var
  Kod: Integer;
begin
  Result := False;
  if not FileExists(Aday) then Exit;
  if Exec(Aday, '-c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"', '', SW_HIDE, ewWaitUntilTerminated, Kod) then
    if Kod = 0 then
    begin
      BulunanPython := Aday;
      BulunanPythonW := ExtractFilePath(Aday) + 'pythonw.exe';
      if not FileExists(BulunanPythonW) then
        BulunanPythonW := Aday;
      Result := True;
    end;
end;

function PathIcindeBul(const DosyaAdi: String): Boolean;
var
  P, Yol, Aday: String;
  I: Integer;
begin
  Result := False;
  P := GetEnv('PATH');
  while P <> '' do
  begin
    I := Pos(';', P);
    if I > 0 then
    begin
      Yol := Trim(Copy(P, 1, I - 1));
      Delete(P, 1, I);
    end
    else
    begin
      Yol := Trim(P);
      P := '';
    end;
    if Yol <> '' then
    begin
      Aday := AddBackslash(Yol) + DosyaAdi;
      if YoluDene(Aday) then
      begin
        Result := True;
        Exit;
      end;
    end;
  end;
end;

function KlasorTara(const Kok: String): Boolean;
var
  FR: TFindRec;
  Alt: String;
begin
  Result := False;
  if not DirExists(Kok) then Exit;
  if YoluDene(AddBackslash(Kok) + 'python.exe') then
  begin
    Result := True;
    Exit;
  end;
  if FindFirst(AddBackslash(Kok) + '*', FR) then
  try
    repeat
      if ((FR.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0) and (FR.Name <> '.') and (FR.Name <> '..') then
      begin
        Alt := AddBackslash(Kok) + FR.Name;
        if YoluDene(AddBackslash(Alt) + 'python.exe') then
        begin
          Result := True;
          Exit;
        end;
      end;
    until not FindNext(FR);
  finally
    FindClose(FR);
  end;
end;

procedure PythonAra();
var
  Yerel: String;
begin
  if BulunanPython <> '' then Exit;
  if PathIcindeBul('python.exe') then Exit;
  Yerel := ExpandConstant('{{localappdata}}');
  if KlasorTara(Yerel + '\\Programs\\Python') then Exit;
  if KlasorTara(Yerel + '\\Python') then Exit;
end;

function InitializeSetup(): Boolean;
begin
  PythonAra();
  if BulunanPython = '' then
  begin
    if MsgBox('Sisteminizde Python 3.10 veya üzeri bulunamadı.' + #13#10 + #13#10 +
              'Araçlar dosyaları yine de kopyalanabilir, ancak çalıştırmak için python.org adresinden Python 3.10+ kurmanız gerekir.' + #13#10 + #13#10 +
              'Kuruluma devam edilsin mi?', mbConfirmation, MB_YESNO) = IDNO then
    begin
      Result := False;
      Exit;
    end;
  end;
  Result := True;
end;

function InitializeUninstall(): Boolean;
begin
  PythonAra();
  Result := True;
end;

function PythonVarMi(): Boolean;
begin
  PythonAra();
  Result := BulunanPython <> '';
end;

function PythonYolu(Param: String): String;
begin
  PythonAra();
  Result := BulunanPython;
end;

function PythonWYolu(Param: String): String;
begin
  PythonAra();
  Result := BulunanPythonW;
end;

function KurParametreleri(Param: String): String;
begin
  Result := '"' + ExpandConstant('{{app}}\\kur.py') + '" yukle --evet --klasor "' + ExpandConstant('{{app}}') + '"';
  if not WizardIsTaskSelected('path') then Result := Result + ' --path-ekleme';
  if not WizardIsTaskSelected('venv') then Result := Result + ' --pip-yok';
  if not WizardIsTaskSelected('baslat') then Result := Result + ' --kisayol-yok';
  if WizardIsTaskSelected('masaustu') then Result := Result + ' --masaustu-kisayolu';
  if not WizardIsTaskSelected('wt') then Result := Result + ' --terminal-profili-yok';
end;
"""
    hedef_iss.write_text(iss, encoding="utf-8-sig", newline="\r\n")


def setup_paketle(cikti_klasor: Path = DIST, kaynak: Path = KOK) -> Path:
    """Windows kurulum sihirbazı (.exe) derler (öncelik: Inno Setup 6, yedek: PyInstaller)."""
    if os.name != "nt":
        raise RuntimeError("Windows kurulum sihirbazı (.exe) yalnızca Windows üzerinde derlenir.")
    cikti_klasor.mkdir(parents=True, exist_ok=True)
    ad = f"Araclar-Kurulum-{SURUM}"
    ico = kaynak / "pencere" / "web" / "araclar.ico"
    lisans = kaynak / "LICENSE"

    if iscc := inno_bul():
        with tempfile.TemporaryDirectory(prefix="araclar-inno-") as gecici:
            gecici_yol = Path(gecici)
            staging = gecici_yol / "kaynak"
            calisma_dosyalarini_hazirla(staging, kaynak=kaynak)
            iss = gecici_yol / f"{ad}.iss"
            _inno_betigi_yaz(iss, staging, cikti_klasor, ad, ico, lisans)
            r = subprocess.run(
                [str(iscc), "/Q", str(iss)],
                cwd=str(kaynak), capture_output=True, text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if r.returncode != 0:
                raise RuntimeError(f"Inno Setup derlemesi başarısız oldu:\n{(r.stderr or r.stdout)[-1500:]}")
        return cikti_klasor / f"{ad}.exe"

    if subprocess.run([sys.executable, "-m", "PyInstaller", "--version"], capture_output=True,
                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode != 0:
        raise RuntimeError("Inno Setup 6 (ISCC.exe) veya PyInstaller kurulu değil.")
    with tempfile.TemporaryDirectory(prefix="araclar-setup-") as gecici:
        gecici_yol = Path(gecici)
        staging = gecici_yol / "kaynak"
        calisma_dosyalarini_hazirla(staging, kaynak=kaynak)
        komut = [
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--clean", "--noupx", "--onefile", "--windowed",
            "--name", ad,
            "--distpath", str(cikti_klasor),
            "--workpath", str(gecici_yol / "build"),
            "--specpath", str(gecici_yol),
            "--add-data", f"{staging};kaynak",
        ]
        if ico.is_file():
            komut += ["--icon", str(ico), "--add-data", f"{ico};."]
        komut.append(str(kaynak / "kurulum" / "sihirbaz.py"))
        r = subprocess.run(komut, cwd=str(kaynak), capture_output=True, text=True, encoding="utf-8", errors="replace",
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode != 0:
            raise RuntimeError(f"PyInstaller başarısız oldu:\n{(r.stderr or r.stdout)[-1500:]}")
    return cikti_klasor / f"{ad}.exe"


def sha256_yaz(cikti_klasor: Path, dosyalar: list[Path]) -> Path:
    satirlar = []
    for dosya in dosyalar:
        h = hashlib.sha256()
        with dosya.open("rb") as f:
            for parca in iter(lambda: f.read(65536), b""):
                h.update(parca)
        satirlar.append(f"{h.hexdigest()}  {dosya.name}")
    ozet = cikti_klasor / "SHA256SUMS.txt"
    ozet.write_text("\n".join(satirlar) + "\n", encoding="utf-8", newline="\n")
    return ozet


def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="paketle.py", description="Araçlar dağıtım paketlerini üretir.")
    p.add_argument("--zip", action="store_true", help="Taşınabilir ZIP arşivi üret")
    p.add_argument("--setup", action="store_true", help="Windows kurulum sihirbazı (.exe) derle")
    p.add_argument("--hepsi", action="store_true", help="ZIP + (Windows'ta) kurulum .exe + SHA256SUMS üret")
    p.add_argument("--cikti", type=Path, default=DIST, help="Çıktı klasörü (varsayılan: dist/)")
    a = p.parse_args(argv)
    if not (a.zip or a.setup or a.hepsi):
        a.zip = True
    uretilen: list[Path] = []
    if a.hepsi or a.zip:
        z = zip_paketle(a.cikti)
        uretilen.append(z)
        print(f"Taşınabilir ZIP hazır: {z} ({z.stat().st_size / 1024:.0f} KB)")
    if a.setup or (a.hepsi and os.name == "nt"):
        exe = setup_paketle(a.cikti)
        uretilen.append(exe)
        print(f"Windows kurulum sihirbazı hazır: {exe} ({exe.stat().st_size / (1024 * 1024):.1f} MB)")
    if uretilen:
        ozet = sha256_yaz(a.cikti, uretilen)
        print(f"Doğrulama özeti: {ozet}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
