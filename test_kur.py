"""kur.py testleri (pip'siz, geçici klasöre): python -m unittest test_kur.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parent


class DoktorTesti(unittest.TestCase):
    def test_eksik_kurulum_ve_surum(self):
        import araclar
        from unittest.mock import patch
        with patch("builtins.print") as yaz, patch("shutil.which", return_value=None):
            self.assertEqual(araclar.doktor(), 1)
            self.assertNotIn("OpenCode", str(yaz.call_args_list))
        with patch("builtins.print"), patch("shutil.which", return_value="ornek"), patch(
                "subprocess.run", return_value=subprocess.CompletedProcess([], 0, b"1.0")):
            self.assertEqual(araclar.doktor(), 0)


class BaglantiTestleri(unittest.TestCase):
    def test_kayit_klasoru(self):
        from baglanti import ozel_klasor
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            klasor = Path(d) / "a" / "b"
            with patch.object(Path, "mkdir", autospec=True, side_effect=Path.mkdir) as mkdir:
                self.assertEqual(klasor, ozel_klasor(klasor))
            if os.name == "nt":  # 0o700 klasörü oluşturan hesaba kilitler
                self.assertFalse([c for c in mkdir.call_args_list if c.kwargs.get("mode") == 0o700])
            else:
                self.assertEqual(0o700, klasor.stat().st_mode & 0o777)
            with patch.object(Path, "iterdir", side_effect=PermissionError), self.assertRaises(RuntimeError) as hata:
                ozel_klasor(klasor)
            self.assertIn(str(klasor), str(hata.exception))

    def test_iki_akista_yanit_tekrarlanmaz(self):
        from baglanti import json_akisi
        from unittest.mock import Mock
        for ajan, olaylar in [
            ("claude", [{"type": "stream_event", "event": {"delta": {"type": "text_delta", "text": "Merhaba"}}},
                        {"type": "result", "result": "Merhaba"}]),
            ("antigravity", [{"event": "step_update", "step_update": {"step_type": "agent_response",
                                                                     "text_delta": "Merhaba"}},
                             {"event": "result", "result": {"status": "SUCCESS", "response": "Merhaba"}}]),
        ]:
            kanal = Mock()
            kanal.olay.side_effect = olaylar
            akis = json_akisi(ajan, kanal)
            self.assertEqual(next(akis), ("metin", "Merhaba"))
            self.assertEqual(kanal.olay.call_count, 1)
            self.assertEqual(list(akis), [])

    def test_codex_canli_kanal(self):
        from baglanti import Kanal, codex_akisi
        kod = """
import json, sys
for satir in sys.stdin:
    istek = json.loads(satir)
    if 'id' not in istek:
        continue
    print(json.dumps(dict(id=istek['id'],result={'thread':{'id':'t'}})), flush=True)
    if istek['method']=='turn/start':
        for parca in ['ilk', 'son']:
            print(json.dumps(dict(method='item/agentMessage/delta',params=dict(itemId='a',delta=parca))), flush=True)
        print(json.dumps(dict(method='item/completed',params=dict(item=dict(type='agentMessage',id='a',text='ilkson')))), flush=True)
        print(json.dumps(dict(method='turn/completed',params=dict(turn=dict(status='completed')))), flush=True)
