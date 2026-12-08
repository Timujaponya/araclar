"""kur.py testleri (pip'siz, geçici klasöre): python -m unittest test_kur.py"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parent


class KurulumTestleri(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.klasor = self.tmp / "kurulum"
        self.ayar = self.tmp / "projeler.json"

    def tearDown(self):
        self._tmp.cleanup()

    def kur(self, *args):
        r = subprocess.run([sys.executable, str(KOK / "kur.py"), *args, "--klasor", str(self.klasor)],
                           capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr

    def komut(self, ad, *args):
        bin_ = self.klasor / "bin"
        yol = bin_ / (f"{ad}.cmd" if os.name == "nt" else ad)
        ortam = {**os.environ, "PANO_AYAR": str(self.ayar)}
        r = subprocess.run([str(yol), *args], capture_output=True, text=True, encoding="utf-8", env=ortam)
        return r.returncode, r.stdout + r.stderr

    def test_onaysiz_etkilesimsiz_kurulum_reddedilir(self):
        kod, cikti = self.kur("yukle", "--path-ekleme", "--pip-yok")
        self.assertNotEqual(0, kod)
        self.assertIn("--evet", cikti)
        self.assertFalse((self.klasor / "pano").exists())

    def test_yukle_calisan_komutlar_ve_kaldir(self):
        kod, cikti = self.kur("yukle", "--path-ekleme", "--pip-yok", "--evet", "--ayar", str(self.ayar))
        self.assertEqual(0, kod, cikti)
        self.assertFalse((self.klasor / "pano" / "test_cekirdek.py").exists())  # testler kurulmaz
        kod, cikti = self.komut("devir", "--surum")
        self.assertEqual(0, kod, cikti)
        self.assertIn("devir", cikti)
        kod, cikti = self.komut("pano", "ekle", str(KOK), "--devirsiz")
        self.assertEqual(0, kod, cikti)
        kod, cikti = self.komut("pano", "liste")
        self.assertIn("araclar", cikti)
        kod, cikti = self.komut("pano", "rehber")
        self.assertEqual(0, kod, cikti)
        self.assertIn("Kullanım rehberi", cikti)
        kod, cikti = self.komut("bakim", "liste")
        self.assertEqual(0, kod, cikti)
        for arac in ("pano", "devir", "sistem", "kurulum", "gelistirici"):
            self.assertIn(arac, cikti)
        self.assertNotIn("yüklenemedi", cikti)
        self.assertFalse((self.klasor / "bakim" / "test_bakim.py").exists())
        sh = (self.klasor / "bin" / "pano").read_text("utf-8")
        self.assertTrue(sh.startswith("#!/bin/sh"))
        self.assertIn(str(self.ayar), sh)  # --ayar başlatıcıya yazılır (WSL'de Windows listesi)
        self.assertIn(str(self.ayar), (self.klasor / "bin" / "bakim").read_text("utf-8"))  # bakim da aynı listeyi okur
        # kullanıcının dosyasına dokunulmaz
        (self.klasor / "notum.txt").write_text("x", encoding="utf-8")
        kod, cikti = self.kur("kaldir", "--path-ekleme", "--evet")
        self.assertEqual(0, kod, cikti)
        self.assertFalse((self.klasor / "pano").exists())
        self.assertFalse((self.klasor / "bin" / "pano").exists())
        self.assertFalse((self.klasor / "bakim").exists())
        self.assertFalse((self.klasor / "bin" / "bakim").exists())
        self.assertTrue((self.klasor / "notum.txt").exists())
        self.assertTrue(self.ayar.exists())

    def test_baskasinin_baslaticisinin_uzerine_yazmaz(self):
        bin_ = self.klasor / "bin"
        bin_.mkdir(parents=True)
        (bin_ / "pano").write_text("#!/bin/sh\necho baska\n", encoding="utf-8")
        kod, cikti = self.kur("yukle", "--path-ekleme", "--pip-yok", "--evet")
        self.assertNotEqual(0, kod)
        self.assertIn("başka bir araca ait", cikti)
        self.assertIn("baska", (bin_ / "pano").read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
