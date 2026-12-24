"""İş planı ve proje denemeleri: işi parçalara bölme, parçaların sırası, birden çok depoya yayılan iş (C17 · C22 · C40),
değişen satırların test kapsamı (C72), testlerin hatayı yakalayıp yakalamadığı (C78) ve panel eklentileri (C96).
Merkez'e karışım (mixin) olarak katılır."""
import json
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from . import gelismis, gerial, ileri, isakisi, isler
from .sohbet_ek import Hata, kabukta

KAPSAM_DOSYALARI = ("coverage.json", "coverage.xml", "lcov.info", "coverage/lcov.info", "coverage/coverage-final.json")
EN_COK_PARCA = 20


# --- kapsam raporları --------------------------------------------------------

def _goreli(kok, ad):
    yol = Path(ad)
    try:
        return (yol if yol.is_absolute() else kok / yol).resolve().relative_to(kok.resolve()).as_posix()
    except ValueError:
        return None


def kapsam_oku(kok):
    """(rapor dosyası, {dosya: (çalışan satırlar, çalışmayan satırlar)}). Rapor yoksa (None, {})."""
    bulunan = [kok / ad for ad in KAPSAM_DOSYALARI if (kok / ad).is_file()]
    if not bulunan:
        return None, {}
    rapor, sonuc = max(bulunan, key=lambda y: y.stat().st_mtime), {}

    def ekle(ad, satir, calisti):
        if ad := _goreli(kok, ad):
            sonuc.setdefault(ad, (set(), set()))[0 if calisti else 1].add(int(satir))

    if rapor.name == "coverage.json":
        for ad, v in json.loads(rapor.read_text("utf-8")).get("files", {}).items():
            for s in v.get("executed_lines", []):
                ekle(ad, s, True)
            for s in v.get("missing_lines", []):
                ekle(ad, s, False)
    elif rapor.name == "coverage-final.json":
        for ad, v in json.loads(rapor.read_text("utf-8")).items():
            for no, yer in v.get("statementMap", {}).items():
                ekle(ad, yer["start"]["line"], v.get("s", {}).get(no, 0) > 0)
    elif rapor.suffix == ".xml":
        kok_xml = ET.parse(rapor).getroot()
        kaynaklar = [Path(k.text) for k in kok_xml.iter("source") if k.text]
        for sinif in kok_xml.iter("class"):
            ad = sinif.get("filename", "")
            ad = next((str(k / ad) for k in kaynaklar if (k / ad).is_file()), ad)
            for s in sinif.iter("line"):
                ekle(ad, s.get("number"), int(s.get("hits", 0)) > 0)
    else:
        ad = ""
        for s in rapor.read_text("utf-8", errors="replace").splitlines():
            if s.startswith("SF:"):
                ad = s[3:]
            elif s.startswith("DA:"):
                no, sayi = s[3:].split(",")[:2]
                ekle(ad, no, int(sayi) > 0)
    return rapor, sonuc


def degisen_kapsam(kok):
    """Commit edilmemiş değişikliklerden ölçülebilen satırların ne kadarını testler çalıştırdı?"""
    try:
        rapor, kapsam = kapsam_oku(kok)
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as hata:
        raise Hata(f"Kapsam raporu okunamadı: {hata}") from hata
    if not rapor:
        return {"rapor": None}
    degisen = gelismis.degisen_satirlar(kok)
    dosyalar, toplam, calisan = [], 0, 0
    for ad, satirlar in sorted(degisen.items()):
        if ad not in kapsam:
            continue
        evet, hayir = kapsam[ad]
        eksik = sorted(satirlar & hayir - evet)
        olculen = len(satirlar & (evet | hayir))
        toplam, calisan = toplam + olculen, calisan + olculen - len(eksik)
        if olculen:
            dosyalar.append({"dosya": ad, "olculen": olculen, "eksik": eksik[:50]})
    eski = any((kok / ad).is_file() and (kok / ad).stat().st_mtime > rapor.stat().st_mtime for ad in degisen)
    return {"rapor": rapor.relative_to(kok).as_posix(), "eski": eski, "toplam": toplam, "calisan": calisan, "dosyalar": dosyalar}