"""
        with Kanal([sys.executable, "-u", "-c", kod], KOK) as kanal:
            self.assertEqual(list(codex_akisi(kanal, KOK, "deneme", None)),
                             [("oturum", "t"), ("metin", "ilk"), ("metin", "son")])

    def test_iptalde_yarim_kayit_kalir(self):
        import baglanti
        from unittest.mock import patch
        def kesinti(*args):
            yield "metin", "İlk parça"
            raise KeyboardInterrupt
        with tempfile.TemporaryDirectory() as d, patch.object(baglanti, "akis", kesinti):
            with self.assertRaises(KeyboardInterrupt):
                baglanti.sohbet("claude", KOK, "deneme", None, Path(d))
            metin = next(Path(d).glob("*.jsonl")).read_text("utf-8")
            self.assertIn("İlk parça", metin)
            self.assertIn("yarım", metin)


class MenuTestleri(unittest.IsolatedAsyncioTestCase):
    async def test_menu(self):
        from araclar import SECENEKLER
        try:
            from ortak_menu import AnaMenu, Rehber
        except ModuleNotFoundError:
            self.skipTest("Textual yok")
        from unittest.mock import patch
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        ortam = patch.dict(os.environ, {"PANO_AYAR": str(Path(gecici.name)/"projeler.json")})
        ortam.start()
        self.addCleanup(ortam.stop)
        app = AnaMenu(SECENEKLER, 2)
        async with app.run_test() as pilot:
            await pilot.press("down", "enter")
        self.assertEqual(app.return_value, 3)
        app = AnaMenu(SECENEKLER)
        async with app.run_test(size=(50, 14)) as pilot:
            await pilot.press("4")
        self.assertEqual(app.return_value, 4)
        app = AnaMenu(SECENEKLER)
        async with app.run_test() as pilot:
            await pilot.press("f2", "space", "ctrl+s")
            await pilot.pause()
            self.assertNotIn("1", app.tuslar)
            await pilot.press("enter")
        self.assertEqual(app.return_value, 2)
        self.assertNotIn("1", AnaMenu(SECENEKLER).tuslar)
        from araclar import bolum
        from ortak_menu import genel_bakis
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"PANO_AYAR": str(Path(d)/"ayar.json")}):
            self.assertIn("Henüz proje yok", genel_bakis())
            for no in (3, 1, 2, 4, 5):
                ekran = bolum(SECENEKLER[str(no)][2])
                ekran.araclar = SECENEKLER
                ekran.bolum_no = no
                async with ekran.run_test(size=(110, 32)) as pilot:
                    await pilot.pause()
                    await pilot.press("f9", "escape", "f9", "2" if no != 2 else "f10")
                    if no == 2:
                        await pilot.press("escape", "f10")
                self.assertEqual(ekran.return_value, 2 if no != 2 else None)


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

    @unittest.skipUnless(os.name == "nt", "Windows kısayolu")
    def test_baslat_kisayolu(self):
        import kur
        dosya = self.tmp / "Araçlar.lnk"
        self.assertIn("eklendi", kur.kisayol_yaz(dosya, self.klasor))
        self.assertIn("pythonw.exe".encode("utf-16-le"), dosya.read_bytes())

    def test_yukle_calisan_komutlar_ve_kaldir(self):
        self.klasor.mkdir()
        (self.klasor / "sohbet.py").write_text("eski", encoding="utf-8")
        kod, cikti = self.kur("yukle", "--path-ekleme", "--pip-yok", "--evet", "--ayar", str(self.ayar))
        self.assertEqual(0, kod, cikti)
        self.assertFalse((self.klasor / "pano" / "test_cekirdek.py").exists())  # testler kurulmaz
        self.assertTrue((self.klasor / "asistanlar" / "claude.py").exists())
        self.assertTrue((self.klasor / "pencere" / "web" / "pencere.js").exists())
        self.assertFalse((self.klasor / "sohbet.py").exists())  # önceki sürümün dosyası güncellemede kalkar
        if subprocess.run(["git", "-C", str(KOK), "rev-parse", "HEAD"], capture_output=True).returncode == 0:
            self.assertEqual(len(json.loads((self.klasor / "kurulum.json").read_text("utf-8"))["commit"]), 40)
        kod, cikti = self.komut("araclar", "--help")
        self.assertEqual(0, kod, cikti)
        for ad in ("Pano", "Skills", "Bakım ve temizlik", "Devir", "Rehber"):
            self.assertIn(ad, cikti)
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

    def test_basarisiz_guncellemede_onceki_surumu_geri_getirir(self):
        import kur
        self.klasor.mkdir(parents=True, exist_ok=True)
        (self.klasor / "araclar.py").write_text("# eski-calisan-surum\n", encoding="utf-8")
        self.assertIsNotNone(kur.onceki_surumu_yedekle(self.klasor))
        (self.klasor / "araclar.py").write_text("# bozuk-surum\n", encoding="utf-8")
        self.assertTrue(kur.onceki_surume_don(self.klasor))
        self.assertIn("eski-calisan-surum", (self.klasor / "araclar.py").read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
