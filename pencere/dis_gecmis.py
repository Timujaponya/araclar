"""Asistanların kendi sohbet geçmişi (Claude Code, Codex, Antigravity ...): tarama, önizleme ve Araçlar'a alma.
Biçimleri adaptörler bilir; burası yalnızca ortak sözleşmeyi (Oturum.gecmis_*) kullanır. Merkez'e karışım olarak katılır."""
import json
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from asistanlar import ADAPTORLER
from asistanlar.temel import eslesir

from .sohbet_ek import Hata

SINIR = 300          # listede en çok bu kadar sohbet
ONIZLEME_TURU = 40   # önizlemede son bu kadar tur
ONIZLEME_METNI = 4000


def _normal_yol(yol):
    try:
        return os.path.normcase(os.path.normpath(str(Path(yol).expanduser())))
    except (OSError, ValueError):
        return ""


def ayni_yer(klasor, proje):
    """Sohbetin klasörü proje ya da projenin içindeki bir klasör (ör. ayrı çalışma kopyası) mi?"""
    a, b = _normal_yol(klasor), _normal_yol(proje)
    return bool(a and b) and (a == b or a.startswith(b.rstrip(os.sep) + os.sep))


def okunan_asistanlar(ajan=None):
    """Geçmişi okunabilen ve bu bilgisayarda kurulu asistanlar."""
    return [a for a, s in sorted(ADAPTORLER.items(), key=lambda k: (k[1].SIRA, k[0]))
            if s.gecmis_okunur() and (not ajan or a == ajan) and shutil.which(s.KOMUT)]


class DisGecmisEk:
    def _alinan_dis(self):
        """{(asistan, asistandaki kimlik): sohbet no}: Araçlar'da başlamış ya da Araçlar'a alınmış sohbetler."""
        sonuc = {}
        for r in self.db.execute("SELECT id, durumu FROM sohbet ORDER BY id"):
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

    def dis_sohbetler(self, ara="", ajan=None, yol=None):
        """Asistanların kendi kayıtlarındaki sohbetler; en yeni önce."""
        adaylar = okunan_asistanlar(ajan)

        def tara(a):
            return [o for o in ADAPTORLER[a].gecmis_listesi() if (not yol or ayni_yer(o.klasor, yol)) and eslesir(o, ara)]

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
        bulunan.sort(key=lambda b: b[1].zaman or 0, reverse=True)
        return {"asistanlar": [{"ad": a, "baslik": ADAPTORLER[a].BASLIK} for a in okunan_asistanlar()],
                "toplam": len(bulunan), "hatalar": hatalar,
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
        klasor = oge.klasor
        if klasor and Path(klasor).is_dir():
            klasor = str(Path(klasor).resolve())
        zaman = oge.zaman or time.time()
        with self.kilit:
            if no := self._alinan_dis().get((ajan, kimlik)):  # bu arada başka istekle alındı
                return {"no": no, "yol": self._satir(no)["yol"]}
            with self.db:
                no = self.db.execute("INSERT INTO sohbet(yol, baslik, ajan, mod, zaman) VALUES (?,?,?,?,?)",
                                     (klasor, oge.baslik[:120], ajan, "sor", zaman)).lastrowid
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
