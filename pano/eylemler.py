"""
Panodan tetiklenen eylemler: klasörü başka araçta açma, fetch, onaylı temizlik, depo tarama.

Komut kuran işlevler (…_komutu) saf ve test edilebilir; çalıştırma `baslat` ile ayrı süreçte olur.
Yazan git işlemi yalnızca `temizle`'de var ve yalnızca kullanıcının seçip onayladığı adaylar için
güvenli biçimde çalışır: `git worktree remove` (değişiklik varsa reddeder) ve `git branch -d`
(birleşmemişse reddeder). --force kullanılmaz.
"""
from __future__ import annotations

import glob
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import cekirdek as c

WIN_CMD = "/mnt/c/Windows/System32/cmd.exe"
WIN_EXPLORER = "/mnt/c/Windows/explorer.exe"


# --- yol biçimleri -----------------------------------------------------------

def windows_bicimi(yol: str) -> str:
    """Windows programlarına verilecek yol: 'C:\\a\\b' (WSL'de Linux yolu için \\\\wsl.localhost\\...)."""
    if w := c.windows_yolu(yol):
        return w.replace("/", "\\")
    if c.POSIX:
        try:
            return subprocess.run(["wslpath", "-w", yol], capture_output=True, text=True, timeout=10).stdout.strip() or yol
        except (OSError, subprocess.TimeoutExpired):
            return yol
    return yol.replace("/", "\\")


# --- açma komutları ----------------------------------------------------------

def gezgin_komutu(yol: str, wsl: bool = c.WSL, posix: bool = c.POSIX) -> list[str]:
    if not posix:
        return ["explorer.exe", windows_bicimi(yol)]
    if wsl:
        return [WIN_EXPLORER, windows_bicimi(yol)]
    return ["xdg-open", yol]


def vscode_komutu(yol: str, wsl: bool = c.WSL, posix: bool = c.POSIX) -> list[str]:
    if not posix:
        code = shutil.which("code")
        if not code:
            raise c.Hata("VS Code bulunamadı ('code' PATH'te değil)")
        return [code, windows_bicimi(yol)]
    if wsl:  # Windows'taki VS Code'u Windows yoluyla aç (Windows PATH WSL'e aktarılmıyor olabilir)
        return [WIN_CMD, "/c", "code", windows_bicimi(yol)]
    code = shutil.which("code")
    if not code:
        raise c.Hata("VS Code bulunamadı ('code' PATH'te değil)")
    return [code, yol]


def wt_yolu(wsl: bool = c.WSL, posix: bool = c.POSIX) -> str | None:
    if not posix:
        return shutil.which("wt")
    if wsl:
        for aday in glob.glob("/mnt/c/Users/*/AppData/Local/Microsoft/WindowsApps/wt.exe"):
            return aday
    return None


def terminal_komutu(yol: str, wsl: bool = c.WSL, posix: bool = c.POSIX, wt: str | None = None) -> list[str]:
    """Seçili klasörde yeni terminal sekmesi: Windows Terminal varsa onda (WSL'den: WSL sekmesi)."""
    wt = wt if wt is not None else wt_yolu(wsl, posix)
    if not posix:
        if wt:
            return [wt, "-w", "0", "nt", "-d", windows_bicimi(yol)]
        return ["cmd.exe", "/c", "start", "", "powershell.exe", "-NoExit", "-Command",
                f"Set-Location -LiteralPath '{windows_bicimi(yol)}'"]
    if wsl:
        if not wt:
            raise c.Hata("Windows Terminal (wt.exe) bulunamadı")
        return [wt, "-w", "0", "nt", "wsl.exe", "--cd", yol]
    for t in ("x-terminal-emulator", "gnome-terminal", "konsole"):
        if bulunan := shutil.which(t):
            return [bulunan, f"--working-directory={yol}"]
    raise c.Hata("terminal programı bulunamadı")


def godot_yolu(wsl: bool = c.WSL, posix: bool = c.POSIX) -> str | None:
    """GODOT ortam değişkeni > PATH'teki godot > Windows'ta %LOCALAPPDATA%\\Programs\\Godot altındaki en yeni sürüm."""
    if ozel := os.environ.get("GODOT"):
        return ozel
    for ad in ("godot", "godot4", "godot-mono"):
        if bulunan := shutil.which(ad):
            return bulunan
    if not posix:
        kok = os.environ.get("LOCALAPPDATA", "")
        desen = os.path.join(kok, "Programs", "Godot", "*", "Godot*.exe")
    elif wsl:
        desen = "/mnt/c/Users/*/AppData/Local/Programs/Godot/*/Godot*.exe"
    else:
        return None
    adaylar = [a for a in glob.glob(desen) if "console" not in Path(a).name.lower()]
    return max(adaylar, key=os.path.getmtime) if adaylar else None


def godot_projesi(yol: str) -> bool:
    return (Path(yol) / "project.godot").is_file()


def godot_komutu(yol: str, exe: str | None = None, wsl: bool = c.WSL) -> list[str]:
    if not godot_projesi(yol):
        raise c.Hata("bu klasörde project.godot yok")
    exe = exe or godot_yolu()
    if not exe:
        raise c.Hata("Godot bulunamadı (GODOT ortam değişkenine exe yolunu ver)")
    hedef = windows_bicimi(yol) if (exe.lower().endswith(".exe") and (wsl or not c.POSIX)) else yol
    return [exe, "--editor", "--path", hedef]


