"""Textual arayüz testleri (Textual kuruluysa): python -m unittest discover -s pano"""
import subprocess
import tempfile
import unittest
from unittest import mock
from pathlib import Path

import cekirdek as c

try:
    import textual  # noqa: F401
    from arayuz import PanoUygulamasi
except ImportError:  # Textual yalnızca kurulumun venv'inde
    PanoUygulamasi = None


def git(kok, *args):
    subprocess.run(["git", "-C", str(kok), *args], check=True, capture_output=True)


@unittest.skipIf(PanoUygulamasi is None, "Textual kurulu değil")
class ArayuzTestleri(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.ana = tmp / "proje"
        self.ana.mkdir()
        git(self.ana, "init", "-q", "-b", "main")
        git(self.ana, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "ilk")
        self.yan = tmp / "yan"
        git(self.ana, "worktree", "add", "-q", "-b", "yan-dal", str(self.yan))
        (self.yan / "yeni.txt").write_text("merhaba\n", encoding="utf-8")
        self.ikinci = tmp / "ikinci"
        self.ikinci.mkdir()
        git(self.ikinci, "init", "-q", "-b", "main")
        self.ayar = tmp / "projeler.json"
        c.proje_ekle(str(self.ana), dosya=self.ayar)
        self.calistirilan = []

    def tearDown(self):
        self._tmp.cleanup()

    def uygulama(self):
        return PanoUygulamasi(ayar=self.ayar, lazygit_calistir=lambda argv, kok, ortam: self.calistirilan.append(kok))

    async def bekle(self, app, pilot):
        await app.workers.wait_for_complete()
        await pilot.pause()

    async def test_proje_worktree_ve_degisenler_gorunur(self):
        app = self.uygulama()
        async with app.run_test(size=(140, 40)) as pilot:
            await self.bekle(app, pilot)
            projeler = app.query_one("#projeler")
            self.assertEqual(1, projeler.row_count)
            self.assertEqual("main", str(projeler.get_row_at(0)[1]))
            wt = app.query_one("#worktreeler")
            self.assertEqual(2, wt.row_count)
            self.assertIn("ana klasör", str(app.query_one("#durum").render()))
            # yan worktree'yi seç (Tab doğrudan worktree tablosuna gider): değişenler sekmesinde yeni dosya
            await pilot.press("tab")
            self.assertIs(wt, app.focused)
            await pilot.press("down")
            await self.bekle(app, pilot)
            self.assertTrue(c.ayni_yol(str(self.yan), app.secili_wt))
            self.assertRegex(str(app.query_one("#durum").render()), r"g → lazygit: proje / .*yan ·")
            dosyalar = app.query_one("#dosyalar")
            self.assertEqual(1, dosyalar.row_count)
            self.assertEqual("yeni.txt", str(dosyalar.get_row_at(0)[1]))

    async def test_g_secili_worktreede_lazygit_acar(self):
        app = self.uygulama()
        with mock.patch.object(c, "lazygit_yolu", return_value="lazygit-yok"), \
                mock.patch.dict("os.environ", {"LG_CONFIG_FILE": ""}):
            await self._g_bas(app)
        self.assertEqual(1, len(self.calistirilan))
        self.assertTrue(c.ayni_yol(str(self.yan), self.calistirilan[0]))

    async def _g_bas(self, app):
        async with app.run_test(size=(140, 40)) as pilot:
            await self.bekle(app, pilot)
            app.query_one("#worktreeler").focus()
            await pilot.press("down")
            await pilot.press("g")
            await self.bekle(app, pilot)

    async def test_soru_isareti_rehberi_acar_ve_kapatir(self):
        from arayuz import RehberEkrani
        app = self.uygulama()
        async with app.run_test(size=(140, 40)) as pilot:
            await self.bekle(app, pilot)
            await pilot.press("question_mark")
            await pilot.pause()
            self.assertIsInstance(app.screen, RehberEkrani)
            await pilot.press("escape")
            await pilot.pause()
            self.assertNotIsInstance(app.screen, RehberEkrani)
            await pilot.press("f1")
            await pilot.pause()
            self.assertIsInstance(app.screen, RehberEkrani)
            await pilot.press("q")  # rehberde q uygulamayı değil rehberi kapatır
            await pilot.pause()
            self.assertNotIsInstance(app.screen, RehberEkrani)
            self.assertTrue(app.is_running)

    async def test_ekle_ve_cikar(self):
        app = self.uygulama()
        async with app.run_test(size=(140, 40)) as pilot:
            await self.bekle(app, pilot)
            await pilot.press("a")
            await pilot.pause()
            app.screen.query_one("#yol").value = str(self.ikinci)
            await pilot.press("enter")
            await self.bekle(app, pilot)
            self.assertEqual(["proje", "ikinci"], [p.ad for p in c.projeleri_oku(self.ayar)])
            self.assertEqual("ikinci", app.secili)
            app.query_one("#projeler").focus()
            await pilot.press("x")
            await pilot.pause()
            await pilot.press("e")
            await self.bekle(app, pilot)
            self.assertEqual(["proje"], [p.ad for p in c.projeleri_oku(self.ayar)])
            self.assertTrue(self.ikinci.is_dir())


if __name__ == "__main__":
    unittest.main()
