"""Sohbetlerin çekirdeği: kayıt, çalışan turlar, izinler ve olay akışı. Yalnızca standart kütüphane.

Buradan çıkan her şey JSON'a çevrilebilir. Olaylar:
  {"tur": "liste"}                                   sohbet listesi değişti
  {"tur": "sohbet", "sohbet": no}                    sohbeti yeniden oku
  {"tur": "metin", "sohbet", "sira", "bas", "metin"} sıradaki ögeye metin ekle ("bas": ekten önceki uzunluk)
  {"tur": "oge", "sohbet", "sira", "oge"}            canlı turun ögesi eklendi ya da değişti
  {"tur": "kota", "ajan", "kotalar"}
"""
import base64
import difflib
import json
import queue
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from asistanlar import ADAPTORLER, MODLAR, BaglantiKoptu, KotaBitti, modlar, oturum_ac
from asistanlar.gecis import Sohbet
from pano import cekirdek

from . import gerial, isler, kayit
from .tarayici import AD as TARAYICI
from .tarayici import Tarayici

MOD_ACIKLAMA = {"planla": "Dosyaya dokunmaz, önce plan yazar", "sor": "Her değişiklik ve komuttan önce sorar",
                "duzenle": "Dosyaları değiştirir, komutları sorar", "otomatik": "Kendi ilerler, riskli adımda sorar"}
EK_SUTUNLAR = {"sohbet": ("ajan TEXT", "mod TEXT", "durumu TEXT", "zaman REAL"),
               "tur": ("ogeler TEXT", "once TEXT", "sonra TEXT", "istek TEXT")}
FARK_SATIRI = 400
ARAC_SURESI = 600  # skill ve MCP listeleri bu kadar süre yeniden sorulmaz
VARSAYILAN_AYAR = {"mod": "sor", "tarayici": False, "asistan": {}, "mcp": {}}
GIRIS_HATASI = re.compile(r"authenticat|not logged in|unauthorized|sign in", re.I)
INCELE = ("Bu projedeki commit edilmemiş değişiklikleri ikinci göz olarak incele. Hiçbir dosyayı değiştirme. "
          "Gerçek hataları ve riskleri dosya ve satırıyla, önem sırasına göre yaz. Sorun yoksa kısaca söyle.")


class Hata(Exception):
    """Kullanıcıya olduğu gibi gösterilecek ileti."""


def kisa(ajan):
    return ADAPTORLER[ajan].KISA or ADAPTORLER[ajan].BASLIK


def ajan_bul(ad):
    """Kayıttaki ad (eski pencerede görünen ad, yenide adaptör adı) → adaptör adı."""
    return ad if ad in ADAPTORLER else next((a for a, s in ADAPTORLER.items() if s.BASLIK == ad), ad)


def veritabani(yol):
    """Eski pencerenin tablolarını korur, eksik sütunları ekler."""
    db = sqlite3.connect(yol, check_same_thread=False)
    db.row_factory = sqlite3.Row
    try:
        tablolar = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "sohbet" in tablolar and (not {"taslak", "ayar", "proje"} <= tablolar or any(
                not {s.split()[0] for s in sutunlar} <= {r["name"] for r in db.execute(f"PRAGMA table_info({tablo})")}
                for tablo, sutunlar in EK_SUTUNLAR.items())):
            kayit.yedekle(db, Path(yol))
    except Exception:
        db.close()
        raise
    db.executescript("""
    CREATE TABLE IF NOT EXISTS taslak(ad TEXT PRIMARY KEY, metin TEXT, istek TEXT);
    CREATE TABLE IF NOT EXISTS proje(yol TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS ayar(ad TEXT PRIMARY KEY, deger TEXT);
    CREATE TABLE IF NOT EXISTS sohbet(id INTEGER PRIMARY KEY, yol TEXT, baslik TEXT);
    CREATE TABLE IF NOT EXISTS tur(id INTEGER PRIMARY KEY, sohbet INTEGER, ajan TEXT, model TEXT,
        mesaj TEXT, yanit TEXT DEFAULT '', durum TEXT DEFAULT 'yarım', oturum TEXT);
    CREATE INDEX IF NOT EXISTS tur_sohbet ON tur(sohbet,id);
    """)
    with db:
        for tablo, sutunlar in EK_SUTUNLAR.items():
            var = {r["name"] for r in db.execute(f"PRAGMA table_info({tablo})")}
            for sutun in sutunlar:
                if sutun.split()[0] not in var:
                    db.execute(f"ALTER TABLE {tablo} ADD COLUMN {sutun}")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS tur_istek ON tur(istek)")
    return db


# --- fark --------------------------------------------------------------------

def fark_satirlari(eski, yeni):
    """[[satır no, "+" | "-" | " " | "…", metin], ...]"""
    satirlar = []
    a, b = eski.splitlines(), yeni.splitlines()
    for n, grup in enumerate(difflib.SequenceMatcher(None, a, b, autojunk=False).get_grouped_opcodes(2)):
        if n:
            satirlar.append([None, "…", ""])
        for tur, a1, a2, b1, b2 in grup:
            if tur == "equal":
                satirlar += [[b1 + i + 1, " ", s] for i, s in enumerate(b[b1:b2])]
                continue
            satirlar += [[a1 + i + 1, "-", s] for i, s in enumerate(a[a1:a2])]
            satirlar += [[b1 + i + 1, "+", s] for i, s in enumerate(b[b1:b2])]
    return satirlar


def metin_farki(metin):
    """Asistanın verdiği fark metni (birleşik fark ya da +/- ile başlayan satırlar)."""
    satirlar, a, b = [], None, None
    for s in metin.splitlines():
        if s.startswith(("--- ", "+++ ")) and a is None:
            continue
        if m := re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", s):
            if satirlar:
                satirlar.append([None, "…", ""])
            a, b = int(m[1]), int(m[2])
            continue
        im = s[:1] if s[:1] in "+-" and s else " "
        satirlar.append([a if im == "-" else b, im, s[1:] if a is not None or im != " " else s])
        if a is not None:
            a, b = a + (im != "+"), b + (im != "-")
    return satirlar


def izin_ogesi(no, izin, kok):
    oge = {"tur": "izin", "no": no, "izin": izin.tur, "baslik": izin.baslik, "ayrinti": izin.ayrinti, "karar": "bekliyor"}
    if izin.tur == "komut":
        oge.update(klasor=str(izin.klasor or kok), varsayilan=not izin.klasor)
    if izin.tur != "dosya":
        return oge
    yol = Path(kok) / izin.baslik
    satirlar = None
    if izin.yeni is not None:
        try:
            eski = yol.read_text("utf-8") if yol.is_file() else ""
            satirlar = fark_satirlari(eski, izin.yeni)
        except (OSError, ValueError):
            pass
    if satirlar is None:
        satirlar = metin_farki(izin.ayrinti)
    try:
        oge["baslik"] = yol.resolve().relative_to(Path(kok).resolve()).as_posix()
    except (OSError, ValueError):
        oge["disarida"] = True
    oge.update(ayrinti="", eklenen=sum(s[1] == "+" for s in satirlar), silinen=sum(s[1] == "-" for s in satirlar),
               fark=satirlar[:FARK_SATIRI], kalan=max(0, len(satirlar) - FARK_SATIRI))
    return oge


