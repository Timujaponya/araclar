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
from pencere import gerial, merkez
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


class MerkezTestleri(Temel):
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
        with self.assertRaisesRegex(merkez.Hata, "Sahte çalışıyor"):
            m.gonder("selam", yol=str(self.kok), ajan="ikinci")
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
        s = m.sohbet(1)
        self.assertEqual((s["ajan"], s["turlar"][0]["ogeler"]), ("ikinci", [{"tur": "metin", "metin": "yanıt"}]))
        self.assertEqual(m.acilis()["projeler"][0]["yol"], str(self.kok))
        m.gonder("devam", no=1)
        self.bitir(m)
        self.assertIn("Kullanıcı: soru", Ikinci.gelen[-1])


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
        self.assertIn({"tur": "metin", "sohbet": no, "sira": 0, "bas": 4, "metin": "iki"}, gelen)


if __name__ == "__main__":
    unittest.main()
