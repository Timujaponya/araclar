"""kur.py testleri (pip'siz, geçici klasöre): python -m unittest test_kur.py"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parent


class DosyaTestleri(unittest.TestCase):
    def test_oneri_uygula_geri_al_ve_cakisma(self):
        from degisiklik import Dosya
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d).resolve() / "ornek.txt"
            yol.write_bytes(b"ilk\r\nson\r\n")
            dosya = Dosya(yol.parent, yol)
            yeni, fark = dosya.oneri('{"eski":"ilk","yeni":"yeni"}')
            self.assertIn("+yeni", fark)
            self.assertEqual(yol.read_bytes(), dosya.eski)
            dosya.yaz(dosya.eski, yeni)
            self.assertEqual(yol.read_bytes(), b"yeni\r\nson\r\n")
            dosya.yaz(yeni, dosya.eski)
            self.assertEqual(yol.read_bytes(), dosya.eski)
            yol.write_bytes(b"koru")
            with self.assertRaises(ValueError):
                dosya.yaz(dosya.eski, yeni)
            self.assertEqual(yol.read_bytes(), b"koru")
            with self.assertRaises(ValueError):
                Dosya(yol.parent / "proje", yol)
            with self.assertRaises(ValueError):
                dosya.oneri('{"eski":"bilinmeyen","yeni":"yeni"}')


class SohbetTestleri(unittest.TestCase):
    def test_akis_ve_paylasim(self):
        import time
        from unittest.mock import patch
        try:
            import sohbet as s
        except ModuleNotFoundError as hata:
            if hata.name in ("tkinter", "_tkinter"):
                self.skipTest("Tk yok")
            raise
        try:
            p = s.tk.Tk()
        except s.tk.TclError:
            self.skipTest("Görüntü birimi yok")
        p.withdraw()
        self.addCleanup(p.destroy)
        db = s.veritabani(":memory:")
        self.addCleanup(db.close)
        db.execute("INSERT INTO proje VALUES (?)", (str(KOK),))
        def akis(ajan, yol, istem, model, iptal):
            yield "metin", "İlk parça"
            if ajan == "codex":
                iptal.wait(3)
            yield "metin", " ve son"
        def bekle(kosul):
            son = time.monotonic() + 4
            while not kosul() and time.monotonic() < son:
                p.update()
                time.sleep(0.01)
            self.assertTrue(kosul())
        with (patch.object(s.cekirdek, "projeleri_oku", return_value=[]),
              patch.object(s.baglanti, "durum", return_value=["model"]),
              patch.object(s.baglanti, "akis", side_effect=akis) as istek):
            app = s.Calisma(p, db)
            app.girdi.insert("1.0", "Selam")
            app.bas()
            bekle(lambda: "İlk parça" in app.metin.get("1.0", "end"))
            app.bas()
            bekle(lambda: app.iptal is None)
            self.assertIn("Durduruldu", s.baglam(db, app.no))
            app.ajan.set("Antigravity")
            app.girdi.insert("1.0", "devam")
            with patch.object(s.messagebox, "askyesno", return_value=False):
                app.bas()
            self.assertEqual(istek.call_count, 1)
            with patch.object(s.messagebox, "askyesno", return_value=True):
                app.bas()
            bekle(lambda: app.iptal is None)
            self.assertIn("İlk parça", istek.call_args.args[2])
            app.ac(app.no)
            self.assertIn("İlk parça ve son", app.metin.get("1.0", "end"))

    def test_oneri_onaysiz_yazilmaz_ve_geri_alinir(self):
        import time
        from unittest.mock import patch
        try:
            import sohbet as s
        except ModuleNotFoundError as hata:
            if hata.name in ("tkinter", "_tkinter"):
                self.skipTest("Tk yok")
            raise
        try:
            p = s.tk.Tk()
        except s.tk.TclError:
            self.skipTest("Görüntü birimi yok")
        self.addCleanup(p.destroy)
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        kok = Path(gecici.name).resolve()
        yol = kok / "ornek.txt"
        yol.write_bytes(b"ilk\r\nson\r\n")
        db = s.veritabani(":memory:")
        self.addCleanup(db.close)
        db.execute("INSERT INTO proje VALUES (?)", (str(kok),))
        klasorler, yanitlar = [], []
        def akis(ajan, klasor, istem, model, iptal):
            klasorler.append(klasor)
            yield "metin", yanitlar[-1]
        def bekle(kosul):
            son = time.monotonic() + 4
            while not kosul() and time.monotonic() < son:
                p.update()
                time.sleep(0.01)
            self.assertTrue(kosul())
        def kutular():
            return [w for w in p.winfo_children() if isinstance(w, s.tk.Toplevel)]
        def dugmeler(w):
            for c in w.winfo_children():
                if isinstance(c, s.tk.Button):
                    yield c
                yield from dugmeler(c)
        def bas(ad):
            next(d for d in dugmeler(kutular()[0]) if d["text"] == ad).invoke()
            bekle(lambda: not kutular())
        with (patch.object(s.cekirdek, "projeleri_oku", return_value=[]),
              patch.object(s.baglanti, "durum", return_value=[]),
              patch.object(s.baglanti, "akis", side_effect=akis),
              patch.object(s.filedialog, "askopenfilename", return_value=str(yol)),
              patch.object(s.messagebox, "askyesno", return_value=True) as onay,
              patch.object(s.messagebox, "showwarning") as uyari):
            app = s.Calisma(p, db)
            def iste(yanit):
                yanitlar.append(yanit)
                app.dosya_sec()
                app.girdi.insert("1.0", "değiştir")
                app.bas()
            onay.return_value = False  # paylaşım reddedilirse istek gitmez
            iste("")
            self.assertEqual([], klasorler)
            app.dosya_sec()
            app.girdi.delete("1.0", "end")
            onay.return_value = True
            iste('{"eski":"ilk","yeni":"yeni"}')
            bekle(kutular)
            self.assertNotEqual(kok, klasorler[-1])  # asistan proje klasöründe çalışmaz
            self.assertEqual(b"ilk\r\nson\r\n", yol.read_bytes())
            bas("Vazgeç")
            self.assertEqual(b"ilk\r\nson\r\n", yol.read_bytes())
            iste('{"eski":"ilk","yeni":"yeni"}')
            bekle(kutular)
            bas("Dosyaya uygula")
            self.assertEqual(b"yeni\r\nson\r\n", yol.read_bytes())
            app.geri_al()
            self.assertEqual(b"ilk\r\nson\r\n", yol.read_bytes())
            iste("JSON değil")
            bekle(lambda: uyari.called)
            self.assertFalse(kutular())
            self.assertEqual(b"ilk\r\nson\r\n", yol.read_bytes())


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

    def test_yukle_calisan_komutlar_ve_kaldir(self):
        kod, cikti = self.kur("yukle", "--path-ekleme", "--pip-yok", "--evet", "--ayar", str(self.ayar))
        self.assertEqual(0, kod, cikti)
        self.assertFalse((self.klasor / "pano" / "test_cekirdek.py").exists())  # testler kurulmaz
        self.assertTrue((self.klasor / "asistanlar" / "claude.py").exists())
        self.assertTrue((self.klasor / "pencere" / "web" / "pencere.js").exists())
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


if __name__ == "__main__":
    unittest.main()
