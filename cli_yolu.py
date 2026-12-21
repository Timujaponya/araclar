"""Asistan CLI'larını bulur. Terminal profili çalıştırmaz, süreç PATH'ini değiştirmez."""
import os
import re
import time
from functools import lru_cache
from pathlib import Path

_WINDOWS = os.name == "nt"
_UZANTILAR = (".exe", ".cmd", ".bat", ".com")


def _kayit_yollari():
    """Başlat menüsünden açılan süreç CLI kurulumundan eski bir PATH devralmış olabilir."""
    import winreg

    for kok, anahtar in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                         (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(kok, anahtar) as k:
                deger = winreg.QueryValueEx(k, "Path")[0]
                if isinstance(deger, str):
                    yield from winreg.ExpandEnvironmentStrings(deger).split(";")
        except OSError:
            continue


def _codex_paketi():
    """Store paketinde GUI ile aynı adı taşıyan CLI yalnızca resources altında."""
    import winreg

    depo = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, depo) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                ad = winreg.EnumKey(k, i)
                if not (ad.startswith("OpenAI.Codex_") and ad.endswith("__2p2nqsd0c76g0")):
                    continue
                with winreg.OpenKey(k, ad) as paket:
                    kok = winreg.QueryValueEx(paket, "PackageRootFolder")[0]
                    if isinstance(kok, str):
                        yield Path(kok) / "app/resources"
    except OSError:
        return


def _klasorler(komut, yol_listesi):
    yield from yol_listesi.split(os.pathsep)
    if _WINDOWS:
        yield from _kayit_yollari()

    ev = Path.home()
    yield ev / ".local/bin"
    yield ev / ".cargo/bin"
    yield ev / ".bun/bin"
    yield ev / ".volta/bin"
    if komut == "claude":
        yield ev / ".claude/local"
    if komut == "opencode":
        yield ev / ".opencode/bin"
    prefix = os.environ.get("NPM_CONFIG_PREFIX") or os.environ.get("npm_config_prefix")
    if prefix:
        yield Path(prefix) if _WINDOWS else Path(prefix) / "bin"
    if _WINDOWS:
        yerel = Path(os.environ.get("LOCALAPPDATA", ev / "AppData/Local"))
        ozel = {"codex": "Programs/OpenAI/Codex/bin", "agy": "agy/bin", "ollama": "Programs/Ollama"}
        if komut in ozel:
            yield yerel / ozel[komut]
        yield Path(os.environ.get("APPDATA", ev / "AppData/Roaming")) / "npm"
        yield yerel / "Microsoft/WinGet/Links"
        yield yerel / "Volta/bin"
        yield yerel / "pnpm"
        yield ev / "scoop/shims"
        yield Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "nodejs"
        if komut == "codex":
            yield from _codex_paketi()
    else:
        yield ev / ".npm-global/bin"
        yield ev / ".local/share/pnpm"
        yield "/opt/homebrew/bin"
        yield "/usr/local/bin"
        yield "/usr/bin"
        yield "/bin"
        nvm = Path(os.environ.get("NVM_DIR", ev / ".nvm"))
        if nvm.is_absolute():
            try:
                dizinler = (nvm / "versions/node").glob("v*/bin")
                yield from sorted(dizinler, key=lambda p: tuple(map(int, re.findall(r"\d+", p.parent.name))), reverse=True)
            except OSError:
                pass


def _uygun(yol):
    if _WINDOWS and yol.suffix.lower() not in _UZANTILAR:
        return False
    if not yol.is_absolute() or not os.path.isfile(yol) or not os.access(yol, os.X_OK):
        return False
    # Örneğin Codex.exe ve Claude.exe birer masaüstü uygulaması da olabilir.
    if _WINDOWS and yol.suffix.lower() == ".exe":
        try:
            with yol.open("rb") as f:
                if f.read(2) == b"MZ":
                    f.seek(60)
                    baslik = int.from_bytes(f.read(4), "little")
                    f.seek(baslik)
                    if f.read(4) == b"PE\0\0":
                        f.seek(baslik + 24 + 68)  # PE32/PE32+ OptionalHeader.Subsystem
                        return f.read(2) != b"\x02\x00"  # WINDOWS_GUI
        except OSError:
            pass  # Windows uygulama yürütme diğer adları okunamayabilir.
    return True


def cli_yolu(komut):
    """Açık seçim, PATH, ardından bilinen kurulumlar. Göreli yolları asla projeden çözme."""
    if not komut:
        return None
    komut = os.fspath(komut)
    if os.path.isabs(komut):
        return komut if _uygun(Path(komut)) else None
    if Path(komut).name != komut:
        return None
    secim = os.environ.get(f"ARACLAR_{komut.upper()}_YOLU", "").strip().strip('"')
    if secim:
        return secim if _uygun(Path(secim)) else None
    anahtar = (komut, os.environ.get("PATH", ""), int(time.monotonic() // 10))
    yol = _ara(*anahtar)
    if yol and not os.path.isfile(yol):
        taramayi_yenile()
        return _ara(*anahtar)
    return yol


def taramayi_yenile():
    """Ayarlar ve doktor, son tarama çok yeni olsa da kurulumu tekrar denetler."""
    _ara.cache_clear()


@lru_cache(maxsize=64)
def _ara(komut, yol_listesi, zaman):
    # Görev ve kota döngülerinde her turda bütün diski ve kayıt defterini sorgulama.
    adlar = [komut + u for u in _UZANTILAR] if _WINDOWS and not Path(komut).suffix else [komut]
    gorulen = set()
    for ham in _klasorler(komut, yol_listesi):
        klasor = Path(str(ham).strip().strip('"'))
        if not klasor.is_absolute() or klasor in gorulen:
            continue
        gorulen.add(klasor)
        for ad in adlar:
            yol = klasor / ad
            if _uygun(yol):
                return str(yol)
    return None


def bulunamadi(komut):
    if os.path.isabs(komut):
        return f"{komut} bulunamadı. Kurulumu ve PATH ayarını kontrol et."
    return f"{komut} CLI bulunamadı. Kurulumu kontrol et veya ARACLAR_{komut.upper()}_YOLU ile tam dosya yolunu belirt."


def calistirici(komut):
    yol = cli_yolu(komut)
    if not yol:
        raise RuntimeError(bulunamadi(komut))
    return yol


def cli_ortami(yol, ek=None):
    """npm başlatıcısı veya /usr/bin/env node, güncel PATH'teki Node.js'ye ulaşabilsin."""
    ortam = {**os.environ, **(ek or {})}
    if not _WINDOWS or Path(yol).suffix.lower() in (".cmd", ".bat"):
        node = cli_yolu("node")
        if node:
            klasor = str(Path(node).parent)
            if klasor not in ortam.get("PATH", "").split(os.pathsep):
                ortam["PATH"] = os.pathsep.join(filter(None, [ortam.get("PATH"), klasor]))
    return ortam