class Canli:
    """Çalışan tur."""
    def __init__(self, tur, kok, ajan, mod):
        self.tur, self.kok, self.ajan, self.mod = tur, kok, ajan, mod
        self.ogeler, self.yanit = [], []
        self.oturum = None
        self.iptal = False
        self.bekleyen = None  # (izin no, Event)
        self.kabul = False
        self.yazildi = 0
        self.inceleme = False
        self.tarayici = None  # bu turdan önceki ekran görüntüleri
        self.resim_bakildi = 0
        self.kota_geldi = False
        self.test = None
        self.komutlar = {}
        self.sonuclar = {}

    def komut(self, kimlik, metin, durum):
        if durum == "başladı" and kimlik in self.komutlar:
            return
        if isinstance(metin, str) and re.search(r"(?i)token|password|secret|api[_-]?key|authorization|bearer|parola", metin):
            metin = "(hassas komut gizlendi)"
        if isinstance(metin, str) and metin:
            self.komutlar.setdefault(kimlik, isler.kisalt(metin, 200))
        if kimlik not in self.komutlar:
            return
        ad = self.komutlar[kimlik]
        if isler.TEST_KOMUTU.search(ad):
            try:
                head = gerial._git(self.kok, "rev-parse", "--short", "HEAD").decode().strip()
            except (OSError, RuntimeError, subprocess.TimeoutExpired):
                head = "sürüm bilinmiyor"
            if durum == "başladı" or not self.test or not self.test.startswith(ad + " @ "):
                self.test = f"{ad} @ {head}"
            if self.test.startswith(ad + " @ ") and durum != "başladı":
                self.test += f" ({durum})"
        if durum != "başladı":
            self.sonuclar["basarili" if durum == "başarılı" else "basarisiz"] = self.komutlar.pop(kimlik)