def baslat(argv: list[str]) -> None:
    """GUI programını ayrı süreçte başlat; pano beklemez."""
    secenek: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        secenek["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        secenek["start_new_session"] = True
        if argv and argv[0].startswith("/mnt/c/"):
            secenek["cwd"] = "/mnt/c"  # cmd.exe UNC çalışma klasörüne itiraz eder
    try:
        subprocess.Popen(argv, **secenek)
    except OSError as e:
        raise c.Hata(f"başlatılamadı: {argv[0]} ({e})") from e


# --- fetch -------------------------------------------------------------------

def fetch(kok: str) -> str:
    """Uzak depoları günceller (yerel dallara dokunmaz). Parola sormaz; gerekiyorsa hata verir."""
    if not c.git(kok, "remote", hata_yok=True).strip():
        return "uzak depo yok"
    ortam = {**os.environ, **c.git_ortami(Path(kok)), "GIT_TERMINAL_PROMPT": "0"}
    try:
        r = subprocess.run(["git", "-C", kok, "fetch", "--all", "--quiet"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=ortam, timeout=120,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as e:
        raise c.Hata("fetch 2 dakikada bitmedi") from e
    if r.returncode != 0:
        raise c.Hata(f"fetch başarısız: {r.stderr.strip()[:300]}")
    return "uzak depolar güncellendi"


# --- temizlik ----------------------------------------------------------------

@dataclass
class Aday:
    tur: str  # "worktree" | "dal"
    dal: str
    yol: str = ""  # worktree için (yerel biçim)
    ham_yol: str = ""  # git'e verilecek biçim
    uygun: bool = True
    neden: str = ""  # uygun değilse
    gorunen: str = ""  # worktree'nin kısa adı (claude · x)

    @property
    def etiket(self) -> str:
        if self.tur == "worktree":
            return f"worktree {self.gorunen or self.yol} + dal {self.dal}"
        return f"dal {self.dal}"


def temizlik_adaylari(oz: c.ProjeOzeti, dallar: list[c.Dal] | None = None) -> list[Aday]:
    """Ana dala tamamen girmiş worktree'ler ve dallar. Uygun olmayanlar nedeniyle birlikte döner."""
    kok = oz.proje.yerel or ""
    sonuc: list[Aday] = []
    wt_dallari = {w.dal for w in oz.worktreeler if w.dal}
    for w in oz.worktreeler:
        if c.ayni_yol(w.yol, kok) or not w.dal or w.dal == oz.ana or not w.ana_birlesti:
            continue
        a = Aday("worktree", w.dal, w.yol, w.ham_yol or w.yol, gorunen=c.kisa_ad(w.yol, kok))
        if not w.erisilebilir:
            a.uygun, a.neden = False, "klasör yok: lazygit'te worktree'yi kaldır ya da 'git worktree prune'"
        elif not w.yerli:
            ortam = "Windows" if c.POSIX else "WSL"
            a.uygun, a.neden = False, f"{ortam} git'i açmış: {ortam} tarafındaki panodan temizle"
        elif w.kilitli:
            a.uygun, a.neden = False, "kilitli"
        elif not w.durum or w.durum.degisen:
            a.uygun, a.neden = False, f"{w.durum.degisen if w.durum else '?'} commit edilmemiş değişiklik var"
        sonuc.append(a)
    if dallar is None:
        dallar = c.dallar(kok, oz.ana) if kok and oz.ana else []
    for d in dallar:
        if d.ad != oz.ana and d.birlesti and d.ad not in wt_dallari:
            sonuc.append(Aday("dal", d.ad))
    return sonuc


def temizle(kok: str, aday: Aday) -> str:
    if not aday.uygun:
        raise c.Hata(f"{aday.etiket}: {aday.neden}")
    if aday.tur == "worktree":
        c.git(kok, "worktree", "remove", aday.ham_yol)
    c.git(kok, "branch", "-d", aday.dal)
    return f"silindi: {aday.etiket}"


# --- depo tarama -------------------------------------------------------------

ATLA = {"node_modules", "__pycache__", "venv", ".venv", "AppData", "Library", "build", "dist", "target", ".godot"}


def depolari_tara(kok: str, derinlik: int = 3, atla: set[str] | list[str] | tuple[str, ...] | None = None) -> list[str]:
    """kok altında (derinlik kadar) ana git depolarını bulur; depo içine inmez. Ek atlanacak klasörler verilebilir (Y50)."""
    sonuc = []
    bas = Path(kok)
    if not bas.is_dir():
        raise c.Hata(f"klasör yok: {kok}")
    atlanacak = ATLA | {str(a).strip() for a in (atla or ()) if str(a).strip()}
    for klasor, altlar, _ in os.walk(bas):
        k = Path(klasor)
        seviye = len(k.relative_to(bas).parts)
        if (k / ".git").is_dir():
            sonuc.append(str(k))
            altlar[:] = []
            continue
        if seviye >= derinlik:
            altlar[:] = []
            continue
        altlar[:] = sorted(a for a in altlar if a not in atlanacak and not a.startswith("."))
    return sonuc
