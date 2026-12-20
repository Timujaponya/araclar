"""pencere/ testleri (gerçek asistan ve tarayıcı açmadan): python -m unittest test_pencere.py"""
import http.client
import json
import sqlite3
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from asistanlar.temel import Izin, Kota, KotaBitti, Oturum
from pencere import kayit, gerial, isler, merkez, sunucu
from pencere.sunucu import Sunucu, acik_pencere


class Sahte(Oturum):
    """Mesaja göre davranan asistan."""
    BASLIK, KOMUT = "Sahte", "python"
    KIPLER = {m: m for m in ("planla", "sor", "duzenle", "otomatik")}
    gelen = []

    def baslat(self):
        self.kanal = type("K", (), {"surec": type("S", (), {"poll": staticmethod(lambda: None)}),
                                    "__exit__": lambda *_: None})()
        self.kimlik = self.kimlik or type(self).__name__ + "-1"

    def tur(self, mesaj):
        type(self).gelen.append(mesaj)
        son = mesaj.rsplit("\n", 1)[-1]
        yield "metin", "bir "
        yield "metin", "iki"
        if son == "kota":
            yield "kota", [Kota("5 saat", 100, 5)]
            raise KotaBitti("doldu")
        if son == "plan":
            yield "plan", "1. yaz"
        if son == "bekle":
            while not self.durduruldu:
                time.sleep(0.01)
        if son.startswith("yaz"):
            izin = Izin("dosya", str(self.kok / "a.txt"), yeni="bir\nüç\n")
            yield "izin", izin
            if self.kabul:
                (self.kok / "a.txt").write_text("bir\nüç\n", "utf-8", newline="\n")

    def izin_gonder(self, izin, kabul):
        self.kabul = kabul

    def durdur_gonder(self):
        pass


class Ikinci(Sahte):
    BASLIK = "İkinci"
    KIPLER = {"planla": 1, "sor": 1, "duzenle": 1}
    gelen = []