class Merkez:
    ISLEMLER = ("acilis", "liste", "sohbet", "gonder", "durdur", "yanitla", "sec", "sil", "geri_al", "klasor_ekle",
                "klasor_sec", "araclar", "bekleyenler", "devral_onizle", "devral", "bitir", "incele", "eksikler", "ayar_oku",
                "ayar_yaz", "asistan_durumu", "modeller", "resim", "hepsini_sil", "skill_ac", "mcp_yaz", "taslak_yaz",
                "gecis_ozeti", "durum_satiri")

    def __init__(self, klasor):
        self.klasor = Path(klasor)
        self.kilit = threading.RLock()
        self.db = veritabani(self.klasor / "sohbetler.sqlite3")
        kesilen = self.db.execute("""SELECT s.yol, s.durumu, t.ajan, t.mesaj FROM tur t JOIN sohbet s ON s.id=t.sohbet
            WHERE t.durum='çalışıyor'""").fetchall()
        with self.db:  # önceki açılıştan yarım kalanlar
            self.db.execute("UPDATE tur SET durum='yarım' WHERE durum='çalışıyor'")
        for k in kesilen:
            if (etiket := json.loads(k["durumu"] or "{}").get("etiket")) and Path(k["yol"]).is_dir():
                isler.kart_yaz(k["yol"], etiket, ajan_bul(k["ajan"]), "beklemede",
                               sonraki="Araçlar aniden kapandı, yanıt yarım kaldı. Son istek: " + isler.kisalt(k["mesaj"], 300))
        self.tarayici = Tarayici(self.klasor)
        self.tarayici_sahibi = None  # tarayıcıyı en son kullanan sohbet; ekran görüntüleri ona gider
        self.arac_onbellek = {}
        self.canlilar, self.oturumlar, self.kotalar = {}, {}, {}
        self.kurtarilan = {}
        self.aboneler = []
        self.olay_no = 0
        self.acik = True

    # --- olaylar ---
    def abone(self):
        kuyruk = queue.Queue()
        with self.kilit:
            self.aboneler.append(kuyruk)
        return kuyruk

    def ayril(self, kuyruk):
        with self.kilit:
            if kuyruk in self.aboneler:
                self.aboneler.remove(kuyruk)

    def yayinla(self, **olay):
        with self.kilit:
            self.olay_no += 1
            olay["olayNo"] = self.olay_no
            for kuyruk in self.aboneler:
                kuyruk.put(olay)

    def mesgul(self):
        return bool(self.canlilar)

    def kapat(self):
        for c in list(self.canlilar.values()):
            self._durdur(c)
        son = time.monotonic() + 10
        while self.canlilar and time.monotonic() < son:
            time.sleep(0.05)
        for s in self.oturumlar.values():
            s.kapat()
        self.tarayici.kapat()
        with self.kilit:
            self.acik = False
            self.db.close()

    def islem(self, ad, veri):
        if ad not in self.ISLEMLER:
            raise Hata("Bilinmeyen işlem.")
        return getattr(self, ad)(**veri)

    # --- okuma ---
    def taslak_yaz(self, ad, metin, istek=None):
        with self.kilit, self.db:
            if metin:
                self.db.execute("INSERT OR REPLACE INTO taslak VALUES (?,?,?)", (ad, metin, istek))
            else:
                self.db.execute("DELETE FROM taslak WHERE ad=?", (ad,))
        return {}

    def acilis(self):
        with self.kilit:
            taslaklar = {r["ad"]: {"metin": r["metin"], "istek": r["istek"]}
                         for r in self.db.execute("SELECT * FROM taslak")}
        return {"asistanlar": [{"ad": a, "baslik": kisa(a), "harf": s.HARF or kisa(a)[0], "renk": s.RENK,
                                "kurulu": bool(shutil.which(s.KOMUT)), "modlar": list(modlar(a))}
                               for a, s in sorted(ADAPTORLER.items(), key=lambda k: (k[1].SIRA, k[0]))],
                "modlar": [{"ad": m, "baslik": b, "aciklama": MOD_ACIKLAMA[m]} for m, b in MODLAR.items()],
                "taslaklar": taslaklar, "kotalar": self.kotalar.copy(), "projeler": self.projeler(),
                "ayar": self.ayar_oku(), "yeni_surum": isler.yeni_surum(), **self.liste()}

    def projeler(self):
        try:
            yollar = [(p.ad, p.yerel) for p in cekirdek.projeleri_oku() if p.yerel]
        except cekirdek.Hata:
            yollar = []
        with self.kilit:
            yollar += [(None, r["yol"]) for r in self.db.execute("SELECT yol FROM proje")]
            yollar += [(None, r["yol"]) for r in self.db.execute("SELECT DISTINCT yol FROM sohbet")]
        sonuc = {}
        for ad, yol in yollar:
            tam = str(Path(yol).resolve())
            if Path(tam).is_dir():
                sonuc.setdefault(tam, {"ad": ad or Path(tam).name, "yol": tam})
        return list(sonuc.values())

    def liste(self):
        with self.kilit:
            satirlar = self.db.execute("""SELECT s.*, t.ajan AS son_ajan, t.durum AS son_durum, t.ogeler AS son_ogeler
                FROM sohbet s LEFT JOIN tur t ON t.id=(SELECT MAX(id) FROM tur WHERE sohbet=s.id)
                ORDER BY COALESCE(s.zaman,0) DESC, s.id DESC""").fetchall()
            return {"sohbetler": [{"no": r["id"], "yol": r["yol"], "baslik": r["baslik"],
                                   "ajan": ajan_bul(r["ajan"] or r["son_ajan"]), **self._hal(r)} for r in satirlar],
                    "mesgul": sorted({c.ajan for c in self.canlilar.values()})}

    def _hal(self, r):
        c = self.canlilar.get(r["id"])
        if c:
            ad = "bekliyor" if c.bekleyen else "çalışıyor"
            return {"hal": ad, "calisan": c.ajan}
        durum = r["son_durum"] or "tamam"
        if json.loads(r["durumu"] or "{}").get("bitti"):
            return {"hal": "bitti"}
        if durum == "tamam":
            plan = any(o["tur"] == "plan" for o in json.loads(r["son_ogeler"] or "[]"))
            if r["ajan"] and ajan_bul(r["son_ajan"]) != r["ajan"]:  # asistan değişti, yenisi henüz yazmadı
                return {"hal": "mesaj"}
            return {"hal": "plan" if plan else "yanıtladı"}
        return {"hal": "durduruldu" if durum == "Durduruldu" else "yarım"}

    def _satir(self, no):
        r = self.db.execute("SELECT * FROM sohbet WHERE id=?", (no,)).fetchone()
        if not r:
            raise Hata("Sohbet bulunamadı.")
        return r

    def _durumu(self, no):
        return json.loads(self._satir(no)["durumu"] or "{}")

    def _durumu_yaz(self, no, **alanlar):
        """Sohbetin saklanan durumunu günceller; None alanı siler."""
        with self.kilit, self.db:
            d = {**self._durumu(no), **alanlar}
            self.db.execute("UPDATE sohbet SET durumu=? WHERE id=?",
                            (json.dumps({a: v for a, v in d.items() if v is not None}, ensure_ascii=False), no))

    def sohbet(self, no):
        with self.kilit:
            r = self._satir(no)
            c = self.canlilar.get(no)
            turlar = []
            for t in self.db.execute("SELECT * FROM tur WHERE sohbet=? ORDER BY id", (no,)):
                canli = bool(c and c.tur == t["id"])
                ogeler = c.ogeler if canli else json.loads(t["ogeler"] or "null") or \
                    ([{"tur": "metin", "metin": t["yanit"]}] if t["yanit"] else [])
                kurtarma = self.kurtarilan.get(t["id"])
                turlar.append({"kurtarma": kurtarma, "no": t["id"], "ajan": ajan_bul(t["ajan"]), "mesaj": t["mesaj"], "canli": canli,
                               "durum": "Hata · Yanıt kaydedilemedi. Disk alanını kontrol et." if kurtarma else t["durum"], "ogeler": ogeler})
            ajan = ajan_bul(r["ajan"] or (turlar[-1]["ajan"] if turlar else next(iter(ADAPTORLER))))
            # Kopya: kilit bırakıldıktan sonra canlı ögeler değişebilir.
            return json.loads(json.dumps({"no": no, "olayNo": self.olay_no, "yol": r["yol"], "baslik": r["baslik"], "ajan": ajan,
                                          "mod": r["mod"] or "sor", "turlar": turlar, "kota": self.kotalar.get(ajan, [])}))

    # --- yazma ---
    @staticmethod
    def _mod(ajan, mod):
        if ajan not in ADAPTORLER or mod not in MODLAR:
            raise Hata("Bilinmeyen asistan ya da mod.")
        return mod if mod in ADAPTORLER[ajan].KIPLER else "sor"

    def gecis_ozeti(self, no):
        with self.kilit:
            bilgi = self._durumu(no)
            kok = Path(self._satir(no)["yol"])
        satirlar = [f"{ad}: {bilgi[alan]}" for alan, ad in (
            ("basarili", "Son başarılı komut"), ("yarim", "Sonucu alınamayan komut"),
            ("basarisiz", "Son başarısız komut"), ("test", "Son test")) if bilgi.get(alan)]
        if bilgi.get("goruntu"):
            simdi = gerial.goruntu(kok)
            fark = gerial.degisenler(kok, bilgi["goruntu"], simdi)[0]
            if fark:
                satirlar.append("Son yanıttan sonra değişenler: " + ", ".join(fark[:50]))
        return {"satirlar": satirlar}

    def sec(self, no, ajan, mod):
        """Sonraki mesajın asistanı ve modu. Çalışan tur etkilenmez."""
        mod = self._mod(ajan, mod)
        with self.kilit, self.db:
            self._satir(no)
            self.db.execute("UPDATE sohbet SET ajan=?, mod=? WHERE id=?", (ajan, mod, no))
        self.yayinla(tur="liste")
        return {"ajan": ajan, "mod": mod}

    def klasor_ekle(self, yol):
        tam = Path(yol.strip().strip('"')).expanduser()
        if not yol.strip() or not tam.is_dir():
            raise Hata("Bu klasör bulunamadı.")
        tam = str(tam.resolve())
        with self.kilit, self.db:
            self.db.execute("INSERT OR IGNORE INTO proje VALUES (?)", (tam,))
        return {"yol": tam, "projeler": self.projeler()}

    def klasor_sec(self):
        """İşletim sisteminin klasör seçicisi; ayrı süreçte, çünkü Tk ana iş parçacığı ister."""
        kod = ("import sys,tkinter as t;from tkinter import filedialog as f;p=t.Tk();p.withdraw();"
               "p.attributes('-topmost',1);sys.stdout.buffer.write(f.askdirectory(title='Proje klasörünü seç').encode())")
        r = subprocess.run([sys.executable, "-c", kod], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode:
            raise Hata("Klasör seçici açılamadı. Klasörün yolunu yaz.")
        return {"yol": r.stdout.decode("utf-8").strip()}

    def sil(self, no):
        with self.kilit:
            r = self._satir(no)
            yol, ajan, durumu = r["yol"], ajan_bul(r["ajan"]), json.loads(r["durumu"] or "{}")
            if no in self.canlilar:
                raise Hata("Önce çalışan yanıtı durdur.")
            s = self.oturumlar.pop(no, None)
            with self.db:
                self.db.execute("DELETE FROM taslak WHERE ad=?", (str(no),))
                for t in self.db.execute("SELECT id FROM tur WHERE sohbet=?", (no,)):
                    self.kurtarilan.pop(t[0], None)
                self.db.execute("DELETE FROM tur WHERE sohbet=?", (no,))
                self.db.execute("DELETE FROM sohbet WHERE id=?", (no,))
        if s:
            s.kapat()
        shutil.rmtree(self.klasor / "goruntuler" / str(no), ignore_errors=True)
        if durumu.get("etiket"):
            isler.kart_yaz(yol, durumu["etiket"], ajan, "bitti")
        self.yayinla(tur="liste")
        return {}

    def hepsini_sil(self, secilen=None):
        for s in self.liste()["sohbetler"]:
            if s["no"] not in self.canlilar and (secilen is None or s["no"] in secilen):
                self.sil(s["no"])
        return {}

    def _yer(self, kok, ajan, mod, no, secim):
        """Klasör bu mesaj için uygun mu? None: uygun. Değilse kullanıcıya sorulacak metin ve seçenekler."""
        if mod == "planla":
            return None
        kopya = [["kopya", "Ayrı kopyada çalış"]] if no is None and isler.kartlar_olur(kok) else []
        for diger in self.canlilar.values():  # aynı klasöre aynı anda tek asistan yazar
            if diger.mod != "planla" and diger.kok.resolve() == kok.resolve():
                return {"metin": f"Bu klasörde {kisa(diger.ajan)} çalışıyor. Bitmesini bekle"
                                 + (" ya da işi ayrı bir kopyada başlat. Commit edilmemiş değişiklikler kopyaya gelmez." if kopya else
                                    " ya da Planla modunu seç."), "secenekler": kopya}
        if secim == "yine":
            return None
        etiket = self._durumu(no).get("etiket", "-") if no else "-"
        if no and (alan := isler.disarida_devralan(kok, etiket)):
            return {"metin": f"Bu işi pencere dışında {alan} devraldı. İkisi aynı dosyalara yazabilir.", "secenekler": [["yine", "Yine de gönder"]]}
        if yazan := isler.disarida_yazan(kok, etiket):
            return {"metin": f"Bu klasörde pencere dışında {yazan} çalışıyor görünüyor. İkisi aynı dosyalara yazabilir.",
                    "secenekler": kopya + [["yine", "Yine de gönder"]]}
        return None

    def durum_satiri(self, no):
        with self.kilit:
            kok = Path(self._satir(no)["yol"])
            test = self._durumu(no).get("test")
        try:
            bilgi = isler.devir.git_bilgisi(kok)
        except (*isler.Hata, OSError):
            bilgi = {}
        return {"dal": bilgi.get("dal"), "sayi": bilgi.get("degisen_sayisi"), "test": test}

    def incele(self, no, ajan, olcut="Genel"):
        """İkinci görüş: başka asistan salt okunur inceler, sohbetin asistanı ve modu değişmez."""
        if olcut not in ("Genel", "Hata riski", "Test kapsamı", "Performans", "Erişilebilirlik"):
            raise Hata("Geçerli bir inceleme ölçütü seç.")
        mesaj = INCELE if olcut == "Genel" else INCELE + " Öncelik: " + olcut
        return self.gonder(mesaj, no=no, ajan=ajan, mod="planla", inceleme=True)

    def devral_onizle(self, yol, kart):
        k = isler.kartlar(yol).get(kart)
        if not k or k.get("durum") not in ("aktif", "beklemede"):
            raise Hata("Bu iş artık açık değil. Başka bir asistan devralmış ya da bitmiş olabilir.")
        fark = isler.sonradan(yol, k, gerial.goruntu(Path(yol)))
        metin = isler.devir_metni(kart, k)
        if fark:
            metin += "\nKarttan sonra değişenler: " + ", ".join(fark)
        yollar = sorted({*k.get("degisen", []), *k.get("alan", []), *fark}, key=len, reverse=True)
        return {"metin": metin, "yollar": [y for y in yollar if y and y in metin],
                "baslik": isler.kisalt(k.get("gorev"), 60) or kart, "dal": k.get("dal", ""),
                "uyari": f"{kart} kartı hâlâ etkin görünüyor. Devralmadan önce orada yazmadığından emin ol." if k["durum"] == "aktif" else ""}

    def devral(self, yol, kart, ajan, mod="sor", ek="", gizle=(), onizleme=None):
        o = self.devral_onizle(yol, kart)
        if onizleme is not None and onizleme != o["metin"]:
            raise Hata("Kart veya dosyalar değişti. Önizlemeyi yeniden aç.")
        for ad in o["yollar"]:
            if ad in gizle:
                o["metin"] = o["metin"].replace(ad, "[çıkarıldı]")
                o["baslik"] = o["baslik"].replace(ad, "[çıkarıldı]")
        mod = self._mod(ajan, mod)
        if mod != "planla" and any(c.kok.resolve() == Path(yol).resolve() and c.mod != "planla" for c in self.canlilar.values()):
            raise Hata("Bu klasörde bir asistan çalışıyor. Bitmesini bekle.")
        etiket = self._etiket()
        try:
            isler.devir.devral(Path(yol), f"{ajan}-{etiket}", kart)
        except isler.Hata as hata:
            raise Hata(str(hata)) from hata
        return self.gonder(o["metin"] + (f"\n\n{ek.strip()}" if ek.strip() else ""), yol=yol, ajan=ajan, mod=mod,
                           yer="yine", baslik=o["baslik"], etiket=etiket)

    def bitir(self, no):
        with self.kilit:
            if no in self.canlilar:
                raise Hata("Önce çalışan yanıtı durdur.")
            r = self._satir(no)
            self._durumu_yaz(no, bitti=True)
        if etiket := json.loads(r["durumu"] or "{}").get("etiket"):
            isler.kart_yaz(r["yol"], etiket, ajan_bul(r["ajan"]), "bitti")
        self.yayinla(tur="liste")
        return {}

    @staticmethod
    def _etiket():
        return "s" + uuid.uuid4().hex[:6]

    def gonder(self, mesaj, yol=None, no=None, ajan=None, mod=None, skill=None, yer=None, inceleme=False, baslik=None, etiket=None, istek=None):
        mesaj = mesaj.strip()
        if not mesaj and not skill:
            raise Hata("Mesaj boş.")
        with self.kilit:
            if istek:
                kayitli = self.db.execute("SELECT sohbet FROM tur WHERE istek=?", (istek,)).fetchone()
                if kayitli:
                    return {"no": kayitli[0]}
            taslak_ad = str(no or yol)
            if no is None:
                kok = Path(yol or "").resolve()
                if not yol or not kok.is_dir():
                    raise Hata("Önce bir proje klasörü seç.")
            else:
                r = self._satir(no)
                kok = Path(r["yol"])
                son = self.db.execute("SELECT ajan FROM tur WHERE sohbet=? ORDER BY id DESC LIMIT 1", (no,)).fetchone()
                ajan, mod = ajan or ajan_bul(r["ajan"] or (son["ajan"] if son else "")), mod or r["mod"] or "sor"
                if no in self.canlilar:
                    raise Hata("Asistan hâlâ çalışıyor. Önce durdur ya da bitmesini bekle.")
                if not kok.is_dir():
                    raise Hata(f"Proje klasörü bulunamadı: {kok}")
            mod = self._mod(ajan, mod or "sor")
            if yer == "kopya" and no is None:
                try:
                    etiket = etiket or self._etiket()
                    kok = Path(isler.kopya_ac(kok, etiket))
                except isler.Hata as hata:
                    raise Hata(f"Ayrı kopya açılamadı: {hata}") from hata
            elif sorulan := self._yer(kok, ajan, mod, no, yer):
                return {"sor": sorulan}
            gosterilen = f"/{skill} {mesaj}".strip() if skill else mesaj
            with self.db:
                if no is None:
                    no = self.db.execute("INSERT INTO sohbet(yol,baslik) VALUES (?,?)",
                                         (str(kok), baslik or gosterilen.splitlines()[0][:60])).lastrowid
                gecmis = self._gecmis(no)
                if inceleme:
                    self.db.execute("UPDATE sohbet SET zaman=? WHERE id=?", (time.time(), no))
                else:
                    self.db.execute("UPDATE sohbet SET ajan=?, mod=?, zaman=? WHERE id=?", (ajan, mod, time.time(), no))
                bilgi = self._durumu(no)
                bilgi.pop("bitti", None)
                bilgi["etiket"] = bilgi.get("etiket") or etiket or self._etiket()
                self.db.execute("UPDATE sohbet SET durumu=? WHERE id=?", (json.dumps(bilgi), no))
                if istek:
                    self.db.execute("DELETE FROM taslak WHERE ad=? AND istek=?", (taslak_ad, istek))
                tur = self.db.execute("INSERT INTO tur(sohbet,ajan,model,mesaj,durum,istek) VALUES (?,?,?,?,'çalışıyor',?)",
                                      (no, ADAPTORLER[ajan].BASLIK, "Varsayılan", gosterilen, istek)).lastrowid
            c = self.canlilar[no] = Canli(tur, kok, ajan, mod)
            c.inceleme = inceleme
            bosta = [self.oturumlar.pop(n) for n in list(self.oturumlar) if n != no and n not in self.canlilar]
        for s in bosta:  # boşta duran asistan süreçleri birikmesin; kimlikleriyle geri açılırlar
            s.kapat()
        self.yayinla(tur="liste")
        self.yayinla(tur="sohbet", sohbet=no)
        threading.Thread(target=self._calis, args=(no, c, mesaj, gecmis, skill), daemon=True).start()
        return {"no": no}

    def _gecmis(self, no):
        sonuc = []
        for t in self.db.execute("SELECT ajan,mesaj,yanit FROM tur WHERE sohbet=? ORDER BY id", (no,)):
            sonuc.append(("kullanici", t["mesaj"]))
            if t["yanit"]:
                sonuc.append((ajan_bul(t["ajan"]), t["yanit"]))
        return sonuc

    def _oturum(self, no, c, gecmis):
        """Sohbetin asistan oturumu; seçim değiştiyse aynı sohbette asistan ya da mod değiştirir."""
        ayar = self.ayar_oku()
        mcp = {ad: m["url"] for ad, m in ayar["mcp"].items() if m["acik"]}
        if ayar["tarayici"]:
            mcp[TARAYICI] = self.tarayici.ac()
            c.tarayici = self.tarayici.goruntuler()
        ortak = {"mcp": mcp, "secenekler": ayar["asistan"]}
        s = self.oturumlar.get(no)
        if s and s.istenen != ortak:  # ayarlar süreç açılırken verilir; kimliklerle yeniden açılır
            self.oturumlar.pop(no).kapat()
            s = None
        if s:
            if (s.ajan, s.mod) != (c.ajan, c.mod):
                s.sec(c.ajan, c.mod)
            return s
        durumu = json.loads(self._satir(no)["durumu"] or "{}")
        s = Sohbet(c.kok, durum={"ajan": c.ajan, "mod": c.mod, "gecmis": gecmis, "kimlikler": durumu.get("kimlikler", {}),
                                 "gorulen": durumu.get("gorulen", {})}, kayit=self.klasor, **ortak)
        s.istenen = ortak
        with self.kilit:
            self.oturumlar[no] = s
        return s

    def _calis(self, no, c, mesaj, gecmis, skill=None):
        try:
            self._yanitla(no, c, mesaj, gecmis, skill)
        except sqlite3.Error:
            with self.kilit:
                self.kurtarilan[c.tur] = "".join(c.yanit) or "(Yanıt alınamadı.)"
                self.canlilar.pop(no, None)
                self.yayinla(tur="sohbet", sohbet=no)
                self.yayinla(tur="liste")

    def _yanitla(self, no, c, mesaj, gecmis, skill):
        durum, once = "tamam", None
        istek = mesaj or f"/{skill}"
        with self.kilit:
            durumu, baslik = self._durumu(no), self._satir(no)["baslik"]
        etiket = durumu["etiket"]
        try:
            once = gerial.goruntu(c.kok)
            notlar = [durumu["not"]] if durumu.get("not") else []
            if not c.inceleme:
                if durumu.get("son_ajan") and durumu["son_ajan"] != c.ajan:
                    for alan, ad in (("basarili", "Son başarılı komut"), ("yarim", "Sonucu alınamayan komut"),
                                     ("test", "Son test")):
                        if durumu.get(alan):
                            notlar.append(f"{ad}: {durumu[alan]}")
                    if durumu.get("goruntu") and once:
                        fark = gerial.degisenler(c.kok, durumu["goruntu"], once)[0]
                        if fark:
                            notlar.append("Son yanıttan sonra değişenler: " + ", ".join(fark[:50]))
                if len(gecmis) and durumu.get("son_ajan", c.ajan) != c.ajan and once and once["dosyalar"]:
                    notlar.append("(Commit edilmemiş dosyalar: " + ", ".join(list(once["dosyalar"])[:20])
                                  + (f". Son test komutu: {durumu['test']}" if durumu.get("test") else "") + ")")
                isler.kart_yaz(c.kok, etiket, c.ajan, "aktif", gorev=baslik, alan=durumu.get("dosyalar", []),
                               test=durumu.get("test"), sonraki="Üzerinde çalışılan istek: " + isler.kisalt(istek, 300))
            mesaj = "\n\n".join([*notlar, mesaj])
            c.oturum = self._oturum(no, c, gecmis)
            if c.iptal:
                durum = "Durduruldu"
            else:
                for tur, veri in c.oturum.gonder(mesaj, skill=skill):
                    if tur == "metin":
                        self._metin(no, c, veri)
                    elif tur == "izin":
                        self._izin(no, c, veri)
                    elif tur == "komut":
                        c.komut(*veri)
                    elif tur == "plan":
                        c.yanit.append(veri)
                        self._oge(no, c, {"tur": "plan", "metin": veri})
                    elif tur == "kota" and veri:
                        c.kota_geldi = True
                        self._kota(c.ajan, veri)
                    elif tur == "bitti" and veri == "durduruldu":
                        durum = "Durduruldu"
                    if c.iptal and not c.oturum.oturum.durduruldu:
                        c.oturum.durdur()  # durdurma, asistan açılırken istenmiş
                    if time.monotonic() - c.resim_bakildi > 1:
                        self._resimler(no, c)
        except KotaBitti:
            durum = f"Hata · {kisa(c.ajan)} kotası doldu. Başka bir asistan seçip aynı sohbette devam edebilirsin."
        except BaglantiKoptu as hata:
            durum = f"Hata · {kisa(c.ajan)} yanıtı kesildi. Mesajı yeniden göndererek devam edebilirsin. ({hata})"
        except Exception as hata:  # iş parçacığı sessizce ölmesin
            ileti = str(hata) or type(hata).__name__
            if GIRIS_HATASI.search(ileti):
                ileti = (f"{kisa(c.ajan)} oturumu kapalı. Terminalde {ADAPTORLER[c.ajan].KOMUT} komutunu açıp giriş yap, sonra mesajı "
                         "yeniden gönder. İstersen başka bir asistanla da sürdürebilirsin.")
            durum = f"Hata · {ileti}"
        if durum == "tamam" and not c.yanit:  # izin reddedilince turu sessizce kapatan asistan
            self._metin(no, c, "(Yanıt yazmadan bitirdi.)")
        if c.iptal and durum.startswith("Hata"):
            durum = "Durduruldu"
        self._resimler(no, c)
        sonra = gerial.goruntu(c.kok)
        yollar, olur = gerial.degisenler(c.kok, once, sonra)
        with self.kilit:
            if yollar:
                self._oge(no, c, {"tur": "degisen", "dosyalar": yollar[:50], "sayi": len(yollar), "geri": olur, "geri_alindi": False})
            dosyalar = sorted({*durumu.get("dosyalar", []), *yollar})[:60]
            degisen = {"dosyalar": dosyalar, "test": c.test or durumu.get("test"), "son_ajan": durumu.get("son_ajan") if c.inceleme else c.ajan}
            degisen.update(c.sonuclar, yarim=", ".join(c.komutlar.values()), goruntu=sonra)
            if c.oturum:
                d = c.oturum.durum()
                degisen.update({"kimlikler": d["kimlikler"], "gorulen": d["gorulen"], "not": None})
            self._durumu_yaz(no, **degisen)
            with self.db:
                self.db.execute("UPDATE tur SET yanit=?, durum=?, ogeler=?, once=?, sonra=? WHERE id=?",
                                ("".join(c.yanit), durum, json.dumps(c.ogeler, ensure_ascii=False),
                                 json.dumps(once) if yollar else None, json.dumps(sonra) if yollar else None, c.tur))
        if not c.inceleme:
            self._kart_bitir(c, etiket, durum, istek, dosyalar, degisen["test"], sonra)
        with self.kilit:
            del self.canlilar[no]
            self.yayinla(tur="sohbet", sohbet=no)
            self.yayinla(tur="liste")
        if not c.kota_geldi and "kota" in ADAPTORLER[c.ajan].ozellikler():  # akışta bildirmeyen asistan
            try:
                self._kota(c.ajan, oturum_ac(c.ajan, c.kok, kayit=self.klasor).kota_oku())
            except Exception:
                pass  # kota bilgisi yardımcıdır, sohbeti etkilemez

    def _kota(self, ajan, kotalar):
        if not kotalar:
            return
        zaman = int(time.time())
        with self.kilit:
            self.kotalar[ajan] = [dict(asdict(k), okundu=zaman) for k in kotalar]
            self.yayinla(tur="kota", ajan=ajan, kotalar=self.kotalar[ajan])

    @staticmethod
    def _kart_bitir(c, etiket, durum, istek, dosyalar, test, sonra):
        acik = set(dosyalar) & set((sonra or {}).get("dosyalar", {}))
        istek = isler.kisalt(istek, 300)
        if durum != "tamam":
            kart, sonraki = "beklemede", f"Yarıda kesildi ({isler.kisalt(durum.replace('Hata · ', ''), 160)}). Son istek: {istek}"
        elif any(o["tur"] == "plan" for o in c.ogeler):
            kart, sonraki = "beklemede", f"Plan hazır, henüz uygulanmadı. İstek: {istek}"
        else:
            kart, sonraki = "beklemede" if acik else "bitti", f"Son istek yanıtlandı: {istek}"
        isler.kart_yaz(c.kok, etiket, c.ajan, kart, alan=dosyalar, test=test, sonraki=sonraki,
                       goruntu=sonra, yarim=", ".join(c.komutlar.values()), **c.sonuclar,
                       **{"not": "Son yanıt: " + isler.kisalt("".join(c.yanit)[-600:], 400) if c.yanit else None})

    def _resimler(self, no, c):
        """Tarayıcının kaydettiği yeni ekran görüntülerini sohbete ekler."""
        c.resim_bakildi = time.monotonic()
        if c.tarayici is None or self.tarayici_sahibi != no:
            return
        for yol in sorted(self.tarayici.goruntuler() - c.tarayici, key=lambda p: p.name):
            c.tarayici.add(yol)
            hedef = self.klasor / "goruntuler" / str(no) / (uuid.uuid4().hex + yol.suffix.lower())
            try:
                hedef.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(yol, hedef)
            except OSError:
                continue
            self._oge(no, c, {"tur": "resim", "ad": hedef.name})

    def resim(self, no, ad):
        yol = self.klasor / "goruntuler" / str(int(no)) / ad
        if not re.fullmatch(r"[0-9a-f]{32}\.(png|jpe?g)", ad) or not yol.is_file():
            raise Hata("Görüntü bulunamadı.")
        tur = "png" if ad.endswith("png") else "jpeg"
        return {"veri": f"data:image/{tur};base64," + base64.b64encode(yol.read_bytes()).decode()}

    def _metin(self, no, c, metin):
        with self.kilit:
            c.yanit.append(metin)
            if not c.ogeler or c.ogeler[-1]["tur"] != "metin":
                self._oge(no, c, {"tur": "metin", "metin": metin})
            else:
                oge = c.ogeler[-1]
                self.yayinla(tur="metin", sohbet=no, sira=len(c.ogeler) - 1, bas=len(oge["metin"]), metin=metin)
                oge["metin"] += metin
            if time.monotonic() - c.yazildi > 1:  # ani kapanmada yanıt kaybolmasın
                c.yazildi = time.monotonic()
                try:
                    with self.db:
                        self.db.execute("UPDATE tur SET yanit=? WHERE id=?", ("".join(c.yanit), c.tur))
                except sqlite3.Error:
                    pass  # Bellekte biriktir, tur sonunda yeniden dene.

    def _oge(self, no, c, oge, sira=None):
        with self.kilit:
            if sira is None:
                sira = len(c.ogeler)
                c.ogeler.append(oge)
            self.yayinla(tur="oge", sohbet=no, sira=sira, oge=json.loads(json.dumps(oge)))
            return sira

    def _izin(self, no, c, izin):
        izin_no, olay = uuid.uuid4().hex, threading.Event()
        oge = izin_ogesi(izin_no, izin, c.kok)
        if izin.tur == "dosya" and not oge.get("disarida"):
            oge["cakisma"] = isler.dosyada_calisan(isler.kartlar(c.kok), oge["baslik"], self._durumu(no)["etiket"])
        with self.kilit:
            c.kabul, c.bekleyen = False, (izin_no, olay)
            sira = self._oge(no, c, oge)
            self.yayinla(tur="liste")
            if c.iptal:
                olay.set()
        olay.wait()
        with self.kilit:
            c.bekleyen = None
            oge["karar"] = "kabul" if c.kabul else "durduruldu" if c.iptal else "ret"
            self._oge(no, c, oge, sira)
            self.yayinla(tur="liste")
        if c.kabul:
            if izin.tur == "arac" and TARAYICI in izin.baslik:
                self.tarayici_sahibi = no
            if izin.tur == "komut" and isler.TEST_KOMUTU.search(izin.baslik):
                c.test = isler.kisalt(izin.baslik, 200) + " (izin verildi, sonuç bilinmiyor)"
        c.oturum.yanitla(izin, c.kabul)

    def yanitla(self, no, izin, kabul):
        with self.kilit:
            c = self.canlilar.get(no)
            if not c or not c.bekleyen or c.bekleyen[0] != izin or c.bekleyen[1].is_set():
                raise Hata("Bu istek artık geçerli değil.")
            c.kabul = kabul is True and not c.iptal
            c.bekleyen[1].set()
        return {}

    def _durdur(self, c):
        with self.kilit:
            c.iptal = True
            if c.bekleyen:
                c.bekleyen[1].set()
            oturum = c.oturum
        if oturum:
            oturum.durdur()

    def durdur(self, no):
        c = self.canlilar.get(no)
        if c:
            self._durdur(c)
        return {}

    def geri_al(self, no, tur):
        """Dosyaları verilen yanıttan önceki haline getirir; sonraki yanıtların değişiklikleri de geri alınır."""
        with self.kilit:
            r = self._satir(no)
            turlar = []
            for t in self.db.execute("SELECT * FROM tur WHERE sohbet=? AND id>=? AND sonra IS NOT NULL ORDER BY id", (no, tur)):
                ogeler = json.loads(t["ogeler"])
                oge = next(o for o in ogeler if o["tur"] == "degisen")
                if not oge["geri_alindi"]:
                    turlar.append((t, ogeler, oge))
            if not turlar or turlar[0][0]["id"] != tur:
                raise Hata("Bu değişiklik zaten geri alındı ya da geri alınamaz.")
            if any(c.kok.resolve() == Path(r["yol"]).resolve() for c in self.canlilar.values()):
                raise Hata("Bu klasörde bir asistan çalışıyor. Bitmesini bekle.")
            if not all(o["geri"] for _, _, o in turlar):
                raise Hata("Aradaki bir değişiklik geri alınamıyor. Dosyalara dokunulmadı.")
            try:
                yollar = gerial.geri_al(r["yol"], *gerial.zincir([(json.loads(t["once"]), json.loads(t["sonra"])) for t, _, _ in turlar]))
            except (OSError, RuntimeError, ValueError) as hata:
                raise Hata(str(hata)) from hata
            self._durumu_yaz(no, **{"not": "(Not: Şu dosyalardaki değişiklikleri kullanıcı geri aldı: " + ", ".join(yollar[:20]) + ")"})
            with self.db:
                for t, ogeler, oge in turlar:
                    oge["geri_alindi"] = True
                    self.db.execute("UPDATE tur SET ogeler=? WHERE id=?", (json.dumps(ogeler, ensure_ascii=False), t["id"]))
        self.yayinla(tur="sohbet", sohbet=no)
        return {"dosyalar": yollar}

    # --- araçlar ---
    def araclar(self, yol, yenile=False):
        """Her asistanın bu projede gördüğü skill'ler ve MCP sunucuları. Mesaj göndermez."""
        if not Path(yol).is_dir():
            raise Hata("Proje klasörü bulunamadı.")
        zaman, sonuc = self.arac_onbellek.get(yol, (0, None))
        if yenile or not sonuc or time.monotonic() - zaman > ARAC_SURESI:
            sonuc = self._arac_oku(yol)
            self.arac_onbellek[yol] = (time.monotonic(), sonuc)
        return {**sonuc, "kutuphane": self._kutuphane(yol), "ortak_mcp": self.ayar_oku()["mcp"]}

    @staticmethod
    def _arac_oku(yol):

        def oku(ajan):
            if not shutil.which(ADAPTORLER[ajan].KOMUT):
                return {"hata": "Kurulu değil"}
            sonuc = {}
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici:
                oturum = oturum_ac(ajan, yol, mod="planla", kayit=gecici)
                try:
                    for ad in ("skill", "mcp"):
                        if ad in oturum.ozellikler():
                            sonuc[ad] = {o.ad: [o.aciklama, o.durum] for o in oturum.liste(ad)}
                except Exception as hata:
                    sonuc["hata"] = str(hata) or type(hata).__name__
                finally:
                    oturum.kapat()
            return sonuc

        with ThreadPoolExecutor(len(ADAPTORLER)) as havuz:
            okunan = dict(zip(ADAPTORLER, havuz.map(oku, ADAPTORLER)))
        sonuc = {"hatalar": {a: v["hata"] for a, v in okunan.items() if "hata" in v}}
        for ad in ("skill", "mcp"):
            adlar = sorted({o for v in okunan.values() for o in v.get(ad, {})}, key=str.lower)
            sonuc[ad] = [{"ad": o, "aciklama": next((v[ad][o][0] for v in okunan.values() if v.get(ad, {}).get(o, [""])[0]), ""),
                          "asistanlar": {a: (v[ad][o][1] or "hazır") if o in v[ad] else "yok"
                                         for a, v in okunan.items() if ad in v}} for o in adlar]
            sonuc[ad].sort(key=lambda o: -sum(d != "yok" for d in o["asistanlar"].values()))  # ortak olanlar üstte
        return sonuc

    @staticmethod
    def _skill():
        yol = str(Path(cekirdek.__file__).parent)  # pano modülleri birbirini klasör adıyla içe aktarır
        if yol not in sys.path:
            sys.path.insert(0, yol)
        import skill
        return skill

    def _kutuphane(self, yol):
        """Kullanıcının skill kütüphanesi ve bu projede hangi asistana açık olduğu."""
        s = self._skill()
        try:
            kok = s.kok_bul(yol)
            return [{"ad": ad, "aciklama": b["aciklama"], "asistanlar": {a: s.acik_mi(kok, ad, a) for a in ADAPTORLER if a in s.AJANLAR}}
                    for ad, b in sorted(s.oku()["skiller"].items())]
        except s.c.Hata:
            return []

    def skill_ac(self, yol, ad, ajan, acik):
        s = self._skill()
        try:
            if acik:
                veri = s.oku()
                veri["skiller"][ad]["ajanlar"] = list({*veri["skiller"][ad]["ajanlar"], ajan})  # seçim kullanıcının
                s.kur(yol, veri, [ad], [ajan], uygula=True)
            else:
                s.kaldir(yol, ad, ajan)
        except KeyError:
            raise Hata("Skill kütüphanede yok.") from None
        except s.c.Hata as hata:
            raise Hata(str(hata)) from hata
        self.arac_onbellek.pop(yol, None)
        self._bosalt()  # açık süreçler skill listesini baştan okusun
        return {"kutuphane": self._kutuphane(yol)}

    def eksikler(self, yol, eski, yeni):
        """Devirden önce: eski asistanda olup yenisinde olmayan proje skill'leri ve MCP sunucuları."""
        s = self._skill()
        sahip = {}
        for k in s.envanter({"skiller": {}}, yol, ev=Path(yol) / "-"):
            if k.kaynak == "Proje":
                sahip.setdefault(k.ad, set()).update(k.ajanlar)
        sonuc = [f"{ad} skill’i" for ad, a in sorted(sahip.items()) if eski in a and yeni not in a]
        for m in self.araclar(yol)["mcp"]:
            a = m["asistanlar"]
            if a.get(eski, "yok") != "yok" and a.get(yeni) == "yok":
                sonuc.append(f"{m['ad']} MCP sunucusu")
        return {"eksik": sonuc}

    # --- bekleyen işler ---
    def bekleyenler(self):
        """Pencere dışında başlamış açık işler ve projelerin Pano özeti."""
        with self.kilit:
            etiketler = {json.loads(r["durumu"] or "{}").get("etiket") for r in self.db.execute("SELECT durumu FROM sohbet")}
        projeler = self.projeler()
        with ThreadPoolExecutor(6) as havuz:
            durumlar = list(havuz.map(lambda p: isler.proje_durumu(p["ad"], p["yol"]), projeler))
        return {"isler": isler.acik_isler([p["yol"] for p in projeler], etiketler), "projeler": durumlar}

    # --- ayarlar ---
    def ayar_oku(self):
        with self.kilit:
            kayitli = {r["ad"]: json.loads(r["deger"]) for r in self.db.execute("SELECT * FROM ayar")}
        return {**VARSAYILAN_AYAR, **kayitli}

    def _ayar(self, ad, deger):
        with self.kilit, self.db:
            self.db.execute("INSERT OR REPLACE INTO ayar VALUES (?,?)", (ad, json.dumps(deger, ensure_ascii=False)))

    def ayar_yaz(self, mod=None, tarayici=None, ajan=None, model=None, efor=None):
        if mod is not None:
            if mod not in MODLAR or mod == "otomatik":
                raise Hata("Bu mod varsayılan olamaz.")
            self._ayar("mod", mod)
        if tarayici is not None:
            self._ayar("tarayici", tarayici is True)
        if ajan is not None:
            if ajan not in ADAPTORLER:
                raise Hata("Bilinmeyen asistan.")
            secenekler = ADAPTORLER[ajan].SECENEKLER
            if efor and ("efor" not in secenekler or efor not in secenekler["efor"].degerler):
                raise Hata("Bu düşünme düzeyi desteklenmiyor.")
            deger = {ad: v for ad, v in (("model", model), ("efor", efor)) if v}
            self._ayar("asistan", {**self.ayar_oku()["asistan"], ajan: deger})
        return self.ayar_oku()

    def mcp_yaz(self, ad, url=None, acik=True, sil=False):
        """Pencerenin bütün asistanlara bağladığı MCP sunucusu. Asistanların kendi ayarlarına dokunulmaz."""
        mcp = dict(self.ayar_oku()["mcp"])
        if sil:
            mcp.pop(ad, None)
        else:
            url = url or mcp.get(ad, {}).get("url", "")
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", ad) or len(ad) > 32 or ad == TARAYICI:
                raise Hata("Ad küçük harf, rakam ve tireden oluşmalı.")
            if not re.match(r"https://|http://(localhost|127\.0\.0\.1)[:/]", url):
                raise Hata("Adres https:// ile başlamalı ya da bu bilgisayarda (localhost) olmalı.")
            mcp[ad] = {"url": url, "acik": acik is True}
        self._ayar("mcp", mcp)
        return {"ortak_mcp": mcp}

    def asistan_durumu(self):
        def oku(ajan):
            s = ADAPTORLER[ajan]
            yol = shutil.which(s.KOMUT)
            surum = ""
            if yol:
                try:
                    r = subprocess.run([yol, "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                                       stdin=subprocess.DEVNULL, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    surum = (re.search(r"\d+\.\d+[\w.-]*", r.stdout) or [""])[0]
                except (OSError, subprocess.TimeoutExpired):
                    pass
            efor = s.SECENEKLER.get("efor")
            return {"ad": ajan, "kurulu": bool(yol), "surum": surum, "denenen": s.DENENEN, "eforlar": list(efor.degerler) if efor else []}
        with ThreadPoolExecutor(len(ADAPTORLER)) as havuz:
            return {"asistanlar": list(havuz.map(oku, ADAPTORLER))}

    def modeller(self, ajan):
        if "model" not in ADAPTORLER[ajan].ozellikler():
            return {"modeller": []}
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as gecici, \
                oturum_ac(ajan, gecici, mod="planla", kayit=gecici) as oturum:
            return {"modeller": [{"ad": m.ad, "baslik": m.baslik or m.ad} for m in oturum.liste("model")]}

    def _bosalt(self):
        with self.kilit:
            bosta = [self.oturumlar.pop(n) for n in list(self.oturumlar) if n not in self.canlilar]
        for s in bosta:
            s.kapat()
