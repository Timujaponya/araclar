"""Yerel sohbet yedeği ve salt okunur kurtarma. python -m pencere.kayit --help"""
import argparse
import json
import shutil
import sqlite3
import tempfile
import uuid
import zipfile
from contextlib import closing
from pathlib import Path


SEMA_SURUMU = 3
BEKLEYEN = "yuklenecek-yedek.zip"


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


def yukleme_ayir(klasor, zip_yolu):
    """Yedeği geçici klasörde denetler, geçerliyse sonraki açılış için ayırır; içindeki sohbet sayısını döndürür."""
    with tempfile.TemporaryDirectory(prefix="araclar-sina-") as tmp:
        db = Path(tmp) / "sohbetler.sqlite3"
        tasinabilir_yedek_yukle(zip_yolu, db)
        with oku(db) as kaynak:
            sayi = kaynak.execute("SELECT count(*) FROM sohbet").fetchone()[0]
    gecici = klasor / (BEKLEYEN + ".gecici")
    shutil.copyfile(zip_yolu, gecici)
    gecici.replace(klasor / BEKLEYEN)
    return sayi


def bekleyeni_yukle(klasor, pano_ayar):
    """Pencere açılırken, veritabanına dokunulmadan önce çağrılır. Var olan kayıtların yedeğini önce alır."""
    zip_yolu, db_yolu = klasor / BEKLEYEN, klasor / "sohbetler.sqlite3"
    if not zip_yolu.is_file():
        return None
    onceki = None
    if db_yolu.is_file():
        with oku(db_yolu) as db:
            onceki = yedekle(db, db_yolu)
    if pano_ayar.is_file():
        shutil.copyfile(pano_ayar, pano_ayar.with_name("projeler-yedek.json"))
    with tempfile.TemporaryDirectory(prefix="araclar-yukle-") as tmp:
        yeni = Path(tmp) / "sohbetler.sqlite3"
        tasinabilir_yedek_yukle(zip_yolu, yeni, pano_ayar, Path(tmp) / "kartlar")
        with oku(yeni) as kaynak, closing(sqlite3.connect(db_yolu)) as hedef:
            kaynak.backup(hedef)
        _kartlari_yukle(Path(tmp) / "kartlar", pano_ayar)
    zip_yolu.unlink()
    return onceki


def _kartlari_yukle(kaynak, pano_ayar):
    """Aynı adlı proje bu bilgisayarda varsa eksik devir kartlarını ekler. Var olan kart değişmez."""
    from devir import devir as devir_araci
    from pano import cekirdek
    try:
        projeler = cekirdek.projeleri_oku(pano_ayar)
    except cekirdek.Hata:
        return
    for p in projeler:
        yerel = p.yerel
        dizin = kaynak / Path(p.yol).name
        if not yerel or not Path(yerel).is_dir() or not dizin.is_dir():
            continue
        try:
            kayit = devir_araci.kayit_klasoru(Path(yerel))
        except (devir_araci.Hata, OSError):
            continue
        for f in dizin.rglob("*"):
            hedef = kayit / f.relative_to(dizin)
            if f.is_file() and not hedef.exists():
                hedef.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, hedef)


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


def tasinabilir_yedek_al(db_yolu: Path, hedef_zip: Path, pano_ayar: Path | None = None,
                         proje_kokleri: list[Path] | None = None) -> dict:
    """Ayarları, sohbetleri ve devir kartlarını doğrulanmış tek ZIP yedeğine paketler (C92)."""
    import hashlib
    from devir import devir as devir_araci

    db_yolu = Path(db_yolu)
    hedef_zip = Path(hedef_zip)
    hedef_zip.parent.mkdir(parents=True, exist_ok=True)
    ozetler = {}

    with tempfile.TemporaryDirectory(prefix="araclar-yedek-") as tmp:
        tmp_p = Path(tmp)
        kopya_db = tmp_p / "sohbetler.sqlite3"
        with oku(db_yolu) as kaynak, closing(sqlite3.connect(kopya_db)) as hedef:
            kaynak.backup(hedef)
            dogrula(hedef)
        with zipfile.ZipFile(hedef_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            def ekle(dosya: Path, arsiv_adi: str):
                veri = dosya.read_bytes()
                zf.writestr(arsiv_adi, veri)
                ozetler[arsiv_adi] = hashlib.sha256(veri).hexdigest()

            ekle(kopya_db, "sohbetler.sqlite3")
            if pano_ayar and Path(pano_ayar).is_file():
                ekle(Path(pano_ayar), "projeler.json")
            for kok in (proje_kokleri or []):
                try:
                    kayit_d = devir_araci.kayit_klasoru(Path(kok))
                except Exception:
                    continue
                if kayit_d.is_dir():
                    for f in sorted(kayit_d.rglob("*")):
                        if f.is_file():
                            rel = f.relative_to(kayit_d).as_posix()
                            ekle(f, f"devir/{Path(kok).name}/{rel}")
            manifest = {"surum": SEMA_SURUMU, "dosyalar": ozetler}
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return {"hedef": str(hedef_zip), "dosya_sayisi": len(ozetler), "surum": SEMA_SURUMU}


def tasinabilir_yedek_yukle(zip_yolu: Path, hedef_db: Path, hedef_pano_ayar: Path | None = None,
                            hedef_devir_kok: Path | None = None) -> dict:
    """Tek ZIP yedeğini bütünlük ve şema denetimi yaptıktan sonra geri yükler (C92)."""
    import hashlib

    with tempfile.TemporaryDirectory(prefix="araclar-yukle-") as tmp:
        tmp_p = Path(tmp)
        with zipfile.ZipFile(zip_yolu, "r") as zf:
            if "manifest.json" not in zf.namelist():
                raise ValueError("Geçersiz yedek: manifest.json yok.")
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            if manifest.get("surum", 0) > SEMA_SURUMU:
                raise ValueError("Yedek daha yeni bir şema sürümüne ait.")
            for ad, beklenen_ozet in manifest.get("dosyalar", {}).items():
                if ad not in ("sohbetler.sqlite3", "projeler.json") and not ad.startswith("devir/") or ".." in Path(ad).parts or "\\" in ad or ":" in ad:
                    raise ValueError(f"Yedekte beklenmeyen dosya: {ad}")
                veri = zf.read(ad)
                if hashlib.sha256(veri).hexdigest() != beklenen_ozet:
                    raise ValueError(f"Yedek bütünlüğü bozulmuş: {ad}")
                hedef = tmp_p / ad
                hedef.parent.mkdir(parents=True, exist_ok=True)
                hedef.write_bytes(veri)
        gecici_db = tmp_p / "sohbetler.sqlite3"
        if not gecici_db.is_file():
            raise ValueError("Yedekte sohbetler.sqlite3 bulunamadı.")
        with oku(gecici_db) as db:
            dogrula(db)
        Path(hedef_db).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(gecici_db, hedef_db)
        if hedef_pano_ayar and (tmp_p / "projeler.json").is_file():
            Path(hedef_pano_ayar).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(tmp_p / "projeler.json", hedef_pano_ayar)
        if hedef_devir_kok and (tmp_p / "devir").is_dir():
            for f in (tmp_p / "devir").rglob("*"):
                if f.is_file():
                    hedef = Path(hedef_devir_kok) / f.relative_to(tmp_p / "devir")
                    hedef.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, hedef)
    return {"yuklenen": len(manifest.get("dosyalar", {})), "surum": manifest.get("surum")}
