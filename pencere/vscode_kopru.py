"""VS Code köprüsü: dosya/satır/fark açma ve yerel eklenti bağlantısı (C100)."""
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess


def vscode_bul() -> str | None:
    """Bilgisayarda VS Code CLI (`code` / `code.cmd`) yolunu bulur."""
    for ad in ("code", "code.cmd", "code-insiders"):
        yol = shutil.which(ad)
        if yol:
            return yol
    return None


def dosya_ac_komutu(dosya: str | Path, satir: int = 1, sutun: int = 1) -> list[str]:
    cli = vscode_bul() or "code"
    return [cli, "--reuse-window", "--goto", f"{Path(dosya).resolve()}:{max(1, int(satir))}:{max(1, int(sutun))}"]


def fark_ac_komutu(eski: str | Path, yeni: str | Path) -> list[str]:
    cli = vscode_bul() or "code"
    return [cli, "--reuse-window", "--diff", str(Path(eski).resolve()), str(Path(yeni).resolve())]


def _calistir(komut: list[str]) -> bool:
    if not vscode_bul():
        return False
    if any(set(k) & set('&|<>^%"!\n') for k in komut[1:]):  # code.cmd'yi cmd açar; bu işaretler komut sayılabilir
        raise ValueError("dosya adında desteklenmeyen işaret var")
    from baglanti import gizli_surec_secenekleri
    r = subprocess.run(komut, stdin=subprocess.DEVNULL, capture_output=True, timeout=10,
                       **gizli_surec_secenekleri(alt_surec=True))
    return r.returncode == 0


def dosya_ac(dosya: str | Path, satir: int = 1, sutun: int = 1) -> bool:
    return _calistir(dosya_ac_komutu(dosya, satir, sutun))


def fark_ac(eski: str | Path, yeni: str | Path) -> bool:
    return _calistir(fark_ac_komutu(eski, yeni))
