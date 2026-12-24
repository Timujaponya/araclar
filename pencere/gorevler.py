"""Görev panosu: kendi görevlerin ve iş planı parçaları aynı sütunlarda görünür, elle ya da otomatik dağıtılır.

Kartın yeri saklanmaz, sohbetinden okunur. Yalnızca "bitti" işareti ve bekleyenlerin sırası kayıtlıdır.
Merkez'e karışım (mixin) olarak katılır."""
import threading
import time
from pathlib import Path

from asistanlar import ADAPTORLER
from cli_yolu import cli_yolu

from . import isler
from .sohbet_ek import Hata

SUTUNLAR = ("yapilacak", "suruyor", "kontrol", "bitti")
EN_COK_BITEN = 30


class GorevEk:
    def _gorev_hazirla(self):
        # Dağıtım açık kalıp sonraki açılışta kendiliğinden kota harcamasın diye kaydedilmez.
        self.oto_dagitim = False
        self.dagitim_kilidi, self.dagitim_uyarisi, self.dagitici = threading.Lock(), threading.Event(), None
        if not self.kasa.kilitli:
            self._organizatorleri_tazele()
        self._dagitimi_ac()  # onaylanmış planlar kaldığı yerden sürer

    # --- okuma ---
    def gorevler(self):
        kartlar = self._kartlar()
        biten = sorted((k for k in kartlar if k["sutun"] == "bitti"), key=lambda k: k["zaman"] or 0, reverse=True)
        return {"gorevler": [k for k in kartlar if k["sutun"] != "bitti"] + biten[:EN_COK_BITEN], "oto": self.oto_dagitim,
                "planlar": self._plan_ozetleri(kartlar)}

    def _kartlar(self):
        with self.kilit:
            haller = {s["no"]: s for s in self.liste()["sohbetler"]}
            satirlar = [dict(r) for r in self.db.execute("SELECT * FROM gorev ORDER BY sira, id")]
        kartlar = [self._kart(f"g{r['id']}", r["yol"], r["baslik"], r["aciklama"], r["ajan"], r["sohbet"], r["bitti"],
                              r["engel"], haller, izin=self.oto_dagitim, zaman=r["zaman"]) for r in satirlar]
        for plan, p in self._planlar().items():
            for i, x in enumerate(p["parcalar"]):
                kartlar.append(self._kart(
                    f"p{plan}.{i}", x["yol"], x["gorev"], "", x.get("ajan"), x["sohbet"], x["bitti"], x.get("engel"), haller,
                    plan=p["hedef"], izin=bool(p.get("dagit")) if p.get("organizator") else bool(p.get("dagit") or self.oto_dagitim),
                    zaman=p["zaman"], bekledigi=[n + 1 for n in x["once"] if not p["parcalar"][n]["bitti"]]))
        return kartlar

    @staticmethod
    def _kart(kimlik, yol, baslik, aciklama, ajan, sohbet, bitti, engel, haller, izin, plan=None, zaman=None, bekledigi=()):
        s = haller.get(sohbet)
        hal = s["hal"] if s else ""
        if hal in ("çalışıyor", "bekliyor"):
            sutun = "suruyor"
        elif bitti if plan or not s else hal == "bitti":  # plan parçasının bitişi sonrakileri açar, yalnız kendi işareti sayılır
            sutun = "bitti"
        else:
            sutun = "kontrol" if s else "yapilacak"
        if sohbet and not s and not bitti:
            engel = engel or "Sohbeti silinmiş. Yeniden başlatabilirsin."
        return {"kimlik": kimlik, "yol": yol, "baslik": baslik, "aciklama": aciklama or "", "ajan": ajan or "",
                "calisan": (s.get("calisan") or s["ajan"]) if s else "", "sohbet": sohbet if s else None, "hal": hal,
                "sutun": sutun, "engel": (engel or "") if sutun == "yapilacak" else "", "plan": plan,
                "zaman": (s["zaman"] if s else None) or zaman, "bekledigi": list(bekledigi),
                "dagitilir": izin and not sohbet}

    def _kart_bul(self, kimlik):
        kart = next((k for k in self._kartlar() if k["kimlik"] == kimlik), None)
        if not kart:
            raise Hata("Görev bulunamadı.")
        return kart

    def _gorev_alan(self, kimlik, **alanlar):
        """Kartın saklanan alanlarını günceller; görev tablosu ya da iş planı fark etmez."""
        with self.kilit:
            if kimlik.startswith("p"):
                plan, _, parca = kimlik[1:].partition(".")
                planlar = self._planlar()
                self._plan(planlar, plan)["parcalar"][int(parca)].update(alanlar)
                return self._planlari_yaz(planlar)
            with self.db:
                self.db.execute(f"UPDATE gorev SET {', '.join(a + '=?' for a in alanlar)} WHERE id=?",
                                (*alanlar.values(), int(kimlik[1:])))

    # --- yazma ---
    def gorev_yaz(self, baslik, yol=None, aciklama="", ajan="", kimlik=None):
        baslik, aciklama = (baslik or "").strip(), (aciklama or "").strip()
        if not baslik:
            raise Hata("Görevin adını yaz.")
        if ajan and ajan not in ADAPTORLER:
            raise Hata("Bilinmeyen asistan.")
        if kimlik:
            kart = self._kart_bul(kimlik)
            if kart["sutun"] != "yapilacak":
                raise Hata("Başlamış görev düzenlenemez.")
            if kimlik.startswith("p"):
                self._gorev_alan(kimlik, gorev=baslik[:2000], ajan=ajan or None, engel=None)
                self._gorev_degisti()
                return {"kimlik": kimlik}
        if not kimlik or yol:
            if not yol or not Path(yol).is_dir():
                raise Hata("Önce bir proje klasörü seç.")
            yol = str(Path(yol).resolve())
        alanlar = {"baslik": baslik[:300], "aciklama": aciklama[:8000], "ajan": ajan or None, "engel": None}
        if kimlik:
            self._gorev_alan(kimlik, **alanlar, **({"yol": yol} if yol else {}))
        else:
            with self.kilit, self.db:
                no = self.db.execute("INSERT INTO gorev(yol,baslik,aciklama,ajan,sira,zaman) VALUES "
                                     "(?,?,?,?,(SELECT coalesce(max(sira),0)+1 FROM gorev),?)",
                                     (yol, alanlar["baslik"], alanlar["aciklama"], alanlar["ajan"], time.time())).lastrowid
            kimlik = f"g{no}"
        self._gorev_degisti()
        return {"kimlik": kimlik}

    def gorev_sil(self, kimlik):
        """Yalnızca kartı siler. Sohbet ve çalışma kopyası kalır."""
        if not kimlik.startswith("g"):
            raise Hata("Plan parçası Proje ekranından kaldırılır.")
        if self._kart_bul(kimlik)["sutun"] == "suruyor":
            raise Hata("Önce çalışan yanıtı durdur.")
        with self.kilit, self.db:
            self.db.execute("DELETE FROM gorev WHERE id=?", (int(kimlik[1:]),))
        self.yayinla(tur="gorev")
        return {}

    def gorev_tasi(self, kimlik, sutun, once=None):
        """Kartı sütuna bırakır. "suruyor" sütununa bırakmak gorev_basla ile yapılır."""
        if sutun not in SUTUNLAR:
            raise Hata("Bilinmeyen sütun.")
        kart = self._kart_bul(kimlik)
        eski = kart["sutun"]
        if sutun == "suruyor" and eski != "suruyor":
            raise Hata("Başlamış görev sohbetinden sürdürülür.")
        if eski == "suruyor" and sutun != eski:
            raise Hata("Önce çalışan yanıtı durdur.")
        if sutun == "bitti" and eski != "bitti":
            if kart["sohbet"]:
                self.bitir(kart["sohbet"])
            self._gorev_alan(kimlik, bitti=True)
        elif eski == "bitti" and sutun != "bitti":
            if bool(kart["sohbet"]) != (sutun == "kontrol"):
                raise Hata("Sohbeti olan görev Kontrol et sütununa, olmayan Yapılacak sütununa döner.")
            if kart["sohbet"]:
                self._durumu_yaz(kart["sohbet"], bitti=None)
            self._gorev_alan(kimlik, bitti=False)
        elif sutun != eski:
            raise Hata("Sohbeti başlamış görev Yapılacak sütununa dönmez." if eski == "kontrol" else "Önce görevi başlat.")
        if sutun == "yapilacak" and kimlik.startswith("g"):
            self._sirala(kimlik, once)
        self._gorev_degisti()
        return {}

    def _sirala(self, kimlik, once):
        with self.kilit, self.db:
            sira = [f"g{r[0]}" for r in self.db.execute("SELECT id FROM gorev ORDER BY sira, id")]
            if once == kimlik or kimlik not in sira:
                return
            sira.remove(kimlik)
            sira.insert(sira.index(once) if once in sira else len(sira), kimlik)
            self.db.executemany("UPDATE gorev SET sira=? WHERE id=?", [(i, int(k[1:])) for i, k in enumerate(sira)])

    # --- başlatma ---
    def gorev_basla(self, kimlik, kota_onay=False, sizma_onay=False):
        """Elle başlatma. Asistan seçilmemişse boştaki uygun asistan seçilir, hepsi doluysa meşgul olan da olur."""
        with self.dagitim_kilidi:
            kart = self._kart_bul(kimlik)
            ajan = kart["ajan"] or self._uygun_ajan(kart, self._mesgul_ajanlar()) or self._uygun_ajan(kart, set())
            if not ajan:
                raise Hata("Uygun asistan yok. Kurulu asistanların kotasını kontrol et ya da görev için birini seç.")
            return self._gorev_baslat(kart, ajan, kota_onay=kota_onay, sizma_onay=sizma_onay)

    def _gorev_baslat(self, kart, ajan, **onay):
        """dagitim_kilidi tutulurken çağrılır; aynı kart iki kez başlamaz."""
        if kart["sutun"] != "yapilacak":
            raise Hata("Bu görev zaten başlamış.")
        kimlik = kart["kimlik"]
        mod = self.ayar_oku()["mod"]
        if kimlik.startswith("p"):
            plan, _, parca = kimlik[1:].partition(".")
            y = self.is_parcasi_basla(plan, int(parca), ajan, mod, **onay)
        else:
            mesaj = "\n\n".join(filter(None, (kart["baslik"], kart["aciklama"])))
            kopya = isler.kartlar_olur(Path(kart["yol"]))
            y = self.gonder(mesaj, yol=kart["yol"], ajan=ajan, mod=mod, yer="kopya" if kopya else None,
                            baslik=isler.kisalt(kart["baslik"], 60), **onay)
            if "no" in y:
                self._gorev_alan(kimlik, sohbet=y["no"])
        if "no" in y:
            self._gorev_alan(kimlik, engel=None)
            self.yayinla(tur="gorev")
        return {**y, "ajan": ajan}

    def _mesgul_ajanlar(self):
        with self.kilit:
            mesgul = {c.ajan for c in self.canlilar.values()}
            for is_ in self.coklular.values():
                mesgul.update(is_["oturumlar"])
            return mesgul

    def _ajan_uygun(self, ajan, mod):
        s = ADAPTORLER.get(ajan)
        return bool(s and not s.YEREL and not s.DENEYSEL and mod in s.KIPLER and cli_yolu(s.KOMUT)
                    and not self._kota_dusuk_mu(ajan, max(1, self._kota_kurali(ajan)[0])))

    def _uygun_ajan(self, kart, mesgul):
        mod = self.ayar_oku()["mod"]
        adaylar = [a for a in ADAPTORLER if a not in mesgul and self._ajan_uygun(a, mod)]
        return self._karneden_sec(kart["baslik"], adaylar)["ajan"] if adaylar else None

    # --- otomatik dağıtım ---
    def oto_dagit(self, acik):
        with self.kilit:
            self.oto_dagitim = acik is True
        self._dagitimi_ac()
        self._gorev_degisti()
        return {"oto": self.oto_dagitim}

    def _dagitim_gerek(self):
        return self.oto_dagitim or not self.guvenli and any(p.get("dagit") for p in self._planlar().values())

    def _dagitimi_ac(self):
        with self.kilit:
            if not self.dagitici and not self.kapaniyor and self._dagitim_gerek():
                self.dagitici = threading.Thread(target=self._dagitim_dongusu, daemon=True)
                self.dagitici.start()

    def _gorev_degisti(self):
        self.yayinla(tur="gorev")
        self._dagitimi_uyar()

    def _dagitimi_uyar(self):
        self.dagitim_uyarisi.set()

    def _dagitim_dongusu(self):
        while True:
            self.dagitim_uyarisi.clear()
            try:
                self._dagit()
            except Exception as hata:  # noqa: BLE001 - tek hata dağıtımı kalıcı durdurmasın, birazdan yeniden denenir
                self.hata_kaydet("görev dağıtımı", hata)
            with self.kilit:
                if self.kapaniyor or not self._dagitim_gerek():
                    self.dagitici = None
                    return
            self.dagitim_uyarisi.wait(60)  # kotanın yenilenme saati geçtiğinde olay gelmez, arada bakılır

    def _dagit(self):
        """Sıradaki hazır görevleri boştaki asistanlara verir. Her asistan aynı anda tek iş alır."""
        with self.dagitim_kilidi:
            while not self.kapaniyor and not self.kasa.kilitli:
                if not (secim := self._siradaki()):
                    return self._planlari_ilerlet()
                kart, ajan = secim
                try:
                    y = self._gorev_baslat(kart, ajan)
                    engel = y["sor"]["metin"] if "sor" in y else None
                except (Hata, *isler.Hata, OSError) as hata:
                    engel = str(hata) or "Başlatılamadı."
                if engel:  # kullanıcı karta dokunana kadar yeniden denenmez
                    self._gorev_alan(kart["kimlik"], engel=engel)
                    self.yayinla(tur="gorev")

    def _siradaki(self):
        mesgul, mod = self._mesgul_ajanlar(), self.ayar_oku()["mod"]
        with self.kilit:
            dolu = {str(c.kok.resolve()) for c in self.canlilar.values()}
        for kart in self._kartlar():
            if kart["sutun"] != "yapilacak" or not kart["dagitilir"] or kart["engel"] or kart["bekledigi"]:
                continue
            if kart["yol"] in dolu and not isler.kartlar_olur(Path(kart["yol"])):
                continue  # git olmayan klasörde ayrı kopya açılamaz, sırasını bekler
            ajan = kart["ajan"]
            if ajan and kart["plan"] and not self._ajan_uygun(ajan, mod):
                ajan = ""  # organizatörün seçimi öneridir; kotası bitmişse başkası alır
            if ajan:
                if ajan not in mesgul and self._ajan_uygun(ajan, mod):
                    return kart, ajan
            elif ajan := self._uygun_ajan(kart, mesgul):
                return kart, ajan
        return None
