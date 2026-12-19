"""Sohbetlerin çekirdeği: kayıt, çalışan turlar, izinler ve olay akışı. Yalnızca standart kütüphane.

Buradan çıkan her şey JSON'a çevrilebilir. Olaylar:
  {"tur": "liste"}                                   sohbet listesi değişti
  {"tur": "sohbet", "sohbet": no}                    sohbeti yeniden oku
  {"tur": "metin", "sohbet", "sira", "bas", "metin"} sıradaki ögeye metin ekle ("bas": ekten önceki uzunluk)
  {"tur": "oge", "sohbet", "sira", "oge"}            canlı turun ögesi eklendi ya da değişti
  {"tur": "kota", "ajan", "kotalar"}
"""
import difflib
import json
import queue
import re
import shutil
import sqlite3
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

from . import gerial

MOD_ACIKLAMA = {"planla": "Dosyaya dokunmaz, önce plan yazar", "sor": "Her değişiklik ve komuttan önce sorar",
                "duzenle": "Dosyaları değiştirir, komutları sorar", "otomatik": "Kendi ilerler, riskli adımda sorar"}
EK_SUTUNLAR = {"sohbet": ("ajan TEXT", "mod TEXT", "durumu TEXT", "zaman REAL"),
               "tur": ("ogeler TEXT", "once TEXT", "sonra TEXT")}
