"""Yerel sohbet yedeği ve salt okunur kurtarma. python -m pencere.kayit --help"""
import argparse
import json
import sqlite3
import tempfile
import uuid
from contextlib import closing
from pathlib import Path


SEMA_SURUMU = 3


def sema_uyum_kontrol(db):
    """Kayıt şeması sürümünü kontrol eder; yeni sürümden gelen DB'yi reddeder (Y96 · C94)."""
    surum = db.execute("PRAGMA user_version").fetchone()[0]
    if surum > SEMA_SURUMU:
        raise ValueError(f"Kayıt şeması (v{surum}) bu sürümden (v{SEMA_SURUMU}) daha yeni. Önce Araçlar'ı güncelle.")
    return surum


def sema_damgala(db):
    db.execute(f"PRAGMA user_version = {SEMA_SURUMU}")


def dogrula(db):
    if db.execute("PRAGMA integrity_check").fetchall()[0][0] != "ok":
        raise ValueError("Yedek bütünlük denetiminden geçmedi.")
    db.execute("SELECT id, yol, baslik FROM sohbet LIMIT 0")
    db.execute("SELECT id, sohbet, mesaj, yanit FROM tur LIMIT 0")


def yedekle(db, yol):
    hedef = yol.with_name(f"sohbet-yedek-{uuid.uuid4().hex}.sqlite3")
    try:
        with closing(sqlite3.connect(hedef)) as kopya:
            db.backup(kopya)
            dogrula(kopya)
    except Exception:
        hedef.unlink(missing_ok=True)
        raise
    return hedef


def oku(yol):
    db = sqlite3.connect(yol.resolve().as_uri() + "?mode=ro", uri=True)
    db.execute("PRAGMA trusted_schema=OFF")
    return closing(db)


def sina(yol):
    with tempfile.TemporaryDirectory() as dizin, oku(yol) as kaynak:
        with closing(sqlite3.connect(Path(dizin) / "deneme.sqlite3")) as hedef:
            kaynak.backup(hedef)
            dogrula(hedef)
            return hedef.execute("SELECT count(*) FROM sohbet").fetchone()[0]


def kurtar(yol, hedef):
    sayi = atlanan = 0
    with oku(yol) as db:
        db.row_factory = sqlite3.Row
        ids = db.execute("SELECT id FROM sohbet")
        with hedef.open("x", encoding="utf-8") as f:
            for (no,) in ids:
                try:
                    satir = dict(db.execute("SELECT id,yol,baslik FROM sohbet WHERE id=?", (no,)).fetchone())
                    satir["turlar"] = [dict(t) for t in db.execute(
                        "SELECT ajan,mesaj,yanit,durum FROM tur WHERE sohbet=? ORDER BY id", (no,))]
                    metin = json.dumps(satir, ensure_ascii=False)
                except (sqlite3.Error, TypeError, UnicodeError):
                    atlanan += 1
                    continue
                f.write(metin + "\n")
                sayi += 1
    return sayi, atlanan


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kaynak", type=Path)
    p.add_argument("--kurtar", type=Path, help="Okunabilen konuşmaları yeni JSONL dosyasına yaz")
    a = p.parse_args()
    try:
        if a.kurtar:
            n, hata = kurtar(a.kaynak, a.kurtar)
            print(f"{n} sohbet çıkarıldı, {hata} atlandı.")
        else:
            print(f"Deneme başarılı. {sina(a.kaynak)} sohbet okunabiliyor.")
    except (OSError, sqlite3.Error, ValueError) as hata:
        p.error(str(hata))
