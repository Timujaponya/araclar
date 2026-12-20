"""Textual arayüz testleri (Textual kuruluysa): python -m unittest discover -s pano"""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cekirdek as c

try:
    import textual  # noqa: F401
    from arayuz import PanoUygulamasi
    from ekranlar import OnayEkrani, RehberEkrani, TemizlikEkrani
except ImportError:  # Textual yalnızca kurulumun venv'inde
    PanoUygulamasi = None


def git(kok, *args):
    subprocess.run(["git", "-C", str(kok), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True,
                   capture_output=True)


@unittest.skipIf(PanoUygulamasi is None, "Textual kurulu değil")
class ArayuzTestleri(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # Durdurulan arka plan git'i klasörü kısa süre açık tutabilir.
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        tmp = Path(self._tmp.name)
        self.ana = tmp / "proje"
        self.ana.mkdir()
        git(self.ana, "init", "-q", "-b", "main")
        git(self.ana, "commit", "-q", "--allow-empty", "-m", "ilk")
        self.yan = tmp / "yan"
        git(self.ana, "worktree", "add", "-q", "-b", "yan-dal", str(self.yan))
        (self.yan / "yeni.txt").write_text("merhaba\n", encoding="utf-8")
        # ana dala girmiş, temiz bir worktree (temizlik adayı)
        self.bitmis = tmp / "bitmis"
        git(self.ana, "worktree", "add", "-q", "-b", "bitmis-dal", str(self.bitmis))
        self.ikinci = tmp / "ikinci"
        self.ikinci.mkdir()
        git(self.ikinci, "init", "-q", "-b", "main")
        self.ayar = tmp / "projeler.json"
        c.proje_ekle(str(self.ana), dosya=self.ayar)
        self.calistirilan = []
        self.baslatilan = []

    def tearDown(self):
        self._tmp.cleanup()

    def uygulama(self):
        return PanoUygulamasi(ayar=self.ayar, aralik=0, baslat=self.baslatilan.append,
                              lazygit_calistir=lambda argv, kok, ortam: self.calistirilan.append((argv, kok)))

    async def bekle(self, app, pilot):
        await app.workers.wait_for_complete()
        await pilot.pause()

    async def kosul_bekle(self, pilot, kosul, sure=10):
        """Yavaş makinelerde (Windows CI) tuş olayları tek pause içinde işlenmeyebilir."""
        for _ in range(int(sure / 0.05)):
            if kosul():
                return
            await pilot.pause(0.05)

    def satir(self, app, kimlik, i):
        return [str(x) for x in app.query_one(kimlik).get_row_at(i)]

    def wt_sec(self, app, ad):
        """Worktree tablosunda kısa adı `ad` olan satıra git (git yolları alfabetik sıralar)."""
        tablo = app.query_one("#worktreeler")
        i = next(i for i in range(tablo.row_count) if c.ayni_yol(self.satir(app, "#worktreeler", i)[1], ad))
        tablo.focus()
        tablo.move_cursor(row=i)
        return i

    async def test_sade_gorunum_ve_islem_arama(self):
        app = self.uygulama()
        async with app.run_test(size=(80, 25)) as pilot:
            await self.bekle(app, pilot)
            tablo = app.query_one("#projeler")
            self.assertEqual(5, len(tablo.columns))
            await pilot.press("f3", "s", "ü", "t", "u", "n", "enter")
            await pilot.pause()
            self.assertEqual(9, len(tablo.columns))
            await pilot.press("f4", "slash", "z", "z")
            await self.kosul_bekle(pilot, lambda: app.filtre == "zz" and app.hedef_yol() is None)
            self.assertEqual(5, len(tablo.columns))
            self.assertIsNone(app.hedef_yol())
            self.assertIn("Eşleşen proje yok", str(app.query_one("#durum").render()))
            await pilot.press("escape")
            await self.bekle(app, pilot)
            self.assertEqual("proje", app.secili)
            oz = app.secili_ozet()
            oz.devir.kartlar = {"claude": {"durum": "bitti", "gorev": "Eski görev"},
                                "codex": {"durum": "beklemede", "gorev": "Yeni görev", "test": "Test bilgisi"}}
            app.devri_ciz(oz)
            metin = str(app.query_one("#devir").render())
            self.assertLess(metin.index("Yeni görev"), metin.index("Eski görev"))
            self.assertNotIn("Test bilgisi", metin)
            await pilot.press("f4")
            self.assertIn("Test bilgisi", str(app.query_one("#devir").render()))

    async def test_proje_worktree_ve_degisenler_gorunur(self):
        app = self.uygulama()
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            self.assertEqual(1, app.query_one("#projeler").row_count)
            proje = self.satir(app, "#projeler", 0)
            self.assertEqual(["proje", "main"], [proje[1], proje[3]])
            self.assertIn("yan: 1 dosya commit bekliyor", proje[2])  # Ne yapmalı?
            wt = app.query_one("#worktreeler")
            self.assertEqual(3, wt.row_count)
            self.assertEqual("ana klasör", self.satir(app, "#worktreeler", 0)[1])
            adlar = {self.satir(app, "#worktreeler", i)[1]: self.satir(app, "#worktreeler", i) for i in range(3)}
            self.assertIn("silinebilir", adlar[c.saklama_yolu(str(self.bitmis))][3])
            self.assertIn("hedef: proje / ana klasör", str(app.query_one("#durum").render()))
            # Tab doğrudan worktree tablosuna gider; yan worktree'nin değişenleri
            await pilot.press("tab")
            self.assertIs(wt, app.focused)
            self.wt_sec(app, str(self.yan))
            await self.bekle(app, pilot)
            self.assertTrue(c.ayni_yol(str(self.yan), app.secili_wt))
            dosyalar = app.query_one("#dosyalar")
            self.assertEqual(1, dosyalar.row_count)
            self.assertEqual("yeni.txt", str(dosyalar.get_row_at(0)[1]))

    async def test_g_secili_worktreede_lazygit_acar_dallarda_dal_paneli(self):
        app = self.uygulama()
        with mock.patch.object(c, "lazygit_yolu", return_value="lazygit-yok"), \
                mock.patch.dict("os.environ", {"LG_CONFIG_FILE": ""}):
            async with app.run_test(size=(160, 45)) as pilot:
                await self.bekle(app, pilot)
                self.wt_sec(app, str(self.yan))
                await pilot.pause()
                await pilot.press("g")
                await self.bekle(app, pilot)
                await pilot.press("2")
                await self.bekle(app, pilot)
                app.query_one("#dallar").focus()
                await pilot.press("enter")
                await self.bekle(app, pilot)
        self.assertTrue(c.ayni_yol(str(self.yan), self.calistirilan[0][1]))
        self.assertEqual("branch", self.calistirilan[1][0][-1])

    async def test_gecmis_sekmesi_grafik_ve_commit_ayrintisi(self):
        git(self.yan, "add", ".")
        git(self.yan, "commit", "-q", "-m", "yan commit")
        app = self.uygulama()
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            await pilot.press("5")
            await self.bekle(app, pilot)
            tablo = app.query_one("#gecmis")
            self.assertGreaterEqual(tablo.row_count, 2)
            ilk = self.satir(app, "#gecmis", 0)
            self.assertIn("●", ilk[0])
            self.assertIn("yan commit", ilk[1])
            self.assertIn("yan-dal", ilk[1])
            tablo.focus()
            await pilot.press("down", "up")
            await self.bekle(app, pilot)
            self.assertIn("yan commit", str(app.query_one("#commit").render()))

    async def test_ac_tuslari_secili_worktreeyi_verir(self):
        (self.yan / "project.godot").write_text("", encoding="utf-8")
        app = self.uygulama()
        with mock.patch("eylemler.shutil.which", return_value="arac"), \
                mock.patch("eylemler.godot_yolu", return_value="godot.exe"):
            async with app.run_test(size=(160, 45)) as pilot:
                await self.bekle(app, pilot)
                self.wt_sec(app, str(self.yan))
                await pilot.pause()
                await pilot.press("o", "c", "t", "e")
                await self.bekle(app, pilot)
        self.assertEqual(4, len(self.baslatilan), self.baslatilan)
        for argv in self.baslatilan:
            self.assertTrue(any("yan" in parca for parca in argv), argv)
        self.assertIn("--editor", self.baslatilan[3])

    async def test_arama_ve_is_bekleyenler_filtresi(self):
        c.proje_ekle(str(self.ikinci), dosya=self.ayar)
        app = self.uygulama()
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            projeler = app.query_one("#projeler")
            self.assertEqual(2, projeler.row_count)
            await pilot.press("slash", "i", "k", "i")
            await pilot.pause()
            self.assertEqual(1, projeler.row_count)
            self.assertEqual("ikinci", app.secili)
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(2, projeler.row_count)
            self.assertIs(projeler, app.focused)
            await pilot.press("b")  # yalnız iş bekleyenler: 'ikinci' boş ve temiz
            await pilot.pause()
            self.assertEqual(["proje"], [str(projeler.get_row_at(i)[1]) for i in range(projeler.row_count)])

    async def test_temizlik_secip_onaylayinca_birlesmis_worktreeyi_siler(self):
        app = self.uygulama()
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            await pilot.press("k")
            await self.bekle(app, pilot)
            self.assertIsInstance(app.screen, TemizlikEkrani)
            secim = app.screen.query_one("#adaylar")
            self.assertEqual(1, secim.option_count)  # yan-dal değişiklikli ve birleşmemiş: listede değil
            secim.select_all()
            await pilot.click("#sil")
            await pilot.pause()
            self.assertIsInstance(app.screen, OnayEkrani)
            await pilot.press("e")
            await self.bekle(app, pilot)
            await self.bekle(app, pilot)
        self.assertFalse(self.bitmis.exists())
        dallar = subprocess.run(["git", "-C", str(self.ana), "branch", "--format=%(refname:short)"],
                                capture_output=True, text=True).stdout.split()
        self.assertNotIn("bitmis-dal", dallar)
        self.assertIn("yan-dal", dallar)
        self.assertTrue(self.yan.exists())

    async def test_temizlik_vazgecince_bir_sey_silinmez(self):
        app = self.uygulama()
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            await pilot.press("k")
            await self.bekle(app, pilot)
            app.screen.query_one("#adaylar").select_all()
            await pilot.click("#sil")
            await pilot.pause()
            await pilot.press("escape")
            await self.bekle(app, pilot)
        self.assertTrue(self.bitmis.exists())

    async def test_soru_isareti_rehberi_acar_ve_kapatir(self):
        app = self.uygulama()
        async with app.run_test(size=(160, 45)) as pilot:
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
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            await pilot.press("a")
            await pilot.pause()
            app.screen.query_one("#yol").value = str(self.ikinci)
            await pilot.press("enter")
            await self.bekle(app, pilot)
            self.assertEqual(["proje", "ikinci"], [p.ad for p in c.projeleri_oku(self.ayar)])
            self.assertEqual("ikinci", app.secili)
            self.assertEqual([], c.devir_eksikleri(self.ikinci))  # kutu varsayılan işaretli
            self.assertTrue((self.ikinci / "AGENTS.md").is_file())
            app.query_one("#projeler").focus()
            await pilot.press("x")
            await pilot.pause()
            await pilot.press("e")
            await self.bekle(app, pilot)
            self.assertEqual(["proje"], [p.ad for p in c.projeleri_oku(self.ayar)])
            self.assertTrue(self.ikinci.is_dir())

    async def test_tara_bulunan_depoyu_ekler(self):
        app = self.uygulama()
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            await pilot.press("T")
            await pilot.pause()
            kutu = app.screen.query_one("#klasor")
            kutu.value = str(self.ikinci.parent)
            kutu.focus()
            await pilot.press("enter")
            await self.bekle(app, pilot)
            secim = app.screen.query_one("#bulunan")
            self.assertEqual(1, secim.option_count)  # 'proje' zaten kayıtlı
            app.screen.query_one("#devir").value = False
            await pilot.click("#ekle")
            await self.bekle(app, pilot)
        self.assertEqual(["proje", "ikinci"], [p.ad for p in c.projeleri_oku(self.ayar)])
        self.assertFalse((self.ikinci / "CLAUDE.md").exists())  # kutu kaldırıldı

    async def test_ekle_depo_olmayan_klasoru_onayla_depo_yapar(self):
        bos = self.ikinci.parent / "hackathon"
        bos.mkdir()
        app = self.uygulama()
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            await pilot.press("a")
            await pilot.pause()
            app.screen.query_one("#yol").value = str(bos)
            await pilot.press("enter")
            await pilot.pause()
            self.assertIsInstance(app.screen, OnayEkrani)
            await pilot.press("e")
            await self.bekle(app, pilot)
            self.assertTrue((bos / ".git").is_dir())
            self.assertEqual(["proje", "hackathon"], [p.ad for p in c.projeleri_oku(self.ayar)])
            self.assertEqual("hackathon", app.secili)
            self.assertTrue((bos / "CLAUDE.md").is_file())

    async def test_i_onaydan_sonra_devir_kurar(self):
        app = self.uygulama()
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            app.query_one("#projeler").focus()
            await pilot.press("i")
            await pilot.pause()
            self.assertIsInstance(app.screen, OnayEkrani)
            await pilot.press("escape")
            await pilot.pause()
            self.assertFalse((self.ana / "CLAUDE.md").exists())
            await pilot.press("i")
            await pilot.pause()
            await pilot.press("e")
            await self.bekle(app, pilot)
            self.assertEqual([], c.devir_eksikleri(self.ana))
            self.assertEqual([], app.ozetler["proje"].devir_eksik)  # yenilendi


if __name__ == "__main__":
    unittest.main()
