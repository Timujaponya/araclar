"""bakim arayüz testleri (Textual gerekir, yoksa atlanır): python -m unittest discover -s bakim"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

BURASI = Path(__file__).resolve().parent
sys.path.insert(0, str(BURASI))

try:
    import textual  # noqa: F401
    TEXTUAL = True
except ImportError:
    TEXTUAL = False

import merkez as m  # noqa: E402

DENEME = '''
from merkez import Arac, Eylem
def durum(b):
    print("durum-ciktisi")
def temizle(b):
    s = b.sec(["bir", "iki", "uc"], "Hangileri?")
    print("secilen=" + ",".join(map(str, s)))
def onayli(b):
    print("onay=" + str(b.onay("Emin misin?")))
def kaldir(b):
    print("CALISMAMALIYDI")
ARAC = Arac(ad="deneme", baslik="Deneme aracı", eylemler=[
    Eylem("durum", "rapor", durum, yazar=False),
    Eylem("temizle", "seçimli", temizle),
    Eylem("onayli", "onaylı", onayli),
    Eylem("kaldir", "yalnız komut", kaldir, yalniz_komut=True),
], sira=1)
'''


@unittest.skipUnless(TEXTUAL, "Textual yok")
class ArayuzTestleri(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        klasor = Path(self._tmp.name) / "eklentiler"
        klasor.mkdir()
        (klasor / "deneme.py").write_text(DENEME, encoding="utf-8")
        self._eski = os.environ.get("BAKIM_AYAR")
        os.environ["BAKIM_AYAR"] = str(Path(self._tmp.name) / "ayar")
        self.kesif = m.kesfet([klasor])

    def tearDown(self):
        if self._eski is None:
            os.environ.pop("BAKIM_AYAR", None)
        else:
            os.environ["BAKIM_AYAR"] = self._eski
        self._tmp.cleanup()

    def uygulama(self):
        m.kesfet()  # gerçek eklentiler (pano, pano klasörünü sys.path'e ekler) yüklüyken de doğru arayüz gelmeli
        arayuz = m.arayuz_modulu()
        self.assertTrue(hasattr(arayuz, "BakimApp"), arayuz.__file__)
        return arayuz, arayuz.BakimApp(self.kesif)

    @staticmethod
    def cikti(app) -> str:
        return "\n".join(s.text for s in app.query_one("#cikti").lines)

    async def bekle(self, pilot, kosul, sure=10.0):
        adim = 0.05
        for _ in range(int(sure / adim)):
            await pilot.pause(adim)
            if kosul():
                return
        self.fail("koşul gerçekleşmedi; çıktı:\n" + self.cikti(pilot.app))

    async def eylem_sec(self, pilot, sira: int):
        await pilot.press("enter")  # araç listesinden eylemlere
        for _ in range(sira):
            await pilot.press("down")
        await pilot.press("enter")

    async def test_dar_ekranda_islem_etiketi_ve_geri(self):
        _, app = self.uygulama()
        async with app.run_test(size=(65, 21)) as pilot:
            liste = app.query_one("#eylemler")
            self.assertIn("Salt okuma", str(liste.get_option_at_index(0).prompt))
            self.assertIn("Değiştirir", str(liste.get_option_at_index(1).prompt))
            self.assertGreater(liste.size.height, 2)
            await pilot.press("enter")
            self.assertIs(app.focused, liste)
            await pilot.press("escape")
            self.assertIs(app.focused, app.query_one("#araclar"))

    async def test_durum_ciktisi_panele_duser(self):
        _, app = self.uygulama()
        async with app.run_test(size=(140, 40)) as pilot:
            await self.eylem_sec(pilot, 0)
            await self.bekle(pilot, lambda: "bitti" in self.cikti(app))
            self.assertIn("durum-ciktisi", self.cikti(app))
            self.assertIn("▶ deneme durum", self.cikti(app))

    async def test_secim_penceresi(self):
        arayuz, app = self.uygulama()
        async with app.run_test(size=(140, 40)) as pilot:
            await self.eylem_sec(pilot, 1)
            await self.bekle(pilot, lambda: isinstance(app.screen, arayuz.SecimEkrani))
            await pilot.press("space")  # "bir"
            await pilot.press("down", "down", "space")  # "uc"
            await pilot.press("enter")
            await self.bekle(pilot, lambda: "secilen=" in self.cikti(app))
            self.assertIn("secilen=0,2", self.cikti(app))

    async def test_secimden_vazgecmek_hicbirini_secmez(self):
        arayuz, app = self.uygulama()
        async with app.run_test(size=(140, 40)) as pilot:
            await self.eylem_sec(pilot, 1)
            await self.bekle(pilot, lambda: isinstance(app.screen, arayuz.SecimEkrani))
            await pilot.press("a", "escape")
            await self.bekle(pilot, lambda: "secilen=" in self.cikti(app))
            self.assertIn("secilen=\n", self.cikti(app) + "\n")

    async def test_onay_penceresi(self):
        arayuz, app = self.uygulama()
        async with app.run_test(size=(140, 40)) as pilot:
            await self.eylem_sec(pilot, 2)
            await self.bekle(pilot, lambda: isinstance(app.screen, arayuz.OnayEkrani))
            await pilot.press("e")
            await self.bekle(pilot, lambda: "onay=" in self.cikti(app))
            self.assertIn("onay=True", self.cikti(app))

    async def test_yalniz_komut_eylemi_calismaz(self):
        _, app = self.uygulama()
        async with app.run_test(size=(140, 40)) as pilot:
            await self.eylem_sec(pilot, 3)
            await pilot.pause(0.3)
            self.assertNotIn("CALISMAMALIYDI", self.cikti(app))
            self.assertIn("terminalde: bakim deneme kaldir", self.cikti(app))

    async def test_hepsinin_durumu(self):
        _, app = self.uygulama()
        async with app.run_test(size=(140, 40)) as pilot:
            await pilot.press("d")
            await self.bekle(pilot, lambda: "bitti" in self.cikti(app))
            self.assertIn("deneme · Deneme aracı", self.cikti(app))
            self.assertIn("durum-ciktisi", self.cikti(app))


if __name__ == "__main__":
    unittest.main()