class PlanEk:
    # --- iş planı: {"hedef", "zaman", "parcalar": [{"gorev", "yol", "alan", "once", "sohbet", "bitti"}]} ---
    def _planlar(self):
        with self.kilit:
            r = self.db.execute("SELECT deger FROM ayar WHERE ad='is_planlari'").fetchone()
        return json.loads(r[0]) if r else {}

    def _planlari_yaz(self, planlar):
        with self.kilit, self.db:
            self.db.execute("INSERT OR REPLACE INTO ayar VALUES ('is_planlari',?)", (json.dumps(planlar, ensure_ascii=False),))

    def _plan(self, planlar, no):
        if no not in planlar:
            raise Hata("İş planı bulunamadı.")
        return planlar[no]

    def is_planlari(self, yol):
        """Bu projeyi ilgilendiren planlar; parçaların durumu ve depoların son hali okunurken hesaplanır."""
        kok, sonuc = str(Path(yol).resolve()), []
        for no, p in self._planlar().items():
            if not any(x["yol"] == kok for x in p["parcalar"]):
                continue
            parcalar = []
            for x in p["parcalar"]:
                bekledigi = [i + 1 for i in x["once"] if not p["parcalar"][i]["bitti"]]
                with self.kilit:
                    s = self.db.execute("SELECT id, yol FROM sohbet WHERE id=?", (x["sohbet"],)).fetchone() if x["sohbet"] else None
                parcalar.append({**x, "proje": Path(x["yol"]).name, "bekledigi": bekledigi, "sohbet": s["id"] if s else None,
                                 "calisma": s["yol"] if s else None, "durum": "bitti" if x["bitti"] else "sürüyor" if s else
                                 "bekliyor" if bekledigi else "hazır"})
            depolar = []
            for depo in dict.fromkeys(x["calisma"] or x["yol"] for x in parcalar):
                try:
                    b = isler.devir.git_bilgisi(Path(depo))
                    depolar.append({"ad": Path(depo).name, "dal": b.get("dal") or "", "degisen": b.get("degisen_sayisi") or 0})
                except (*isler.Hata, OSError):
                    depolar.append({"ad": Path(depo).name, "dal": "", "degisen": None})
            sonuc.append({"no": no, "hedef": p["hedef"], "parcalar": parcalar, "depolar": depolar})
        return {"planlar": sonuc}

    def is_bol(self, yol, hedef, sayi=2):
        """Projenin dosyalarını örtüşmeyen alanlara ayırıp düzenlenebilir bir taslak verir. Hiçbir şey kaydetmez."""
        hedef = (hedef or "").strip()
        if not hedef:
            raise Hata("Önce yapılacak işi yaz.")
        kok = Path(yol)
        if not isler.kartlar_olur(kok):
            raise Hata("İşi bölmek için git deposu ve en az bir commit gerekir.")
        dosyalar = gerial._git(kok, "ls-files", "-z").decode("utf-8", "replace").split("\0")
        sayi = max(1, min(int(sayi), EN_COK_PARCA))
        alanlar = [p["alan"] for p in ileri.isi_bol(hedef, [d for d in dosyalar if d], sayi)]
        alanlar += [[]] * (sayi - len(alanlar))  # küçük projede dosyalar yetmese de istenen sayıda parça
        return {"parcalar": [{"gorev": f"{hedef} (parça {i + 1}/{sayi})", "yol": str(kok.resolve()), "alan": list(a), "once": []}
                             for i, a in enumerate(alanlar)]}

    def is_plani_kaydet(self, hedef, parcalar):
        hedef = (hedef or "").strip()
        if not hedef:
            raise Hata(f"Planın bir hedefi ve 1 ile {EN_COK_PARCA} arasında parçası olmalı.")
        temiz = self._parcalari_temizle(parcalar)
        with self.kilit:
            planlar = self._planlar()
            no = str(max(map(int, planlar), default=0) + 1)
            planlar[no] = {"hedef": hedef[:300], "zaman": int(time.time()), "parcalar": temiz}
            self._planlari_yaz(planlar)
        self._gorev_degisti()
        return {"no": no}

    @staticmethod
    def _parca_siniri(sayi):
        if not 1 <= sayi <= EN_COK_PARCA:
            raise Hata(f"Planın bir hedefi ve 1 ile {EN_COK_PARCA} arasında parçası olmalı.")

    def _parcalari_temizle(self, parcalar):
        self._parca_siniri(len(parcalar))
        temiz = []
        for i, p in enumerate(parcalar):
            gorev, kok = str(p.get("gorev") or "").strip(), Path(p.get("yol") or "").resolve()
            if not gorev:
                raise Hata(f"{i + 1}. parçanın görevi boş.")
            if not isler.kartlar_olur(kok):
                raise Hata(f"{kok.name} git deposu değil ya da henüz commit yok.")
            once = sorted({int(x) for x in p.get("once") or []})
            if any(not 0 <= x < len(parcalar) or x == i for x in once):
                raise Hata(f"{i + 1}. parçanın beklediği parça geçersiz.")
            temiz.append({"gorev": gorev[:2000], "yol": str(kok), "alan": [str(a).strip() for a in p.get("alan") or [] if str(a).strip()][:30],
                          "once": once, "sohbet": None, "bitti": False})
        try:
            gelismis.alt_gorev_sirala([{"id": i, "bagimliliklar": p["once"]} for i, p in enumerate(temiz)])
        except ValueError as hata:
            raise Hata("Parçalar birbirini bekliyor, sıra kurulamadı.") from hata
        return temiz

    def is_parcasi_basla(self, plan, parca, ajan, mod="sor", kota_onay=False, sizma_onay=False):
        """Parçayı ayrı çalışma kopyasında yeni sohbet olarak başlatır. Beklediği parçalar bitmeden başlamaz."""
        planlar = self._planlar()
        p = self._plan(planlar, plan)
        x = p["parcalar"][int(parca)]
        if x["bitti"] or x["sohbet"] and self._var(x["sohbet"]):
            raise Hata("Bu parça zaten başlamış.")
        if bekledigi := [str(i + 1) for i in x["once"] if not p["parcalar"][i]["bitti"]]:
            raise Hata(f"Önce {', '.join(bekledigi)}. parça bitmeli.")
        diger = [f"- {Path(y['yol']).name}: {y['gorev']}" + (f" ({', '.join(y['alan'])})" if y["alan"] else "")
                 for i, y in enumerate(p["parcalar"]) if i != int(parca)]
        mesaj = (f"{x['gorev']}\n\nBu iş daha büyük bir planın parçası: {p['hedef']}"
                 + (f"\nYalnızca şu alanlarda çalış: {', '.join(x['alan'])}" if x["alan"] else "")
                 + ("\nDiğer parçalar başkasında, onlara dokunma:\n" + "\n".join(diger) if diger else ""))
        y = self.gonder(mesaj, yol=x["yol"], ajan=ajan, mod=mod, yer="kopya", baslik=isler.kisalt(x["gorev"], 60),
                        kota_onay=kota_onay, sizma_onay=sizma_onay)
        if "no" in y:
            self._gorev_alan(f"p{plan}.{int(parca)}", sohbet=y["no"])  # gönderim sürerken başka parça kaydedilmiş olabilir
        return y

    def _var(self, no):
        with self.kilit:
            return bool(self.db.execute("SELECT 1 FROM sohbet WHERE id=?", (no,)).fetchone())

    def is_parcasi_bitti(self, plan, parca, bitti=True):
        self._gorev_alan(f"p{plan}.{int(parca)}", bitti=bitti is True)
        self._gorev_degisti()  # bunu bekleyen parçalar artık başlayabilir
        return {}

    def is_plani_sil(self, plan):
        with self.kilit:
            planlar = self._planlar()
            self._plan(planlar, plan)
            del planlar[plan]
            self._planlari_yaz(planlar)
        self.yayinla(tur="gorev")
        return {}

    # --- test denemeleri ---
    def kapsam(self, yol):
        return degisen_kapsam(Path(yol).resolve())

    def sinanabilir(self, yol):
        """Testleri sınamak için seçilebilecek değişen Python ve JavaScript dosyaları."""
        kok = Path(yol)
        return {"dosyalar": [d for _, d in isakisi.degisen(kok) if Path(d).suffix in (".py", ".js", ".ts", ".mjs")
                             and "test" not in Path(d).name.lower() and (kok / d).is_file()][:50],
                "komut": self.proje_bilgi_oku(kok).get("test_komutu", ""), "calisiyor": str(kok.resolve()) in self.sinamalar}

    def testi_sina(self, yol, dosya):
        """Geçici kopyada küçük hatalar yapıp testlerin bunları yakalayıp yakalamadığına bakar (C78)."""
        kok = Path(yol).resolve()
        komut, hedef = self.proje_bilgi_oku(kok).get("test_komutu"), (kok / dosya).resolve()
        if not komut:
            raise Hata("Önce projenin test komutunu yaz.")
        if not hedef.is_relative_to(kok) or not hedef.is_file():
            raise Hata("Dosya bulunamadı.")
        with self.kilit:
            if str(kok) in self.sinamalar:
                raise Hata("Bu projede testler zaten sınanıyor.")
            dur = self.sinamalar[str(kok)] = threading.Event()

        def calis():
            try:
                v = ileri.mutasyon_sina(hedef, komut, kok, satirlar=gelismis.degisen_satirlar(kok).get(dosya), dur=dur.is_set,
                                        calistir=lambda k, klasor, sure: kabukta(k, klasor, sure))
            except (OSError, ValueError, RuntimeError) as hata:
                v = {"hata": str(hata)}
            finally:
                with self.kilit:
                    self.sinamalar.pop(str(kok), None)
            if self.acik:
                self.yayinla(tur="sinama", yol=yol, dosya=dosya, sonuc=v)
        threading.Thread(target=calis, daemon=True).start()
        return {}

    def sinamayi_durdur(self, yol):
        if dur := self.sinamalar.get(str(Path(yol).resolve())):
            dur.set()
        return {}

    # --- panel eklentileri ---
    def eklenti_ac(self, kimlik, acik):
        """Eklenti kullanıcı açmadan çalışmaz."""
        if not any(e["id"] == kimlik for e in self._eklentiler()):
            raise Hata("Eklenti bulunamadı.")
        with self.kilit, self.db:
            acilan = set(self._acik_eklentiler())
            (acilan.add if acik is True else acilan.discard)(kimlik)
            self.db.execute("INSERT OR REPLACE INTO ayar VALUES ('eklentiler',?)", (json.dumps(sorted(acilan)),))
        return self.panel_eklentileri()

    def _acik_eklentiler(self):
        with self.kilit:
            r = self.db.execute("SELECT deger FROM ayar WHERE ad='eklentiler'").fetchone()
        return json.loads(r[0]) if r else []

    def _eklentiler(self):
        return [e for e in ileri.panel_eklentilerini_yukle(self.klasor / "eklentiler") if e["betik"]]

    def panel_eklentileri(self):
        acik = self._acik_eklentiler()
        return {"klasor": str(self.klasor / "eklentiler"),
                "eklentiler": [{**e, "acik": e["id"] in acik and not self.guvenli} for e in self._eklentiler()]}

    def eklenti_verisi(self, kimlik, yol=None, no=None):
        """Eklentinin yalnızca bildirdiği izinlerin verisi. Mesaj içeriği hiçbir izinle verilmez."""
        e = next((e for e in self.panel_eklentileri()["eklentiler"] if e["id"] == kimlik and e["acik"]), None)
        if not e:
            raise Hata("Eklenti açık değil.")
        veri = {}
        if yol and "okuma" in e["izinler"]:
            kok = Path(yol)
            veri["proje"] = {"ad": kok.name, "degisen": [d for _, d in isakisi.degisen(kok)][:200] if isler.kartlar_olur(kok) else []}
        if yol and "proje_bilgi" in e["izinler"]:
            veri["bilgi"] = self.proje_bilgi_oku(yol)
        if "sohbet_ozeti" in e["izinler"]:
            veri["sohbetler"] = [{k: s[k] for k in ("no", "baslik", "ajan", "hal")} for s in self.liste()["sohbetler"]
                                 if not yol or s["yol"] == yol]
        return veri

    def eklenti_sayfasi(self, kimlik):
        """Yalıtılmış çerçevede açılacak sayfa; kapalı ya da bilinmeyen eklentide None."""
        e = next((e for e in self.panel_eklentileri()["eklentiler"] if e["id"] == kimlik and e["acik"]), None)
        if not e:
            return None
        betik = (Path(e["klasor"]) / "panel.js").read_text("utf-8").replace("</", "<\\/")
        return ("<!DOCTYPE html><html lang=\"tr\"><meta charset=\"utf-8\"><style>body{font:14px system-ui;margin:12px;color-scheme:light dark}"
                f"</style><div id=\"panel\"></div><script>{betik}</script></html>").encode("utf-8")
