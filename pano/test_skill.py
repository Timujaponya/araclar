"""Skills sekmesi ve kurulum testleri."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cekirdek as c
import skill as s

try:
    from arayuz import PanoUygulamasi
    from textual.widgets import Input, SelectionList, TextArea, Select
except ImportError:
    PanoUygulamasi = None


class SkillTestleri(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.ev = Path(gecici.name)
        self.ayar = self.ev / "projeler.json"
        self.kok = self.ev / "proje"
        subprocess.run(["git", "init", "-q", str(self.kok)], check=True)
        self.v = s.oku(self.ayar)
        for ad, ajan in (("bir", "claude"), ("iki", "codex"), ("uc", "antigravity")):
            self.v["skiller"][ad] = s.kayit(ad, "Deneme", "Test", "Merhaba", [ajan])

    def test_kur(self):
        self.v["presetler"]["web"] = ["bir", "iki"]
        self.v["varsayilan"] = "web"
        s.yaz(self.v, self.ayar)
        adlar = s.sec(s.oku(self.ayar))
        self.assertEqual(adlar, ["bir", "iki"])
        s.kur(self.kok, self.v, adlar)
        self.assertFalse((self.kok / ".claude").exists())
        self.assertIn("Yeni", s.varsayilani_kur(self.kok, self.ayar))
        self.assertEqual("", c.devir.git(self.kok, "status", "--porcelain"))
        self.assertEqual(2, len(s.envanter(s.oku(self.ev / "bos/ayar"), self.kok, self.ev / "bos")))
        dosya = self.kok / ".claude/skills/bir/SKILL.md"
        self.v["skiller"]["bir"]["metin"] = "Yeni"
        s.kur(self.kok, self.v, adlar, uygula=True)
        self.assertIn("Yeni", dosya.read_text("utf-8"))
        dosya.write_text("koru", encoding="utf-8")
        with self.assertRaises(c.Hata):
            s.kur(self.kok, self.v, ["uc", "bir"], uygula=True)
        self.assertFalse((self.kok / ".agent").exists())
        self.assertEqual("koru", dosya.read_text("utf-8"))

    def test_kaldir(self):
        s.kur(self.kok, self.v, ["bir", "iki"], uygula=True)
        s.kur(self.kok, self.v, ["iki"], ["codex"], uygula=True)
        self.assertTrue(s.acik_mi(self.kok, "bir", "claude"))
        s.kaldir(self.kok, "bir", "claude")
        self.assertFalse((self.kok / ".claude/skills/bir").exists())
        self.assertFalse(s.acik_mi(self.kok, "bir", "claude"))
        dosya = next(self.kok.rglob("iki/SKILL.md"))
        dosya.write_text("elle", encoding="utf-8")
        with self.assertRaises(c.Hata):  # değişmiş dosya silinmez
            s.kaldir(self.kok, "iki", "codex")
        self.assertEqual("elle", dosya.read_text("utf-8"))

    def test_secim(self):
        with self.assertRaises(c.Hata):
            s.kayit("../ad", "a", "", "b", ["codex"])
        s.kur(self.kok, self.v, s.sec(self.v), ["antigravity"], uygula=True)
        self.assertTrue((self.kok / ".agent/skills/uc/SKILL.md").exists())
        self.assertFalse((self.kok / ".agents").exists())
        self.assertEqual(("bir", "Deneme", "Merhaba"), s.ayristir(s.belge("bir", self.v["skiller"]["bir"])))

    @unittest.skipUnless(PanoUygulamasi, "Textual gerekli")
    async def test_panel(self):
        c.proje_ekle(str(self.kok), dosya=self.ayar)
        app = PanoUygulamasi(ayar=self.ayar, aralik=0)
        with patch("skill.Path.home", return_value=self.ev):
            async with app.run_test(size=(140, 44)) as pilot:
                await app.workers.wait_for_complete()
                await pilot.press("6")
                await pilot.pause()
                await pilot.click("#yeni")
                app.screen.query_one(TextArea).text = s.belge("bir", self.v["skiller"]["bir"])
                app.screen.query_one(SelectionList).select("claude")
                await pilot.pause()  # seçim iletisi işlenmeden kaydedilmesin
                await pilot.click("#kaydet")
                for _ in range(100):  # yavaş makinede diske yazılmasını bekle
                    await pilot.pause(0.05)
                    if "bir" in s.oku(self.ayar)["skiller"]:
                        break
                await app.workers.wait_for_complete()
                self.assertIn("bir", s.oku(self.ayar)["skiller"])
                await pilot.click("#kur")
                await pilot.pause()
                app.screen.query_one(Input).value = "Web"
                await pilot.click("#sakla")
                await pilot.pause()
                self.assertIn("Web", s.oku(self.ayar)["presetler"])
                await pilot.click("#kur")
                await pilot.pause()
                app.screen.query_one(Select).value = "Web"
                await pilot.pause()
                await pilot.click("#uygula")
                await pilot.pause(0.5)
                await pilot.click("#uygula")
                await pilot.pause()
                self.assertTrue((self.kok / ".claude/skills/bir/SKILL.md").exists())
                await app.workers.wait_for_complete()
                await pilot.resize_terminal(72, 26)
                await pilot.pause()
                from textual.widgets import DataTable
                from skill_ekrani import SkillBilgisi
                app.query_one("#kaynak-filtre", Select).value = "Proje"
                await pilot.pause()
                tablo = app.query_one("SkillPaneli DataTable", DataTable)
                self.assertEqual(tablo.row_count, 1)
                self.assertLessEqual(app.query_one("#tara-skill").region.right, 72)
                tablo.focus()
                await pilot.press("enter")
                self.assertIsInstance(app.screen, SkillBilgisi)
                self.assertTrue(app.screen.query_one(TextArea).read_only)
                await pilot.press("escape")
