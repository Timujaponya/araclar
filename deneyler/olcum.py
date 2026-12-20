"""Araçlar temel işlemlerinin gerçek süre, bellek ve paket boyutu ölçümü (Y98 · Y99 · Y100)."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile
import time
import tracemalloc

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))

from pencere import merkez, yardimci  # noqa: E402


def paket_boyutu(kok: Path) -> int:
    toplam = 0
    for alt in ("pencere", "pano", "bakim", "devir", "asistanlar"):
        d = kok / alt
        if d.is_dir():
            toplam += sum(f.stat().st_size for f in d.rglob("*") if f.is_file() and "__pycache__" not in f.parts)
    for ad in ("araclar.py", "ortak_menu.py", "baglanti.py", "kur.py"):
        if (kok / ad).is_file():
            toplam += (kok / ad).stat().st_size
    return toplam


def olc() -> dict:
    sonuclar = {}

    # 1. Merkez soğuk açılış + acilis()
    tracemalloc.start()
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        m = merkez.Merkez(Path(tmp))
        m.acilis()
        m.kapat()
    sonuclar["acilis_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    _, tepe = tracemalloc.get_traced_memory()
    sonuclar["acilis_tepe_kb"] = round(tepe / 1024, 1)
    tracemalloc.stop()

    # 2. Büyük fark hesaplama (2000 satır)
    eski = "\n".join(f"satir {i} = {i * 2}" for i in range(2000))
    yeni = "\n".join(f"satir {i} = {i * 3 if i % 10 == 0 else i * 2}" for i in range(2000))
    t0 = time.perf_counter()
    merkez.fark_satirlari(eski, yeni)
    sonuclar["fark_2000_ms"] = round((time.perf_counter() - t0) * 1000, 2)

    # 3. 5000 satırlık metinde sır tarama / maskeleme
    metin = "\n".join(f"satir {i} token=abc1234567890" if i % 250 == 0 else f"normal kod satiri {i}" for i in range(5000))
    t0 = time.perf_counter()
    yardimci.sir_maskele(metin)
    sonuclar["sir_tarama_5000_ms"] = round((time.perf_counter() - t0) * 1000, 2)

    # 4. 5000 mesajda SQLite LIKE tam metin arama
    with tempfile.TemporaryDirectory() as tmp:
        m = merkez.Merkez(Path(tmp))
        with m.db:
            no = m.db.execute("INSERT INTO sohbet(yol, baslik) VALUES (?,?)", (tmp, "Deneme")).lastrowid
            m.db.executemany(
                "INSERT INTO tur(sohbet, ajan, model, mesaj, yanit, durum) VALUES (?,?,?,?,?,?)",
                [(no, "claude", "v", f"mesaj {i}", "aradigimiz_ozel_hata" if i == 4990 else f"yanit {i}", "tamam")
                 for i in range(5000)],
            )
        t0 = time.perf_counter()
        m.ara("aradigimiz_ozel_hata")
        sonuclar["tam_metin_arama_5000_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        m.kapat()

    # 5. Paket boyutu ve ortam
    sonuclar["kaynak_paket_kb"] = round(paket_boyutu(KOK) / 1024, 1)
    sonuclar["rustc_kurulu"] = bool(shutil.which("rustc"))
    sonuclar["cargo_kurulu"] = bool(shutil.which("cargo"))

    islemler = {k: sonuclar[k] for k in ("acilis_ms", "fark_2000_ms", "sir_tarama_5000_ms", "tam_metin_arama_5000_ms")}
    sonuclar["en_yavas_islem"] = max(islemler, key=islemler.get)
    return sonuclar


if __name__ == "__main__":
    print(json.dumps(olc(), ensure_ascii=False, indent=2))
