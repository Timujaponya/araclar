"""Otomatik mod komutları için yalıtılmış kum havuzu çalıştırıcısı (C47)."""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import tempfile

_YASAK_KOMUT = re.compile(
    r"(?i)(\brm\s+-rf\s+[/\\]|\bformat\b|\bmkfs\b|\bdd\s+if=|\bshutdown\b|\breboot\b|\breg\s+delete\b|\bpowershell.*-enc\b|"
    r"\bcurl\s+.*\|\s*(sh|bash)\b|\bwget\s+.*\|\s*(sh|bash)\b|\bgit\s+push\s+.*--force\b)"
)
_HASSAS_ORTAM = re.compile(r"(?i)(token|secret|password|passwd|api_?key|auth|credential|cookie|private_key)")


class KumHavuzuHatasi(Exception):
    pass


def komut_guvenli_mi(komut: str, kok: Path) -> tuple[bool, str]:
    """Otomatik modda çalışacak komutu politika açısından denetler."""
    metin = (komut or "").strip()
    if not metin:
        return False, "Boş komut çalıştırılamaz."
    if _YASAK_KOMUT.search(metin):
        return False, "Yıkıcı veya dış kabuk aktaran komut kum havuzunda engellendi."
    if ".." in metin and re.search(r"(?:^|\s)(?:\.\.[/\\]){2,}", metin):
        return False, "Proje klasörü dışına üst dizin erişimi engellendi."
    return True, ""


def temiz_ortam(gecici: Path) -> dict[str, str]:
    """Sır içeren ortam değişkenlerini ayıklayıp geçici HOME/TMP atar."""
    ortam = {k: v for k, v in os.environ.items() if not _HASSAS_ORTAM.search(k)}
    ortam["HOME"] = str(gecici)
    ortam["USERPROFILE"] = str(gecici)
    ortam["TMP"] = str(gecici)
    ortam["TEMP"] = str(gecici)
    ortam["ARACLAR_KUM_HAVUZU"] = "1"
    return ortam


def calistir(args: list[str], kok: Path, zaman_asimi: int = 30) -> dict:
    """Komutu proje klasöründe temiz ortam ve zaman aşımıyla çalıştırır."""
    komut_metni = " ".join(args)
    ok, neden = komut_guvenli_mi(komut_metni, Path(kok))
    if not ok:
        raise KumHavuzuHatasi(neden)
    with tempfile.TemporaryDirectory(prefix="araclar-sandbox-") as tmp:
        r = subprocess.run(
            args,
            cwd=str(Path(kok).resolve()),
            env=temiz_ortam(Path(tmp)),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=zaman_asimi,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    return {"kod": r.returncode, "cikti": r.stdout, "hata": r.stderr}
