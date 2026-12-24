"""Asistanların kendi sohbet geçmişi (Claude Code, Codex, Antigravity ...): tarama, önizleme ve Araçlar'a alma.
Biçimleri adaptörler bilir; burası yalnızca ortak sözleşmeyi (Oturum.gecmis_*) kullanır. Merkez'e karışım olarak katılır."""
import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from asistanlar import ADAPTORLER
from asistanlar.temel import eslesir
from cli_yolu import cli_yolu

from .sohbet_ek import Hata

SINIR = 300          # listede en çok bu kadar sohbet
ONIZLEME_TURU = 40   # önizlemede son bu kadar tur
ONIZLEME_METNI = 4000
PROJE_SINIRI = 40    # proje seçicide en çok bu kadar klasör


def _normal_yol(yol):
    try:
        return os.path.normcase(os.path.normpath(str(Path(yol).expanduser())))
    except (OSError, ValueError):
        return ""


def _icinde(a, b):
    """Normalleşmiş a yolu b'nin kendisi ya da altı mı?"""
    return bool(a and b) and (a == b or a.startswith(b.rstrip(os.sep) + os.sep))


def ayni_yer(klasor, proje):
    """Sohbetin klasörü proje ya da projenin içindeki bir klasör (ör. ayrı çalışma kopyası) mi?"""
    return _icinde(_normal_yol(klasor), _normal_yol(proje))


def _zaman(deger, ileti):
    """İstekten gelen saniye cinsinden zaman; boşsa None."""
    if deger is None or deger == "":
        return None
    try:
        sayi = float(deger)
    except (TypeError, ValueError):
        raise Hata(ileti) from None
    if not math.isfinite(sayi):
        raise Hata(ileti)
    return sayi


def zamanda(zaman, baslangic=None, bitis=None):
    """Sohbetin zamanı [baslangic, bitis) aralığında mı? Süzgeç yoksa zamanı bilinmeyenler de sayılır."""
    if baslangic is None and bitis is None:
        return True
    if not zaman:
        return False
    return (baslangic is None or zaman >= baslangic) and (bitis is None or zaman < bitis)


def proje_gruplari(klasorler, projeler):
    """Sohbet klasörlerini bilinen projelere (en uzun eşleşen) ya da kendi klasörlerine toplar.
    Dönen liste: [{"yol", "ad", "sayi"}], en çok sohbeti olan önce."""
    bilinen = sorted(((_normal_yol(p["yol"]), p) for p in projeler if p.get("yol")), key=lambda x: len(x[0]), reverse=True)
    gruplar = {}
    for klasor in klasorler:
        n = _normal_yol(klasor) if klasor else ""
        if not n:
            continue
        anahtar, yol, ad = n, klasor, None
        for b, p in bilinen:
            if _icinde(n, b):
                anahtar, yol, ad = b, p["yol"], p.get("ad")
                break
        g = gruplar.setdefault(anahtar, {"yol": yol, "ad": ad or Path(yol).name or yol, "sayi": 0})
        g["sayi"] += 1
    return sorted(gruplar.values(), key=lambda g: (-g["sayi"], g["ad"].lower()))


def okunan_asistanlar(ajan=None):
    """Geçmişi okunabilen ve bu bilgisayarda kurulu asistanlar."""
    return [a for a, s in sorted(ADAPTORLER.items(), key=lambda k: (k[1].SIRA, k[0]))
            if s.gecmis_okunur() and (not ajan or a == ajan) and cli_yolu(s.KOMUT)]


