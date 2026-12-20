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

    def test_skill_dosyalari_olustur_kopyala_duzenle_sil(self):
        ev = self.ev / "ev"
        ev.mkdir()
        yollar = s.olustur("ozet", "Özet çıkarır", "Kısa özetle.", "kullanici", ["claude", "antigravity"], ev=ev)
        self.assertEqual(2, len(yollar))
        self.assertTrue((ev / ".claude/skills/ozet/SKILL.md").is_file())
        self.assertTrue((ev / ".gemini/antigravity/skills/ozet/SKILL.md").is_file())
        with self.assertRaises(c.Hata):  # aynı ad ikinci kez oluşturulmaz
            s.olustur("ozet", "x", "y", "kullanici", ["claude"], ev=ev)
        (ev / ".claude/skills/ozet/betik.py").write_text("print(1)", encoding="utf-8")
        konum = {(k["kapsam"], k["goreli"]): k for k in s.konumlar(self.kok, ev)}
        self.assertEqual(["claude"], konum["kullanici", ".claude/skills/ozet"]["ajanlar"])
        self.assertEqual("Özet çıkarır", konum["kullanici", ".claude/skills/ozet"]["aciklama"])
        # ek dosyalarıyla Codex'e ve projeye kopyalanır
        s.kopyala("kullanici", ".claude/skills/ozet", "proje", ["codex"], proje=self.kok, ev=ev, ayar=self.ayar)
        self.assertTrue((self.kok / ".agents/skills/ozet/betik.py").is_file())
        with self.assertRaises(c.Hata):  # üzerine yazma istenmeden korunur
            s.kopyala("kullanici", ".claude/skills/ozet", "proje", ["codex"], proje=self.kok, ev=ev, ayar=self.ayar)
        s.kopyala("kullanici", ".claude/skills/ozet", "kullanici", ["claude"], yeni_ad="ozet-iki", ev=ev, ayar=self.ayar)
        self.assertIn("name: ozet-iki", (ev / ".claude/skills/ozet-iki/SKILL.md").read_text("utf-8"))
        # düzenleme: üstbilgi ve ad korunur, önceki hal çöpe kopyalanır
        bilgi = s.dosya_oku("kullanici", ".claude/skills/ozet", ev=ev)
        self.assertEqual(["betik.py"], bilgi["ekler"])
        with self.assertRaises(c.Hata):
            s.dosya_yaz("kullanici", ".claude/skills/ozet", "üstbilgi yok", ev=ev, ayar=self.ayar)
        s.dosya_yaz("kullanici", ".claude/skills/ozet", bilgi["metin"].replace("Kısa", "Çok kısa"), ev=ev, ayar=self.ayar)
        self.assertIn("Çok kısa", (ev / ".claude/skills/ozet/SKILL.md").read_text("utf-8"))
        self.assertTrue(list((self.ayar.parent / "skill-cop").rglob("SKILL.md")))
        # dışarı çıkan ya da bilinmeyen yollar reddedilir
        for kapsam, goreli in (("kullanici", "../ozet"), ("kullanici", ".claude/skills"), ("kullanici", "belgeler/ozet"), ("proje", ".claude/skills/ozet")):
            with self.assertRaises(c.Hata):
                s.dosya_oku(kapsam, goreli, ev=ev)
        # eklentiden gelen yalnızca okunur, silme çöpe taşır
        eklenti = ev / ".claude/plugins/cache/p/1/skills/hazir"
        eklenti.mkdir(parents=True)
        (eklenti / "SKILL.md").write_text("---\nname: hazir\ndescription: x\n---\nmetin\n", encoding="utf-8")
        with self.assertRaises(c.Hata):
            s.sil("eklenti", ".claude/plugins/cache/p/1/skills/hazir", ev=ev, ayar=self.ayar)
        cop = Path(s.sil("kullanici", ".claude/skills/ozet", ev=ev, ayar=self.ayar))
        self.assertFalse((ev / ".claude/skills/ozet").exists())
        self.assertTrue((cop / "betik.py").is_file())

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