FARK_SATIRI = 400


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
    db.executescript("""
    CREATE TABLE IF NOT EXISTS proje(yol TEXT PRIMARY KEY);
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


class Merkez:
    ISLEMLER = ("acilis", "liste", "sohbet", "gonder", "durdur", "yanitla", "sec", "sil", "geri_al", "klasor_ekle",
                "klasor_sec", "araclar")

    def __init__(self, klasor):
        self.klasor = Path(klasor)
        self.kilit = threading.RLock()
        self.db = veritabani(self.klasor / "sohbetler.sqlite3")
        with self.db:  # önceki açılıştan yarım kalanlar
            self.db.execute("UPDATE tur SET durum='yarım' WHERE durum='çalışıyor'")
        self.canlilar, self.oturumlar, self.kotalar = {}, {}, {}
        self.aboneler = []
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
        with self.kilit:
            self.acik = False
            self.db.close()

    def islem(self, ad, veri):
        if ad not in self.ISLEMLER:
            raise Hata("Bilinmeyen işlem.")
        return getattr(self, ad)(**veri)

    # --- okuma ---
    def acilis(self):
        return {"asistanlar": [{"ad": a, "baslik": kisa(a), "harf": s.HARF or kisa(a)[0], "renk": s.RENK,
                                "kurulu": bool(shutil.which(s.KOMUT)), "modlar": list(modlar(a))}
                               for a, s in sorted(ADAPTORLER.items(), key=lambda k: (k[1].SIRA, k[0]))],
                "modlar": [{"ad": m, "baslik": b, "aciklama": MOD_ACIKLAMA[m]} for m, b in MODLAR.items()],
                "projeler": self.projeler(), **self.liste()}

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

    def sohbet(self, no):
        with self.kilit:
            r = self._satir(no)
            c = self.canlilar.get(no)
            turlar = []
            for t in self.db.execute("SELECT * FROM tur WHERE sohbet=? ORDER BY id", (no,)):
                canli = bool(c and c.tur == t["id"])
                ogeler = c.ogeler if canli else json.loads(t["ogeler"] or "null") or \
                    ([{"tur": "metin", "metin": t["yanit"]}] if t["yanit"] else [])
                turlar.append({"no": t["id"], "ajan": ajan_bul(t["ajan"]), "mesaj": t["mesaj"], "canli": canli,
                               "durum": t["durum"], "ogeler": ogeler})
            ajan = ajan_bul(r["ajan"] or (turlar[-1]["ajan"] if turlar else next(iter(ADAPTORLER))))
            # Kopya: kilit bırakıldıktan sonra canlı ögeler değişebilir.
            return json.loads(json.dumps({"no": no, "yol": r["yol"], "baslik": r["baslik"], "ajan": ajan,
                                          "mod": r["mod"] or "sor", "turlar": turlar, "kota": self.kotalar.get(ajan, [])}))

    # --- yazma ---
    @staticmethod
    def _mod(ajan, mod):
        if ajan not in ADAPTORLER or mod not in MODLAR:
            raise Hata("Bilinmeyen asistan ya da mod.")
        return mod if mod in ADAPTORLER[ajan].KIPLER else "sor"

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
        import subprocess
        import sys
        kod = ("import sys,tkinter as t;from tkinter import filedialog as f;p=t.Tk();p.withdraw();"
               "p.attributes('-topmost',1);sys.stdout.buffer.write(f.askdirectory(title='Proje klasörünü seç').encode())")
        r = subprocess.run([sys.executable, "-c", kod], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode:
            raise Hata("Klasör seçici açılamadı. Klasörün yolunu yaz.")
        return {"yol": r.stdout.decode("utf-8").strip()}

    def sil(self, no):
        with self.kilit:
            self._satir(no)
            if no in self.canlilar:
                raise Hata("Önce çalışan yanıtı durdur.")
            s = self.oturumlar.pop(no, None)
            with self.db:
                self.db.execute("DELETE FROM tur WHERE sohbet=?", (no,))
                self.db.execute("DELETE FROM sohbet WHERE id=?", (no,))
        if s:
            s.kapat()
        self.yayinla(tur="liste")
        return {}

    def gonder(self, mesaj, yol=None, no=None, ajan=None, mod=None):
        mesaj = mesaj.strip()
        if not mesaj:
            raise Hata("Mesaj boş.")
        with self.kilit:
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
            for diger in self.canlilar.values():  # aynı klasöre aynı anda tek asistan yazar
                if diger.kok.resolve() == kok.resolve() and "planla" not in (mod, diger.mod):
                    raise Hata(f"Bu klasörde {kisa(diger.ajan)} çalışıyor. Bitmesini bekle ya da Planla modunu seç.")
            with self.db:
                if no is None:
                    no = self.db.execute("INSERT INTO sohbet(yol,baslik) VALUES (?,?)",
                                         (str(kok), mesaj.splitlines()[0][:60])).lastrowid
                gecmis = self._gecmis(no)
                self.db.execute("UPDATE sohbet SET ajan=?, mod=?, zaman=? WHERE id=?", (ajan, mod, time.time(), no))
                tur = self.db.execute("INSERT INTO tur(sohbet,ajan,model,mesaj,durum) VALUES (?,?,?,?,'çalışıyor')",
                                      (no, ADAPTORLER[ajan].BASLIK, "Varsayılan", mesaj)).lastrowid
            c = self.canlilar[no] = Canli(tur, kok, ajan, mod)
            bosta = [self.oturumlar.pop(n) for n in list(self.oturumlar) if n != no and n not in self.canlilar]
        for s in bosta:  # boşta duran asistan süreçleri birikmesin; kimlikleriyle geri açılırlar
            s.kapat()
        self.yayinla(tur="liste")
        self.yayinla(tur="sohbet", sohbet=no)
        threading.Thread(target=self._calis, args=(no, c, mesaj, gecmis), daemon=True).start()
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
        s = self.oturumlar.get(no)
        if s:
            if (s.ajan, s.mod) != (c.ajan, c.mod):
                s.sec(c.ajan, c.mod)
            return s
        durumu = json.loads(self._satir(no)["durumu"] or "{}")
        s = Sohbet(c.kok, durum={"ajan": c.ajan, "mod": c.mod, "gecmis": gecmis, "kimlikler": durumu.get("kimlikler", {}),
                                 "gorulen": durumu.get("gorulen", {})}, kayit=self.klasor)
        with self.kilit:
            self.oturumlar[no] = s
        return s

    def _calis(self, no, c, mesaj, gecmis):
        durum, once = "tamam", None
        try:
            once = gerial.goruntu(c.kok)
            with self.kilit:
                if (notu := json.loads(self._satir(no)["durumu"] or "{}").get("not")):
                    mesaj = f"{notu}\n\n{mesaj}"
            c.oturum = self._oturum(no, c, gecmis)
            if c.iptal:
                durum = "Durduruldu"
            else:
                for tur, veri in c.oturum.gonder(mesaj):
                    if tur == "metin":
                        self._metin(no, c, veri)
                    elif tur == "izin":
                        self._izin(no, c, veri)
                    elif tur == "plan":
                        c.yanit.append(veri)
                        self._oge(no, c, {"tur": "plan", "metin": veri})
                    elif tur == "kota" and veri:
                        self.kotalar[c.ajan] = [asdict(k) for k in veri]
                        self.yayinla(tur="kota", ajan=c.ajan, kotalar=self.kotalar[c.ajan])
                    elif tur == "bitti" and veri == "durduruldu":
                        durum = "Durduruldu"
                    if c.iptal and not c.oturum.oturum.durduruldu:
                        c.oturum.durdur()  # durdurma, asistan açılırken istenmiş
        except KotaBitti:
            durum = f"Hata · {kisa(c.ajan)} kotası doldu. Başka bir asistan seçip aynı sohbette devam edebilirsin."
        except BaglantiKoptu as hata:
            durum = f"Hata · {kisa(c.ajan)} yanıtı kesildi. Mesajı yeniden göndererek devam edebilirsin. ({hata})"
        except Exception as hata:  # iş parçacığı sessizce ölmesin
            durum = f"Hata · {str(hata) or type(hata).__name__}"
        if c.iptal and durum.startswith("Hata"):
            durum = "Durduruldu"
        sonra = gerial.goruntu(c.kok)
        yollar, olur = gerial.degisenler(c.kok, once, sonra)
        with self.kilit:
            if yollar:
                self._oge(no, c, {"tur": "degisen", "dosyalar": yollar[:50], "sayi": len(yollar), "geri": olur, "geri_alindi": False})
            durumu = {}
            if c.oturum:
                d = c.oturum.durum()
                durumu = {"kimlikler": d["kimlikler"], "gorulen": d["gorulen"]}
            with self.db:
                self.db.execute("UPDATE tur SET yanit=?, durum=?, ogeler=?, once=?, sonra=? WHERE id=?",
                                ("".join(c.yanit), durum, json.dumps(c.ogeler, ensure_ascii=False),
                                 json.dumps(once) if yollar else None, json.dumps(sonra) if yollar else None, c.tur))
                if c.oturum:
                    self.db.execute("UPDATE sohbet SET durumu=? WHERE id=?", (json.dumps(durumu), no))
            del self.canlilar[no]
            self.yayinla(tur="sohbet", sohbet=no)
            self.yayinla(tur="liste")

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
                with self.db:
                    self.db.execute("UPDATE tur SET yanit=? WHERE id=?", ("".join(c.yanit), c.tur))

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
        with self.kilit:
            r = self._satir(no)
            son = self.db.execute("SELECT * FROM tur WHERE sohbet=? ORDER BY id DESC LIMIT 1", (no,)).fetchone()
            if not son or son["id"] != tur or not son["sonra"]:
                raise Hata("Yalnızca son yanıttaki değişiklik geri alınabilir.")
            if any(c.kok.resolve() == Path(r["yol"]).resolve() for c in self.canlilar.values()):
                raise Hata("Bu klasörde bir asistan çalışıyor. Bitmesini bekle.")
            ogeler = json.loads(son["ogeler"])
            oge = next(o for o in ogeler if o["tur"] == "degisen")
            if oge["geri_alindi"]:
                raise Hata("Bu değişiklik zaten geri alındı.")
            try:
                yollar = gerial.geri_al(r["yol"], json.loads(son["once"]), json.loads(son["sonra"]))
            except (OSError, RuntimeError, ValueError) as hata:
                raise Hata(str(hata)) from hata
            oge["geri_alindi"] = True
            durumu = json.loads(r["durumu"] or "{}")
            durumu["not"] = "(Not: Son yanıtındaki dosya değişikliklerini kullanıcı geri aldı: " + ", ".join(yollar[:20]) + ")"
            with self.db:
                self.db.execute("UPDATE tur SET ogeler=? WHERE id=?", (json.dumps(ogeler, ensure_ascii=False), tur))
                self.db.execute("UPDATE sohbet SET durumu=? WHERE id=?", (json.dumps(durumu), no))
        self.yayinla(tur="sohbet", sohbet=no)
        return {"dosyalar": yollar}

    # --- araçlar ---
    def araclar(self, yol):
        """Her asistanın bu projede gördüğü skill'ler ve MCP sunucuları. Mesaj göndermez."""
        if not Path(yol).is_dir():
            raise Hata("Proje klasörü bulunamadı.")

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