class Temel(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(gecici.cleanup)
        self.kok = Path(gecici.name).resolve() / "proje"
        self.kayit = self.kok.parent / "kayit"
        self.kok.mkdir()
        self.kayit.mkdir()
        (self.kok / "a.txt").write_bytes(b"bir\niki\n")
        for komut in (["init", "-q"], ["config", "user.email", "a@b"], ["config", "user.name", "a"],
                      ["config", "core.autocrlf", "false"], ["add", "."], ["commit", "-qm", "ilk"]):
            subprocess.run(["git", "-C", str(self.kok), *komut], check=True, capture_output=True)
        Sahte.gelen, Ikinci.gelen = [], []
        sahteler = {"sahte": Sahte, "ikinci": Ikinci}
        for hedef in ("pencere.merkez.ADAPTORLER", "asistanlar.gecis.ADAPTORLER", "asistanlar.ADAPTORLER"):
            yama = patch.dict(hedef, sahteler, clear=True)
            yama.start()
            self.addCleanup(yama.stop)
        yama = patch("pencere.merkez.cekirdek.projeleri_oku", return_value=[])
        yama.start()
        self.addCleanup(yama.stop)

    def ac(self):
        m = merkez.Merkez(self.kayit)
        self.addCleanup(lambda: m.kapat() if m.acik else None)
        return m

    def bekle(self, kosul, sure=15):
        son = time.monotonic() + sure
        while time.monotonic() < son:
            if (deger := kosul()):
                return deger
            time.sleep(0.01)
        self.fail("beklenen olmadı")

    def bitir(self, m):
        self.bekle(lambda: not m.mesgul())

    def izin(self, m, no):
        return self.bekle(lambda: next((o for o in m.sohbet(no)["turlar"][-1]["ogeler"]
                                        if o.get("karar") == "bekliyor"), None))


class KayitTestleri(Temel):
    def test_tek_istek_taslak_ve_secili_silme(self):
        m = self.ac()
        yol = str(self.kok)
        m.taslak_yaz(yol, "ilk", "a")
        m.kapat()
        m = self.ac()
        self.assertEqual(m.acilis()["taslaklar"][yol]["metin"], "ilk")
        sonuc = m.gonder("ilk", yol=yol, ajan="sahte", istek="a")
        self.assertEqual(m.gonder("ilk", yol=yol, ajan="sahte", istek="a"), sonuc)
        self.bitir(m)
        self.assertNotIn(yol, m.acilis()["taslaklar"])
        m.kapat()
        m = self.ac()
        self.assertEqual(m.gonder("ilk", yol=yol, ajan="sahte", istek="a"), sonuc)
        self.assertEqual(len(Sahte.gelen), 1)
        m.taslak_yaz(str(sonuc["no"]), "devam", "b")
        diger = m.gonder("yeni", yol=yol, ajan="sahte", istek="c")
        self.bitir(m)
        m.hepsini_sil([sonuc["no"]])
        self.assertEqual([s["no"] for s in m.liste()["sohbetler"]], [diger["no"]])
        self.assertFalse(m.acilis()["taslaklar"])

    def test_disk_yazilamazsa_yanit_bellekte(self):
        m = self.ac()
        m.db.execute("""CREATE TRIGGER dolu BEFORE UPDATE OF yanit ON tur
            BEGIN SELECT RAISE(ABORT, 'disk full'); END""")
        no = m.gonder("merhaba", yol=str(self.kok), ajan="sahte")["no"]
        self.bitir(m)
        self.assertEqual(m.sohbet(no)["turlar"][0]["kurtarma"], "bir iki")

    def test_kurtarma_salt_okunur(self):
        db = self.kayit / "eski.sqlite3"
        with sqlite3.connect(db) as bag:
            bag.executescript("""CREATE TABLE sohbet(id INTEGER PRIMARY KEY, yol TEXT, baslik TEXT);
                CREATE TABLE tur(id INTEGER PRIMARY KEY, sohbet INTEGER, mesaj TEXT, yanit TEXT, ajan TEXT, durum TEXT);
                INSERT INTO sohbet VALUES(1,'a','ilk'),(2,'b','bozuk'),(3,'c','son');
                INSERT INTO tur VALUES(1,2,'x',CAST(X'FF' AS TEXT),'a','tamam');""")
        bag.close()
        once = db.read_bytes()
        hedef = self.kayit / "sonuc.jsonl"
        self.assertEqual(kayit.kurtar(db, hedef), (2, 1))
        self.assertEqual(db.read_bytes(), once)
        with self.assertRaises(FileExistsError):
            kayit.kurtar(db, hedef)
        with self.assertRaises(sqlite3.Error):
            kayit.sina(hedef)


class MerkezTestleri(Temel):
    def test_durum_olcut_ve_komut_klasoru(self):
        m = self.ac()
        no = m.gonder("selam", yol=str(self.kok), ajan="sahte")["no"]
        self.bitir(m)
        bilgi = m.durum_satiri(no)
        self.assertTrue(bilgi["dal"])
        self.assertEqual(bilgi["sayi"], 0)
        m.incele(no, "ikinci", "Test kapsamı")
        self.bitir(m)
        self.assertIn("Test kapsamı", Ikinci.gelen[-1])
        izin = Izin("komut", "ls", klasor="alt")
        self.assertEqual(merkez.izin_ogesi("1", izin, self.kok)["klasor"], "alt")
        self.assertTrue(merkez.izin_ogesi("2", Izin("komut", "ls"), self.kok)["varsayilan"])

    def test_onay_fark_ve_geri_alma(self):
        m = self.ac()
        no = m.gonder("yaz", yol=str(self.kok), ajan="sahte")["no"]
        oge = self.izin(m, no)
        self.assertEqual((oge["baslik"], oge["eklenen"], oge["silinen"]), ("a.txt", 1, 1))
        self.assertIn([2, "+", "üç"], oge["fark"])
        self.assertEqual(m.liste()["sohbetler"][0]["hal"], "bekliyor")
        with self.assertRaises(merkez.Hata):
            m.yanitla(no, "yanlis", True)
        m.yanitla(no, oge["no"], True)
        self.bitir(m)
        tur = m.sohbet(no)["turlar"][-1]
        self.assertEqual([o["tur"] for o in tur["ogeler"]], ["metin", "izin", "degisen"])
        self.assertEqual(tur["ogeler"][0]["metin"], "bir iki")
        self.assertEqual((tur["ogeler"][2]["dosyalar"], tur["ogeler"][2]["geri"]), (["a.txt"], True))
        m.geri_al(no, tur["no"])
        self.assertEqual((self.kok / "a.txt").read_bytes(), b"bir\niki\n")
        with self.assertRaises(merkez.Hata):
            m.geri_al(no, tur["no"])
        m.gonder("selam", no=no)
        self.bitir(m)
        self.assertIn("kullanıcı geri aldı: a.txt", Sahte.gelen[-1])
        m.gonder("selam", no=no)
        self.bitir(m)
        self.assertEqual(Sahte.gelen[-1], "selam")

    def test_vazgecince_dosya_degismez(self):
        m = self.ac()
        no = m.gonder("yaz", yol=str(self.kok), ajan="sahte")["no"]
        m.yanitla(no, self.izin(m, no)["no"], False)
        self.bitir(m)
        self.assertEqual([o.get("karar") for o in m.sohbet(no)["turlar"][0]["ogeler"]], [None, "ret"])
        self.assertEqual((self.kok / "a.txt").read_bytes(), b"bir\niki\n")

    def test_asistan_degisince_gecmis_aktarilir_ve_yeniden_acilir(self):
        m = self.ac()
        no = m.gonder("selam", yol=str(self.kok), ajan="sahte", mod="otomatik")["no"]
        self.bitir(m)
        self.assertEqual(m.sec(no, "ikinci", "otomatik"), {"ajan": "ikinci", "mod": "sor"})
        m.gonder("devam", no=no)
        self.bitir(m)
        self.assertIn("Kullanıcı: selam", Ikinci.gelen[-1])
        m.kapat()
        m = self.ac()
        s = m.sohbet(no)
        self.assertEqual((s["ajan"], [t["ajan"] for t in s["turlar"]]), ("ikinci", ["sahte", "ikinci"]))
        m.gonder("tekrar", no=no)
        self.bitir(m)
        self.assertEqual(Ikinci.gelen[-1], "tekrar")  # kendi oturumunu sürdürür, geçmiş yeniden gönderilmez
        m.sec(no, "sahte", "sor")
        m.gonder("geri", no=no)
        self.bitir(m)
        self.assertIn("Kullanıcı: tekrar", Sahte.gelen[-1])
        self.assertNotIn("Kullanıcı: selam", Sahte.gelen[-1])

    def test_ayni_klasorde_tek_yazan(self):
        m = self.ac()
        no = m.gonder("bekle", yol=str(self.kok), ajan="sahte")["no"]
        soru = m.gonder("selam", yol=str(self.kok), ajan="ikinci", yer="yine")["sor"]  # pencere içi çakışma geçilemez
        self.assertIn("Sahte çalışıyor", soru["metin"])
        self.assertEqual([s[0] for s in soru["secenekler"]], ["kopya"])
        m.gonder("selam", yol=str(self.kok), ajan="ikinci", mod="planla")
        with self.assertRaises(merkez.Hata):
            m.sil(no)
        m.durdur(no)
        self.bitir(m)
        self.assertEqual(m.sohbet(no)["turlar"][0]["durum"], "Durduruldu")
        m.sil(no)
        self.assertEqual(len(m.liste()["sohbetler"]), 1)

    def test_izin_beklerken_durdurma(self):
        m = self.ac()
        no = m.gonder("yaz", yol=str(self.kok), ajan="sahte")["no"]
        self.izin(m, no)
        m.durdur(no)
        self.bitir(m)
        tur = m.sohbet(no)["turlar"][0]
        self.assertEqual((tur["durum"], tur["ogeler"][1]["karar"]), ("Durduruldu", "durduruldu"))
        self.assertEqual((self.kok / "a.txt").read_bytes(), b"bir\niki\n")

    def test_kota_ve_plan(self):
        m = self.ac()
        no = m.gonder("kota", yol=str(self.kok), ajan="sahte")["no"]
        self.bitir(m)
        self.assertIn("kotası doldu", m.sohbet(no)["turlar"][0]["durum"])
        self.assertEqual(m.sohbet(no)["kota"][0]["kullanilan"], 100)
        son = m.sohbet(no)["kota"]
        self.assertGreater(son[0]["okundu"], 0)
        m._kota("sahte", [])
        self.assertEqual(m.acilis()["kotalar"]["sahte"], son)
        no = m.gonder("plan", yol=str(self.kok), ajan="sahte", mod="planla")["no"]
        self.bitir(m)
        self.assertEqual(m.liste()["sohbetler"][0]["hal"], "plan")

    def test_eski_kayitlar_korunur(self):
        db = sqlite3.connect(self.kayit / "sohbetler.sqlite3")
        db.executescript(f"""
            CREATE TABLE proje(yol TEXT PRIMARY KEY);
            CREATE TABLE sohbet(id INTEGER PRIMARY KEY, yol TEXT, baslik TEXT);
            CREATE TABLE tur(id INTEGER PRIMARY KEY, sohbet INTEGER, ajan TEXT, model TEXT, mesaj TEXT,
                yanit TEXT DEFAULT '', durum TEXT DEFAULT 'yarım', oturum TEXT);
            INSERT INTO sohbet VALUES (1, '{self.kok}', 'eski');
            INSERT INTO tur VALUES (1, 1, 'İkinci', 'Varsayılan', 'soru', 'yanıt', 'tamam', NULL);""")
        db.close()
        m = self.ac()
        yedek, = self.kayit.glob("sohbet-yedek-*.sqlite3")
        self.assertEqual(kayit.sina(yedek), 1)
        s = m.sohbet(1)
        self.assertEqual((s["ajan"], s["turlar"][0]["ogeler"]), ("ikinci", [{"tur": "metin", "metin": "yanıt"}]))
        self.assertEqual(m.acilis()["projeler"][0]["yol"], str(self.kok))
        m.gonder("devam", no=1)
        self.bitir(m)
        self.assertIn("Kullanıcı: soru", Ikinci.gelen[-1])


class DevirTestleri(Temel):
    def test_diger_kopyada_devral_ve_sonradan_degisenleri_goster(self):
        m = self.ac()
        m.klasor_ekle(str(self.kok))
        kopya = Path(isler.kopya_ac(self.kok, "test"))
        isler.kart_yaz(kopya, "test", "ikinci", "beklemede", gorev="diğer dal")
        is_, = m.bekleyenler()["isler"]
        self.assertEqual(Path(is_["yol"]), kopya)
        no = m.devral(is_["yol"], is_["kart"], "sahte")["no"]
        self.bitir(m)
        self.assertEqual(Path(m.sohbet(no)["yol"]), kopya)
        (kopya / "a.txt").write_text("yeni", encoding="utf-8")
        self.assertIn("a.txt", " ".join(m.gecis_ozeti(no)["satirlar"]))

    def test_devral_yarisi(self):
        from concurrent.futures import ThreadPoolExecutor
        d = isler.devir
        d.kart_yaz(d.kayit_klasoru(self.kok), "ilk", dict(d.git_bilgisi(self.kok), zaman=d.simdi(), durum="aktif"))
        basla = threading.Barrier(2)

        def dene(ad):
            basla.wait(timeout=5)
            try:
                d.devral(self.kok, ad, "ilk")
                return True
            except d.Hata:
                return False

        with ThreadPoolExecutor(2) as havuz:
            self.assertEqual(sum(havuz.map(dene, ["codex", "claude"])), 1)
        self.assertEqual(self.kartlar()["ilk"]["durum"], "devredildi")

    def test_ozet_komut_surum_degisim_ve_gizleme(self):
        m = self.ac()
        c = merkez.Canli(1, self.kok, "ikinci", "sor")
        c.komut("a", "python -m unittest", "başladı")
        c.komut("a", None, "başarılı")
        c.komut("b", "npm run build", "başladı")
        merkez.Merkez._kart_bitir(c, "xyz", "Durduruldu", "dene", [], c.test, gerial.goruntu(self.kok))
        (self.kok / "a.txt").write_text("son", encoding="utf-8")
        yol = str(self.kok)
        o = m.devral_onizle(yol, "ikinci-xyz")
        self.assertIn("a.txt", o["yollar"])
        self.assertRegex(o["metin"], r"unittest @ [a-f0-9]+")
        self.assertIn("Son başarılı komut: python", o["metin"])
        self.assertIn("Sonucu alınamayan komut: npm", o["metin"])
        with self.assertRaises(merkez.Hata):
            m.devral(yol, "ikinci-xyz", "sahte", onizleme="eski")
        m.devral(yol, "ikinci-xyz", "sahte", gizle=["a.txt"], onizleme=o["metin"])
        self.bitir(m)
        self.assertNotIn("a.txt", Sahte.gelen[-1])

    def kartlar(self):
        return isler.kartlar(self.kok)

    def test_kart_her_turda_guncellenir_ve_asistanla_degisir(self):
        m = self.ac()
        no = m.gonder("yaz", yol=str(self.kok), ajan="sahte")["no"]
        oge = self.izin(m, no)
        (ad, kart), = self.kartlar().items()
        self.assertEqual((ad.partition("-")[0], kart["durum"], kart["gorev"]), ("sahte", "aktif", "yaz"))
        m.yanitla(no, oge["no"], True)
        self.bitir(m)
        kart = self.kartlar()[ad]
        self.assertEqual((kart["durum"], kart["alan"]), ("beklemede", ["a.txt"]))
        m.sec(no, "ikinci", "sor")
        m.gonder("kota", no=no)
        self.bitir(m)
        self.assertIn("a.txt", Ikinci.gelen[-1])  # commit edilmemiş dosyalar devralana söylenir
        yeni = next(a for a in self.kartlar() if a.startswith("ikinci-"))
        self.assertEqual(self.kartlar()[ad]["devralan"], yeni)
        self.assertIn("Yarıda kesildi", self.kartlar()[yeni]["sonraki"])
        self.assertEqual(m.bekleyenler()["isler"], [])  # kendi sohbetleri dış iş sayılmaz
        m.bitir(no)
        self.assertEqual((self.kartlar()[yeni]["durum"], m.liste()["sohbetler"][0]["hal"]), ("bitti", "bitti"))

    def test_disaridaki_is_devralinir(self):
        devir = isler.devir
        kart = {"gorev": "Toplamayı düzelt", "sonraki": "a.txt testini çalıştır", "durum": "beklemede", "zaman": devir.simdi(), **devir.git_bilgisi(self.kok)}
        devir.kart_yaz(devir.kayit_klasoru(self.kok), "codex", kart)
        m = self.ac()
        m.klasor_ekle(str(self.kok))
        b = m.bekleyenler()
        self.assertEqual([(i["kart"], i["baslik"]) for i in b["isler"]], [("codex", "Toplamayı düzelt")])
        self.assertEqual(b["projeler"][0]["yol"], str(self.kok))
        no = m.devral(str(self.kok), "codex", "sahte", ek="acele et")["no"]
        self.bitir(m)
        self.assertIn("a.txt testini çalıştır", Sahte.gelen[-1])
        self.assertTrue(Sahte.gelen[-1].endswith("acele et"))
        self.assertEqual(m.sohbet(no)["baslik"], "Toplamayı düzelt")
        self.assertTrue(self.kartlar()["codex"]["devralan"].startswith("sahte-"))
        with self.assertRaises(merkez.Hata):
            m.devral(str(self.kok), "codex", "ikinci")

    def test_disarida_calisan_varken_sorar_ve_ayri_kopya_acar(self):
        devir = isler.devir
        kart = {"gorev": "x", "durum": "aktif", "zaman": devir.simdi(), **devir.git_bilgisi(self.kok)}
        devir.kart_yaz(devir.kayit_klasoru(self.kok), "codex", kart)
        m = self.ac()
        soru = m.gonder("selam", yol=str(self.kok), ajan="sahte")["sor"]
        self.assertEqual([s[0] for s in soru["secenekler"]], ["kopya", "yine"])
        self.assertEqual(m.liste()["sohbetler"], [])
        no = m.gonder("selam", yol=str(self.kok), ajan="sahte", yer="kopya")["no"]
        self.bitir(m)
        kopya = Path(m.sohbet(no)["yol"])
        self.assertNotEqual(kopya, self.kok)
        self.assertTrue((kopya / "a.txt").is_file())
        self.assertNotIn("sor", m.gonder("selam", yol=str(self.kok), ajan="sahte", yer="yine"))
        self.bitir(m)

    def test_giris_hatasi_ne_yapilacagini_soyler(self):
        def tur(s, mesaj):
            raise RuntimeError("Failed to authenticate")
            yield
        m = self.ac()
        with patch.object(Sahte, "tur", tur):
            no = m.gonder("selam", yol=str(self.kok), ajan="sahte")["no"]
            self.bitir(m)
        self.assertIn("giriş yap", m.sohbet(no)["turlar"][0]["durum"])

    def test_skill_ac_kapat(self):
        m = self.ac()
        s = m._skill()
        veri = {"skiller": {"inceleme": s.kayit("inceleme", "Kodu okur", "", "Oku", ["claude"])}}
        with patch.object(s, "oku", return_value=veri), patch.object(merkez, "ADAPTORLER", {"claude": Sahte, "codex": Ikinci}):
            self.assertEqual(m.skill_ac(str(self.kok), "inceleme", "claude", True)["kutuphane"][0]["asistanlar"], {"claude": True, "codex": False})
            self.assertTrue((self.kok / ".claude/skills/inceleme/SKILL.md").is_file())
            self.assertFalse(m.skill_ac(str(self.kok), "inceleme", "claude", False)["kutuphane"][0]["asistanlar"]["claude"])
            with self.assertRaises(merkez.Hata):
                m.skill_ac(str(self.kok), "yok", "claude", True)

    def test_ikinci_gorus_asistani_degistirmez(self):
        m = self.ac()
        no = m.gonder("selam", yol=str(self.kok), ajan="sahte", mod="duzenle")["no"]
        self.bitir(m)
        m.incele(no, "ikinci")
        self.bitir(m)
        s = m.sohbet(no)
        self.assertEqual((s["ajan"], s["mod"], [t["ajan"] for t in s["turlar"]]), ("sahte", "duzenle", ["sahte", "ikinci"]))
        m.gonder("devam", no=no)
        self.bitir(m)
        self.assertIn("İkinci: bir iki", Sahte.gelen[-1])

    def test_onceki_yanita_donus(self):
        m = self.ac()
        no = m.gonder("yaz", yol=str(self.kok), ajan="sahte")["no"]
        m.yanitla(no, self.izin(m, no)["no"], True)
        self.bitir(m)
        with patch.object(Sahte, "tur", lambda s, mesaj: iter([(s.kok / "b.txt").write_text("yeni") and ("metin", "x")])):
            m.gonder("ikinci", no=no)
            self.bitir(m)
        ilk = m.sohbet(no)["turlar"][0]["no"]
        (self.kok / "a.txt").write_bytes(b"elle")
        with self.assertRaisesRegex(merkez.Hata, "a.txt"):
            m.geri_al(no, ilk)
        self.assertTrue((self.kok / "b.txt").exists())
        (self.kok / "a.txt").write_bytes("bir\nüç\n".encode())
        m.geri_al(no, ilk)
        self.assertEqual((self.kok / "a.txt").read_bytes(), b"bir\niki\n")
        self.assertFalse((self.kok / "b.txt").exists())

    def test_ani_kapanma_karti_beklemeye_alir(self):
        m = self.ac()
        no = m.gonder("selam", yol=str(self.kok), ajan="sahte")["no"]
        self.bitir(m)
        with m.db:
            m.db.execute("UPDATE tur SET durum='çalışıyor'")
        m.kapat()
        m = self.ac()
        self.assertEqual(m.liste()["sohbetler"][0]["hal"], "yarım")
        kart, = self.kartlar().values()
        self.assertEqual(kart["durum"], "beklemede")
        self.assertIn("aniden kapandı", kart["sonraki"])


class SurumTestleri(Temel):
    def test_ana_dal_ilerleyince_uyarir(self):
        def git(*a):
            return isler.devir.git(self.kok, *a)
        git("branch", "-M", "main")
        kurulum = self.kayit / "kurulum.json"
        kurulum.write_text(json.dumps({"depo": str(self.kok / ".git"), "commit": git("rev-parse", "HEAD")}), "utf-8")
        self.assertEqual(isler.yeni_surum(kurulum), "")
        (self.kok / "a.txt").write_text("yeni", "utf-8")
        git("commit", "-qam", "yeni")
        self.assertIn("kur.py yukle", isler.yeni_surum(kurulum))
        self.assertEqual(isler.yeni_surum(self.kayit / "yok.json"), "")


class AyarTestleri(Temel):
    def test_ayar_mcp_ve_tarayici_oturuma_gider(self):
        m = self.ac()
        with self.assertRaises(merkez.Hata):
            m.ayar_yaz(mod="otomatik")
        with self.assertRaises(merkez.Hata):
            m.mcp_yaz("uzak", "http://ornek.com/mcp")
        m.mcp_yaz("belge", "https://ornek.com/mcp")
        m.mcp_yaz("kapali", "https://ornek.com/mcp", acik=False)
        m.ayar_yaz(tarayici=True)
        m.ayar_yaz(ajan="sahte", model="hizli")
        cikti = self.kayit / "tarayici-cikto"
        cikti.mkdir()
        m.tarayici.cikti = cikti

        def tur(s, mesaj):
            s.kullanilan = s.mcp, s.model
            izin = Izin("arac", "tarayici · browser_take_screenshot")
            yield "izin", izin
            (cikti / "a.png").write_bytes(b"resim")
            yield "metin", "oldu"
        with patch.object(m.tarayici, "ac", return_value="http://localhost:1/mcp"), patch.object(Sahte, "tur", tur):
            no = m.gonder("dene", yol=str(self.kok), ajan="sahte")["no"]
            m.yanitla(no, self.izin(m, no)["no"], True)
            self.bitir(m)
        self.assertEqual(m.oturumlar[no].oturum.kullanilan,
                         ({"belge": "https://ornek.com/mcp", "tarayici": "http://localhost:1/mcp"}, "hizli"))
        resim = next(o for o in m.sohbet(no)["turlar"][0]["ogeler"] if o["tur"] == "resim")
        self.assertTrue(m.resim(no, resim["ad"])["veri"].startswith("data:image/png;base64,"))
        with self.assertRaises(merkez.Hata):
            m.resim(no, "../../sohbetler.sqlite3")
        m.hepsini_sil()
        self.assertEqual(m.liste()["sohbetler"], [])
        self.assertFalse((self.kayit / "goruntuler" / str(no)).exists())


class GeriAlTestleri(Temel):
    def oku(self):
        return gerial.goruntu(self.kok)

    def test_yeni_silinen_ve_onceden_degismis(self):
        (self.kok / "b.txt").write_bytes(b"kullanicinin\r\nisi\n")
        once = self.oku()
        (self.kok / "a.txt").unlink()
        (self.kok / "b.txt").write_bytes(b"asistan")
        (self.kok / "alt").mkdir()
        (self.kok / "alt/ç.txt").write_bytes(b"yeni")
        sonra = self.oku()
        self.assertEqual(gerial.degisenler(self.kok, once, sonra), (["a.txt", "alt/ç.txt", "b.txt"], True))
        gerial.geri_al(self.kok, once, sonra)
        self.assertEqual((self.kok / "a.txt").read_bytes(), b"bir\niki\n")
        self.assertEqual((self.kok / "b.txt").read_bytes(), b"kullanicinin\r\nisi\n")
        self.assertFalse((self.kok / "alt").exists())

    def test_sonradan_degisene_ve_gizliye_dokunmaz(self):
        once = self.oku()
        (self.kok / "a.txt").write_bytes(b"asistan")
        (self.kok / "b.txt").write_bytes(b"asistan")
        sonra = self.oku()
        (self.kok / "b.txt").write_bytes(b"kullanici")
        with self.assertRaisesRegex(ValueError, "b.txt"):
            gerial.geri_al(self.kok, once, sonra)
        self.assertEqual((self.kok / "a.txt").read_bytes(), b"asistan")
        (self.kok / ".env").write_bytes(b"x")
        self.assertEqual(self.oku()["dosyalar"][".env"], "?")
        self.assertFalse(gerial.degisenler(self.kok, once, self.oku())[1])
        self.assertIsNone(gerial.goruntu(self.kayit))


    def test_satir_sonu_korunur(self):
        subprocess.run(["git", "-C", str(self.kok), "config", "core.autocrlf", "true"], check=True)
        for once_ki in (b"bir\niki\n", b"bir\r\niki\r\n"):
            (self.kok / "a.txt").write_bytes(once_ki)
            subprocess.run(["git", "-C", str(self.kok), "add", "a.txt"], check=True, capture_output=True)
            once = self.oku()
            (self.kok / "a.txt").write_bytes(once_ki.replace(b"iki", b"uc"))
            gerial.geri_al(self.kok, once, self.oku())
            self.assertEqual((self.kok / "a.txt").read_bytes(), once_ki)


class AcilisTestleri(unittest.TestCase):
    def test_ikinci_acilis_calisan_turlara_dokunmaz(self):
        with tempfile.TemporaryDirectory() as dizin, patch.object(
                sunucu, "ozel_klasor", return_value=Path(dizin)), patch.object(
                sunucu, "calistir", return_value=0) as baslat, patch("sys.stderr"):
            kilit = sqlite3.connect(Path(dizin) / "pencere.kilit")
            try:
                kilit.execute("BEGIN EXCLUSIVE")
                with patch.object(sunucu, "acik_pencere", side_effect=[None, "adres"]), patch.object(
                        sunucu, "pencere_ac") as ac:
                    self.assertEqual(sunucu.main([]), 0)
                    ac.assert_called_once_with("adres", Path(dizin))
                (Path(dizin) / "pencere.json").write_text("{}", encoding="utf-8")
                self.assertEqual(sunucu.main([]), 1)
                baslat.assert_not_called()
            finally:
                kilit.close()
            self.assertEqual(sunucu.main([]), 0)
            baslat.assert_called_once()


class SunucuTestleri(Temel):
    def setUp(self):
        super().setUp()
        self.m = self.ac()
        self.s = Sunucu(self.m)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)

    def iste(self, yontem, yol, govde=None, **baslik):
        b = http.client.HTTPConnection("127.0.0.1", self.s.server_port, timeout=10)
        self.addCleanup(b.close)
        b.request(yontem, yol, None if govde is None else json.dumps(govde),
                  {k.replace("_", "-"): v for k, v in baslik.items()})
        return b.getresponse()

    def test_anahtar_host_ve_kaynak(self):
        k = self.s.anahtar
        govde = {"islem": "liste"}
        self.assertEqual(self.iste("POST", "/islem", govde).status, 403)
        self.assertEqual(self.iste("GET", "/olaylar").status, 403)
        self.assertEqual(self.iste("POST", "/islem", govde, X_Anahtar="é").status, 403)
        self.assertEqual(self.iste("POST", "/islem", govde, X_Anahtar=k, Host="kotu.example").status, 403)
        self.assertEqual(self.iste("POST", "/islem", govde, X_Anahtar=k, Origin="http://kotu.example").status, 403)
        self.assertEqual(self.iste("POST", "/islem", govde, X_Anahtar=k).status, 200)
        self.assertEqual(self.iste("POST", "/islem", {"islem": "kapat"}, X_Anahtar=k).status, 409)
        self.assertEqual(self.iste("GET", "/../merkez.py").status, 404)
        sayfa = self.iste("GET", "/")
        self.assertIn("default-src 'none'", sayfa.headers["Content-Security-Policy"])
        self.assertNotIn(k, sayfa.read().decode())
        kayit = self.kayit / "pencere.json"
        kayit.write_text(json.dumps({"port": self.s.server_port, "anahtar": k}))
        self.assertTrue(acik_pencere(kayit).endswith("#" + k))
        kayit.write_text(json.dumps({"port": self.s.server_port, "anahtar": "x"}))
        self.assertIsNone(acik_pencere(kayit))

    def test_olay_akisi(self):
        akis = self.iste("GET", "/olaylar", X_Anahtar=self.s.anahtar)
        self.assertEqual(akis.readline(), b"\n")
        y = self.iste("POST", "/islem", {"islem": "gonder", "veri": {"mesaj": "selam", "yol": str(self.kok), "ajan": "sahte"}},
                      X_Anahtar=self.s.anahtar)
        no = json.loads(y.read())["veri"]["no"]
        gelen = []
        while [o["tur"] for o in gelen][-2:] != ["sohbet", "liste"] or len(gelen) < 4:
            if (satir := akis.readline().strip()):
                gelen.append(json.loads(satir))
        numaralar = [o["olayNo"] for o in gelen]
        self.assertEqual(numaralar, sorted(set(numaralar)))
        sohbet = self.m.sohbet(no)
        self.assertGreaterEqual(sohbet["olayNo"], max(numaralar))
        self.assertEqual(sohbet["turlar"][-1]["ogeler"][0]["metin"], "bir iki")
        self.assertIn({"tur": "metin", "sohbet": no, "sira": 0, "bas": 4, "metin": "iki"},
                      [{k: v for k, v in o.items() if k != "olayNo"} for o in gelen])


if __name__ == "__main__":
    unittest.main()