class DisGecmisEk:
    def _alinan_dis(self):
        """{(asistan, asistandaki kimlik): sohbet no}: Araçlar'da başlamış ya da Araçlar'a alınmış sohbetler."""
        sonuc = {}
        with self.kilit:
            satirlar = self.db.execute("SELECT id, durumu FROM sohbet ORDER BY id").fetchall()
        for r in satirlar:
            try:
                durumu = json.loads(r["durumu"] or "{}")
            except ValueError:
                continue
            for ajan, kimlik in (durumu.get("kimlikler") or {}).items():
                if ajan in ADAPTORLER and kimlik:
                    sonuc.setdefault((ajan, ADAPTORLER[ajan].dis_kimlik(kimlik)), r["id"])
            if dis := durumu.get("dis"):
                sonuc.setdefault((dis.get("ajan"), dis.get("kimlik")), r["id"])
        return sonuc

    def dis_sohbetler(self, ara="", ajan=None, yol=None, baslangic=None, bitis=None):
        """Asistanların kendi kayıtlarındaki sohbetler; en yeni önce.
        baslangic/bitis saniye cinsinden [baslangic, bitis) aralığıdır. "projeler" proje süzgecinden
        önceki eşleşmeleri projelere göre sayar; seçici her projenin kaç sohbeti olduğunu gösterir."""
        adaylar = okunan_asistanlar(ajan)
        baslangic, bitis = _zaman(baslangic, "Başlangıç tarihi geçersiz."), _zaman(bitis, "Bitiş tarihi geçersiz.")

        def tara(a):
            return [o for o in ADAPTORLER[a].gecmis_listesi() if zamanda(o.zaman, baslangic, bitis) and eslesir(o, ara)]

        bulunan, hatalar = [], {}
        with ThreadPoolExecutor(max_workers=max(1, len(adaylar))) as havuz:
            isler = {a: havuz.submit(tara, a) for a in adaylar}
            for a, gelecek in isler.items():
                try:
                    bulunan += [(a, o) for o in gelecek.result(timeout=90)]
                except Exception as hata:  # biri okunamazsa diğerleri yine listelenir
                    hatalar[a] = str(hata) or type(hata).__name__
        with self.kilit:
            alinan = self._alinan_dis()
        projeler = proje_gruplari([o.klasor for _, o in bulunan], self.projeler())[:PROJE_SINIRI]
        if yol:
            bulunan = [(a, o) for a, o in bulunan if ayni_yer(o.klasor, yol)]
        bulunan.sort(key=lambda b: b[1].zaman or 0, reverse=True)
        return {"asistanlar": [{"ad": a, "baslik": ADAPTORLER[a].BASLIK} for a in okunan_asistanlar()],
                "toplam": len(bulunan), "hatalar": hatalar, "projeler": projeler,
                "sohbetler": [{"ajan": a, "kimlik": o.kimlik, "baslik": o.baslik, "klasor": o.klasor, "zaman": o.zaman,
                               "onizleme": o.onizleme, "sohbet": alinan.get((a, o.kimlik))} for a, o in bulunan[:SINIR]]}

    def sohbet_adlandir(self, no, baslik):
        """Sohbetin başlığını değiştirir. Asistanın kendi listesindeki ad yeni oturumlarda bu olur."""
        baslik = " ".join(str(baslik or "").split())[:120]
        if not baslik:
            raise Hata("Başlık boş olamaz.")
        with self.kilit, self.db:
            self._satir(no)
            self.db.execute("UPDATE sohbet SET baslik=? WHERE id=?", (baslik, no))
        self.yayinla(tur="liste")
        self.yayinla(tur="sohbet", sohbet=no)
        return {"baslik": baslik}

    def _gecmis_adaptoru(self, ajan):
        s = ADAPTORLER.get(ajan)
        if not s or not s.gecmis_okunur():
            raise Hata("Bu asistanın sohbet geçmişi okunamıyor.")
        return s

    def dis_sohbet_oku(self, ajan, kimlik):
        """Önizleme: sohbetin son turları."""
        try:
            turlar = self._gecmis_adaptoru(ajan).gecmis_oku(kimlik)
        except (OSError, RuntimeError, ValueError) as hata:
            raise Hata(f"Sohbet okunamadı: {hata}") from hata
        kirp = lambda m: m if len(m) <= ONIZLEME_METNI else m[:ONIZLEME_METNI] + " …"  # noqa: E731
        return {"toplam": len(turlar), "turlar": [[kirp(m), kirp(y)] for m, y in turlar[-ONIZLEME_TURU:]]}

    def dis_sohbet_al(self, ajan, kimlik):
        """Asistandaki sohbeti Araçlar'a alır. Aynı oturumla sürer; yeni mesajlar asistanın kendi kaydına da yazılır."""
        s = self._gecmis_adaptoru(ajan)
        with self.kilit:
            if no := self._alinan_dis().get((ajan, kimlik)):
                return {"no": no, "yol": self._satir(no)["yol"]}
        try:
            oge = next((o for o in s.gecmis_listesi() if o.kimlik == kimlik), None)
            if oge is None:
                raise Hata("Sohbet asistanın kaydında bulunamadı.")
            turlar = s.gecmis_oku(kimlik)
            if not turlar:
                raise Hata("Bu sohbette okunabilen mesaj yok.")
            yeni = s.gecmis_al(kimlik, self.klasor)
        except Hata:
            raise
        except (OSError, RuntimeError, ValueError) as hata:
            raise Hata(f"Sohbet alınamadı: {hata}") from hata
        klasor = oge.klasor or ""
        if klasor and Path(klasor).is_dir():
            klasor = str(Path(klasor).resolve())
        zaman = oge.zaman or time.time()
        with self.kilit:
            if no := self._alinan_dis().get((ajan, kimlik)):  # bu arada başka istekle alındı
                return {"no": no, "yol": self._satir(no)["yol"]}
            with self.db:
                no = self.db.execute("INSERT INTO sohbet(id, yol, baslik, ajan, mod, zaman) VALUES (?,?,?,?,?,?)",
                                     (self._yeni_no(), klasor, oge.baslik[:120], ajan, "sor", zaman)).lastrowid
                for mesaj, yanit in turlar:  # kopya=1: kullanım sayımlarına girmez
                    self.db.execute("INSERT INTO tur(sohbet, ajan, mesaj, yanit, durum, zaman, kopya) VALUES (?,?,?,?,?,?,1)",
                                    (no, s.BASLIK, mesaj, yanit, "tamam", zaman))
                durumu = {"etiket": self._etiket(), "kimlikler": {ajan: yeni}, "gorulen": {ajan: len(self._gecmis(no))},
                          "dis": {"ajan": ajan, "kimlik": kimlik}}
                self.db.execute("UPDATE sohbet SET durumu=? WHERE id=?", (json.dumps(durumu, ensure_ascii=False), no))
                if klasor and Path(klasor).is_dir():
                    self.db.execute("INSERT OR IGNORE INTO proje VALUES (?)", (klasor,))
        self.yayinla(tur="liste")
        return {"no": no, "yol": klasor}
