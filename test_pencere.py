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

    def test_kota_esigi_ve_davranisi(self):
        self.m.ayar_yaz(ajan="sahte", model="ozel-model")
        ayar = self.m.ayar_yaz(ajan="sahte", kota_esik=30, kota_davranis="oner")
        self.assertEqual(ayar["asistan"]["sahte"]["model"], "ozel-model")
        self.assertEqual(ayar["kota"]["sahte"], {"esik": 30, "davranis": "oner"})
        with self.assertRaises(merkez.Hata):
            self.m.ayar_yaz(ajan="sahte", kota_esik=99)
        with self.assertRaises(merkez.Hata):
            self.m.ayar_yaz(ajan="sahte", kota_esik=True)
        with self.assertRaises(merkez.Hata):
            self.m.ayar_yaz(ajan="sahte", kota_davranis="bilinmeyen")

        self.m.kotalar["sahte"] = [{"ad": "Günlük", "kullanilan": 75, "yenilenme": 0}]
        sor = self.m.gonder("merhaba", yol=str(self.kok), ajan="sahte")
        self.assertEqual(sor["sor"]["tur"], "kota")
        self.assertIn("kalan %25", sor["sor"]["metin"])
        sec = dict(sor["sor"]["secenekler"])
        self.assertIn("ajan:ikinci", sec)
        self.assertIn("devam", sec)

        self.m.ayar_yaz(ajan="sahte", kota_davranis="dur")
        with self.assertRaises(merkez.Hata) as hata:
            self.m.gonder("merhaba", yol=str(self.kok), ajan="sahte")
        self.assertIn("eşik altında", str(hata.exception))

        sonuc = self.m.gonder("merhaba", yol=str(self.kok), ajan="sahte", kota_onay=True)
        self.assertIn("no", sonuc)
        self.bekle(lambda: sonuc["no"] not in self.m.canlilar)

        self.m.ayar_yaz(ajan="sahte", kota_esik=0)
        sonuc2 = self.m.gonder("ikinci", no=sonuc["no"], ajan="sahte")
        self.assertEqual(sonuc2["no"], sonuc["no"])
        self.bekle(lambda: sonuc2["no"] not in self.m.canlilar)

    def test_test_ozeti_hata_ve_gorunum_tercihleri(self):
        cikti = "satir1\nsatir2\nFAIL: test_ornek\nAssertionError: 1 != 2\nsatir5\nsatir6"
        ozet_metin = merkez.hata_ozeti(cikti)
        self.assertIn("FAIL: test_ornek", ozet_metin)
        self.assertIn("satir1", ozet_metin)
        self.m.test_kaydet(self.kok, "pytest -q", "basarili", 1.25)
        self.m.test_kaydet(self.kok, "pytest test_x.py", "basarisiz", 0.45, ozet_metin)
        ozet = self.m.test_ozeti(self.kok)
        self.assertEqual(ozet["basarili"]["komut"], "pytest -q")
        self.assertEqual(ozet["basarili"]["sure"], 1.25)
        self.assertEqual(ozet["basarisiz"]["komut"], "pytest test_x.py")
        self.assertIn("AssertionError", ozet["basarisiz"]["cikti"])

        sonuc = self.m.gonder("merhaba", yol=str(self.kok), ajan="sahte")
        self.bekle(lambda: sonuc["no"] not in self.m.canlilar)
        sohbet = self.m.sohbet(sonuc["no"])
        self.assertIsNotNone(sohbet["turlar"][-1]["sure"])
        satir = self.m.durum_satiri(sonuc["no"])
        self.assertEqual(satir["test_ozeti"]["basarili"]["komut"], "pytest -q")
        self.assertIn("FAIL: test_ornek", satir["son_hata"]["cikti"])

        ayar = self.m.ayar_yaz(gorunum={"yazi": "buyuk", "satir": "rahat", "karsitlik": True})
        self.assertEqual(ayar["gorunum"], {"yazi": "buyuk", "satir": "rahat", "karsitlik": True})
        with self.assertRaises(merkez.Hata):
            self.m.ayar_yaz(gorunum={"yazi": "dev"})

    def test_tam_metin_arama_istemler_proje_bilgi_ve_guvenlik(self):
        from pencere import yardimci
        self.assertEqual(yardimci.komut_etkisi("rm -rf dist")["rozet"], "Yıkıcı")
        self.assertEqual(yardimci.komut_etkisi("git status")["rozet"], "Salt okunur")
        self.assertEqual(yardimci.komut_etkisi("curl https://example.com")["rozet"], "Ağ erişimi")
        maskeli, sayi = yardimci.sir_maskele("token=abc123456789 sk-1234567890abcdef1234")
        self.assertEqual(sayi, 2)
        self.assertNotIn("abc123456789", maskeli)
        self.assertEqual(yardimci.silme_grupla(["a/x.py", "a/y.py", "b.py"])[0]["klasor"], "(kök)")
        png = self.kok / "logo.png"
        png.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00")
        self.assertEqual(yardimci.ikili_bilgi(png)["tur"], "image/png")
        izin = merkez.izin_ogesi("1", Izin("dosya", "logo.png"), self.kok)
        self.assertTrue(izin["ikili"]["ikili"])
        komut_izin = merkez.izin_ogesi("2", Izin("komut", "git push origin main"), self.kok)
        self.assertEqual(komut_izin["etki"]["rozet"], "Ağ erişimi")

        # Kayıtlı istemler (C2)
        istemler = self.m.istem_yaz("İncele", "Değişiklikleri incele")["istemler"]
        self.assertEqual(istemler[0]["ad"], "İncele")
        self.assertEqual(self.m.istem_yaz("İncele", sil=True)["istemler"], [])

        # Proje bilgisi (C64, C65, C67·C68)
        pb = self.m.proje_bilgi_yaz(self.kok, sabit_dosyalar=["README.md"],
                                    kararlar=[{"baslik": "SQLite", "gerekce": "Sıfır bağımlılık"}],
                                    baglantilar=[{"ad": "Repo", "url": "https://example.com"}],
                                    terimler=[{"terim": "Devir", "aciklama": "Asistan geçişi"}])
        self.assertEqual(pb["sabit_dosyalar"], ["README.md"])
        self.assertEqual(self.m.proje_bilgi_oku(self.kok)["terimler"][0]["terim"], "Devir")

        # Otomatik başlık/etiket (C5) ve tam metin arama (C1)
        sonuc = self.m.gonder("Hata düzeltme: benzersiz_kelime_xyz", yol=str(self.kok), ajan="sahte")
        self.bekle(lambda: sonuc["no"] not in self.m.canlilar)
        liste = self.m.liste()["sohbetler"]
        self.assertEqual(liste[0]["etiket"], "hata")
        bulunan = self.m.ara("benzersiz_kelime_xyz")["sonuclar"]
        self.assertEqual(len(bulunan), 1)
        self.assertEqual(bulunan[0]["no"], sonuc["no"])

        # Geçiş özeti bağlam boyutu ve devredilmeyen izinler (Y65, C63)
        gecis = self.m.gecis_ozeti(sonuc["no"], hedef_ajan="ikinci")
        self.assertGreater(gecis["baglam"]["toplam"], 0)
        self.assertTrue(any("otomatik" in s for s in gecis["devredilmeyen"]))

        # Saklama süresi (C50) ve bildirim (C56)
        self.m.ayar_yaz(bildirim=True, saklama_gun=30)
        self.assertTrue(self.m.ayar_oku()["bildirim"])
        self.m.db.execute("UPDATE sohbet SET zaman=? WHERE id=?", (time.time() - 40 * 86400, sonuc["no"]))
        self.m.db.commit()
        self.assertEqual(self.m.eski_sohbetleri_temizle(30), 1)

    def test_hata_siniflandirma_paralel_dogrulama_guvenli_acilis_bellek_ve_iskelet(self):
        import tracemalloc
        from pencere import yardimci
        from asistanlar.iskelet import IskeletOturum

        # Y30: hata sınıflandırma
        self.assertEqual(yardimci.hata_siniflandir("WinError 2 file not found")["tur"], "kurulum")
        self.assertEqual(yardimci.hata_siniflandir("401 unauthorized sign in")["tur"], "oturum")
        self.assertEqual(yardimci.hata_siniflandir("429 quota rate limit exceeded")["tur"], "kota")
        self.assertEqual(yardimci.hata_siniflandir("connection timed out")["tur"], "ag")

        # Y23: ortak kota model gruplaması
        gruplar = yardimci.model_kota_grupla([{"ad": "claude-opus-4"}, {"ad": "claude-sonnet-4"}, {"ad": "gpt-5"}])
        self.assertEqual({g["grup"] for g in gruplar}, {"Opus kotası", "Sonnet kotası", "OpenAI / Codex kotası"})

        # Y94 & C91: paralel açılış doğrulaması
        dog = self.m.acilis_dogrula()["asistanlar"]
        self.assertEqual(len(dog), 2)
        self.assertTrue(all(x["durum"] == "hazir" for x in dog))

        # C95: güvenli açılış
        guvenli_klasor = self.kayit / "guvenli"
        guvenli_klasor.mkdir()
        guvenli_m = merkez.Merkez(guvenli_klasor, guvenli=True)
        self.addCleanup(lambda: guvenli_m.kapat() if guvenli_m.acik else None)
        self.assertTrue(guvenli_m.acilis()["guvenli"])

        # C97: adaptör iskeleti
        with IskeletOturum(self.kok, mod="sor") as isk:
            olaylar = list(isk.tur("selam"))
            self.assertEqual(olaylar[0][0], "metin")
            self.assertIn("selam", olaylar[0][1])

        # Y93: uzun yanıt akarken bellek üst sınırı testi
        tracemalloc.start()
        try:
            c = merkez.Canli(999, self.kok, "sahte", "sor")
            for _ in range(2000):
                self.m._metin(999, c, "x" * 200)
            _, tepe = tracemalloc.get_traced_memory()
            self.assertLess(tepe, 15 * 1024 * 1024)
        finally:
            tracemalloc.stop()

    def test_isakisi_devir_rapor_karne_ve_git_yardimcilari(self):
        from pencere import isakisi
        from devir import devir as devir_araci

        # Devir kartı aç ve kalite/eski/commit bağlama/öğrenim/not/kilit test et (C13, C14, C15, C16, C19, C28, C29, C89)
        dizin = devir_araci.kayit_klasoru(self.kok) / "kartlar"
        dizin.mkdir(parents=True, exist_ok=True)
        eski_ts = time.time() - 3 * 86400
        dal = devir_araci.git_bilgisi(self.kok)["dal"]
        kart = {"ajan": "codex", "gorev": "Ödeme modülü", "durum": "aktif", "alan": ["odeme/**"],
                "test": "pytest 10 OK", "sonraki": "PR aç", "not": "Temiz",
                "klasor": str(self.kok), "dal": dal, "zaman": "2026-12-10T00:00:00+00:00",
                "guncellendi_ts": eski_ts}
        (dizin / "codex.json").write_text(json.dumps(kart, ensure_ascii=False), encoding="utf-8")

        self.assertEqual(isakisi.devir_kalitesi(kart)["puan"], 100)
        self.assertEqual(len(isakisi.eski_kartlar(self.kok, gun=2)), 1)
        self.assertEqual(len(isakisi.kilit_rozetleri(self.kok)), 1)
        self.assertIn("odeme", isakisi.karttan_dal_adi("Ödeme modülü düzeltmesi"))

        isakisi.commit_kart_bagla(self.kok, "codex", "abc1234")
        gecmis = isakisi.kart_gecmisi(self.kok, "codex", tur_sayisi=4)
        self.assertEqual(gecmis["bagli_commitler"], ["abc1234"])
        self.assertEqual(gecmis["tur_sayisi"], 4)

        self.m.ortak_not_yaz(self.kok, "Ortak mimari notu")
        self.assertEqual(self.m.ortak_not_oku(self.kok)["metin"], "Ortak mimari notu")

        # C11: devral düzenlenmiş metin
        sonuc = self.m.devral(str(self.kok), "codex", "sahte", metin="Özel düzenlenmiş devir paketi")
        self.bekle(lambda: sonuc["no"] not in self.m.canlilar)
        self.assertIn("Özel düzenlenmiş devir paketi", self.m.sohbet(sonuc["no"])["turlar"][0]["mesaj"])

        # C16 & C19: kart kapatma ve öğrenim
        kapanan = self.m.kart_islem(str(self.kok), "codex", "kapat")
        self.assertEqual(kapanan["durum"], "bitti")
        self.assertIn("Ödeme modülü", kapanan["ogrenim"])

        # C21, C24, C27·C55, C12·C59, C89
        self.assertIn("planlayici", self.m.karne()["roller"])
        self.assertTrue(self.m.asistan_oner("test yaz")["ajan"] in ("sahte", "ikinci"))
        self.assertIn("projeler", self.m.rapor())
        self.assertIn("bitti", isakisi.pano_gorunumu([self.kok]))

        # C31, C32, C35, C38, C39, C73, C74
        (self.kok / "test_sil.py").write_text("def test_a():\n    pass  ", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.kok), "add", "test_sil.py"], check=True)
        subprocess.run(["git", "-C", str(self.kok), "commit", "-qm", "test: ornek"], check=True)
        (self.kok / "test_sil.py").write_text("def diger():\n    pass  ", encoding="utf-8")
        kontrol = self.m.git_yardimci(str(self.kok), "commit_oncesi")
        self.assertFalse(kontrol["temiz"])
        self.assertTrue(any("Test kaldırılmış" in u for u in kontrol["uyarilar"]))
        self.assertTrue(len(kontrol["bicim"]) >= 1)
        self.assertTrue(self.m.git_yardimci(str(self.kok), "commit_mesaji", gorev="düzeltme")["metin"])
        self.assertIn("## Özet", self.m.git_yardimci(str(self.kok), "pr_taslagi")["metin"])
        self.assertIn("commitler", self.m.git_yardimci(str(self.kok), "bugun"))
        self.assertIn("Sürüm Notları", self.m.git_yardimci(str(self.kok), "surum_notlari")["metin"])


if __name__ == "__main__":
    unittest.main()
