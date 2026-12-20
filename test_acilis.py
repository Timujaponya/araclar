"""Örnek projelerle yeni süreçten ilk sohbet verisine kadar geçen süre. python test_acilis.py"""
import json
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def olc(adet):
    with tempfile.TemporaryDirectory() as dizin:
        kok = Path(dizin)
        db = sqlite3.connect(kok / "sohbetler.sqlite3")
        try:
            db.execute("CREATE TABLE proje(yol TEXT PRIMARY KEY)")
            for i in range(adet):
                proje = kok / f"ornek-{i}"
                proje.mkdir()
                db.execute("INSERT INTO proje VALUES (?)", (str(proje),))
            db.commit()
        finally:
            db.close()
        basla = time.perf_counter()
        surec = subprocess.Popen([sys.executable, __file__, str(kok)], stdout=subprocess.PIPE, text=True)
        try:
            satir = surec.stdout.readline()
            sure = time.perf_counter() - basla
            if surec.wait(timeout=30) or json.loads(satir) != adet:
                raise RuntimeError("Örnek projeler yüklenemedi.")
            return sure
        finally:
            surec.stdout.close()
            if surec.poll() is None:
                surec.kill()
                surec.wait()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        for n in (1, 20, 100):
            print(f"{n} proje · {1000 * olc(n):.0f} ms")
    else:
        from pencere import merkez
        merkez.cekirdek.projeleri_oku = lambda: []
        m = merkez.Merkez(Path(sys.argv[1]))
        try:
            print(json.dumps(len(m.acilis()["projeler"])), flush=True)
        finally:
            m.kapat()
