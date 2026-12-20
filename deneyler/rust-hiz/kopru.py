"""Rust fark ikilisi varsa onu, yoksa Python `fark_satirlari` işlevini kullanan köprü (Y99)."""
from __future__ import annotations

from pathlib import Path
import subprocess

from pencere import merkez

IKILI = Path(__file__).resolve().parent / "target" / "release" / ("araclar-fark.exe" if Path("C:/").exists() else "araclar-fark")


def hizli_fark(eski: str, yeni: str) -> dict:
    """Derlenmiş Rust ikilisi varsa onu çalıştırır, yoksa Python uygulamasına düşer."""
    if IKILI.is_file():
        r = subprocess.run(
            [str(IKILI)],
            input=(eski + "\0" + yeni).encode("utf-8"),
            capture_output=True,
            timeout=15,
        )
        if r.returncode == 0:
            satirlar = []
            for idx, s in enumerate(r.stdout.decode("utf-8", "replace").splitlines(), 1):
                im, _, metin = s.partition("\t")
                satirlar.append([idx, im or " ", metin])
            return {"motor": "rust", "satirlar": satirlar}
    return {"motor": "python", "satirlar": merkez.fark_satirlari(eski, yeni)}
