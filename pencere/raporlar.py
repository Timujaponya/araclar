"""Terminalde salt okunur durum ve kullanım raporları."""
import argparse
import http.client
import json
import sqlite3
import sys
import threading
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .merkez import ADAPTORLER, Hata, Raporlar, kisa
from .sifrele import Kasa


def oku(klasor, komut, filtre):
    """Merkez oluşturma. İkinci Merkez çalışan turları yarım olarak işaretler."""
    islem = "is_durumu" if komut == "durum" else "kullanim"
    try:
        bilgi = json.loads((klasor / "pencere.json").read_text("utf-8"))
        port = bilgi["port"]
        if type(port) is not int or not 0 < port <= 65535:
            raise ValueError
        with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=3)) as b:
            b.request("POST", "/islem", json.dumps({"islem": islem, "veri": filtre}),
                      {"X-Anahtar": bilgi["anahtar"], "Content-Type": "application/json"})
            yanit = b.getresponse()
            sonuc = json.load(yanit)
            if yanit.status == 409:
                raise Hata("Önce Araçlar penceresinin kilidini aç.")
            if yanit.status == 200:
                return dict(sonuc["veri"], canli=True)
    except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException):
        pass

    dosya = klasor / "sohbetler.sqlite3"
    if not dosya.is_file():
        if komut == "durum":
            return dict(canli=False, aktif=[], testler=[], devirler=[])
        raise Hata("Henüz kayıt yok. İlk sohbet için araclar sohbet komutunu çalıştır.")
    with closing(sqlite3.connect(dosya.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if Kasa(db).kilitli:
            raise Hata("Kayıtlar kilitli. Araçlar penceresini açıp kilidi kaldır.")
        rapor = Raporlar(db, threading.RLock(), {})
        if komut == "durum":
            return rapor.durum(**filtre)
        # Eski kayıtları ana dosyada şema değişikliği yapmadan oku.
        alanlar = {r[1] for r in db.execute("PRAGMA table_info(tur)")}
        eksikler = [f"NULL AS {ad}" for ad in ("zaman", "sure", "girdi", "cikti", "usd") if ad not in alanlar]
        if "kopya" not in alanlar:
            eksikler.append("0 AS kopya")
        if eksikler:
            db.execute("CREATE TEMP VIEW tur AS SELECT *, " + ", ".join(eksikler) + " FROM main.tur")
        veri = rapor.kullanim(**filtre)
        veri["canli"] = False
        veri["durumlar"]["eksik"] += veri["durumlar"]["aktif"]
        veri["durumlar"]["aktif"] = 0
        return veri


def metin(komut, v):
    def asistan(ajan):
        return kisa(ajan) if ajan in ADAPTORLER else ajan or "Bilinmiyor"

    def tarih(sn):
        return datetime.fromtimestamp(sn).strftime("%d.%m %H.%M") if sn else "—"

    def ad(yol):
        return Path(yol).name or yol

    satir = ["ARAÇLAR  /  " + ("Canlı" if v["canli"] else "Çevrimdışı · son kayıtlar")]
    if komut == "durum":
        n = sum(x["hal"] == "bekliyor" for x in v["aktif"])
        if v["canli"]:
            satir.append(f"{n} onay bekliyor   ·   {len(v['aktif']) - n} çalışıyor   ·   {len(v['testler'])} test")
        else:
            satir.append("Canlı izlemek için araclar sohbet ile pencereyi aç.")
        if v["aktif"]:
            satir.append(f"İlk sohbeti aç → araclar sohbet --no {v['aktif'][0]['no']}")
        for x in v["aktif"]:
            hal = "ONAY" if x["hal"] == "bekliyor" else "AKTİF"
            satir.append(f"{hal:6} #{x['no']}  {asistan(x['ajan'])}  ·  {ad(x['yol'])}  ·  {tarih(x['zaman'])}")
        satir.extend(f"TEST    {ad(y)}" for y in v["testler"])
        if v["devirler"]:
            satir.append("Son kota devirleri")
            satir.extend(f"{tarih(x['zaman'])}  #{x['no']}  {ad(x['yol'])}  ·  {x['baslik']}" for x in v["devirler"])
    else:
        durum = v["durumlar"]
        satir.append(f"{v['toplam']} istek  ·  {v['sohbet']} sohbet  ·  {durum['tamam']} tamamlandı"
                     f"  ·  {durum['aktif']} aktif  ·  {durum['eksik']} eksik  ·  {durum['durdu']} durduruldu")
        for x in sorted(v["olcumler"], key=lambda x: -x["adet"]):
            token = f"{x['girdi'] + x['cikti']} token ({x['tokenli']}/{x['adet']})" if x["tokenli"] else "Token bilinmiyor"
            usd = f"{x['usd']:.5f} USD ({x['fiyatli']}/{x['adet']})" if x["fiyatli"] else "Ücret bilinmiyor"
            satir.append(f"{asistan(x['ajan'])} / {x['model']}  ·  {x['adet']} istek  ·  {token}  ·  {usd}")
        if v["tarihsiz"]:
            satir.append(f"{v['tarihsiz']} tarihsiz kayıt yalnızca tüm zamanlarda sayılır.")
        if v["kotalar"]:
            satir.append("Hesap kotaları · filtrelerden bağımsız")
        for ajan, kotalar in v["kotalar"].items():
            for k in kotalar:
                eskidi = k.get("yenilenme") and k["yenilenme"] <= time.time()
                kalan = "Yenilenme bekleniyor" if eskidi else f"Kalan %{100 - k['kullanilan']}"
                satir.append(f"{asistan(ajan)}  ·  {k['ad']}  ·  {kalan}  ·  Ölçüm {tarih(k['okundu'])}")
    return "\n".join("".join(c if c.isprintable() else " " for c in s) for s in satir)


def main(komut, args, klasor=None):
    durum = komut == "durum"
    p = argparse.ArgumentParser(prog=f"araclar {komut}", description=(
        "Çalışan işleri, onayları ve son kota devirlerini gösterir." if durum else
        "Kaydedilen istekleri, tokenları, maliyet tahminlerini ve hesap kotalarını gösterir."))
    p.add_argument("--json", action="store_true", help="Makine tarafından okunabilen JSON yaz")
    if durum:
        p.add_argument("--onay", action="store_true", help="Yalnızca onay bekleyen işleri göster")
        p.add_argument("--izle", action="store_true", help="Durumu 3 saniyede bir kontrol et, değişince yaz. Ctrl+C ile çık.")
    else:
        p.add_argument("--gun", type=int, default=0, choices=[0, 1, 7, 30, 90], help="0 tüm zamanlar, 1 bugün")
    p.add_argument("--ajan", default="", help="Asistan adı (ör. codex)")
    p.add_argument("--proje", type=Path, help="Proje klasörü, geçerli klasör için .")
    a = p.parse_args(args)
    filtre = dict(ajan=a.ajan.strip().lower(), yol=str(a.proje.resolve()) if a.proje else "")
    if durum:
        filtre = {k: v for k, v in dict(filtre, onay=a.onay).items() if v}
    else:
        filtre["gun"] = a.gun
    onceki = None
    try:
        while True:
            veri = oku(klasor or Path.home() / ".config" / "araclar", komut, filtre)
            if veri != onceki:
                print(json.dumps(veri, ensure_ascii=False) if a.json else metin(komut, veri), flush=True)
                onceki = veri
            if not durum or not a.izle:
                return 0
            time.sleep(3)
    except KeyboardInterrupt:
        return 130
    except (Hata, sqlite3.Error) as hata:
        print(str(hata) if isinstance(hata, Hata) else "Kayıt okunamadı. Güncel Araçlar penceresini açıp tekrar dene.",
              file=sys.stderr)
        return 1

