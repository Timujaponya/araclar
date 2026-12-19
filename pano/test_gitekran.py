"""pano'nun git ekranı (Textual kuruluysa): python -m unittest discover -s pano"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cekirdek as c

try:
    import textual  # noqa: F401
    from arayuz import PanoUygulamasi
    from ekranlar import GirdiEkrani, OnayEkrani
    from gitekran import GitEkrani, GitUygulamasi
except ImportError:  # Textual yalnızca kurulumun venv'inde
    PanoUygulamasi = None

KIMLIK = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
          "PANO_GIT": ""}


def git(kok, *args):
    return subprocess.run(["git", "-C", str(kok), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout


def yaz(yol: Path, metin: str) -> None:
    yol.write_text(metin, encoding="utf-8", newline="\n")


@unittest.skipIf(PanoUygulamasi is None, "Textual kurulu değil")
class GitEkraniTestleri(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.kok = self.tmp / "proje"
        self.kok.mkdir()
        git(self.kok, "init", "-q", "-b", "main")
        git(self.kok, "config", "core.autocrlf", "false")
        yaz(self.kok / "a.txt", "bir\n")
        git(self.kok, "add", ".")
        git(self.kok, "commit", "-q", "-m", "ilk")
        self.ayar = self.tmp / "projeler.json"
        c.proje_ekle(str(self.kok), dosya=self.ayar)
        self._ortam = mock.patch.dict(os.environ, KIMLIK)
        self._ortam.start()
        self.calistirilan = []

    def tearDown(self):
        self._ortam.stop()
        self._tmp.cleanup()

    async def bekle(self, app, pilot, kez=2):
        from textual.worker import WorkerCancelled
        for _ in range(kez + 3):
            try:
                await app.workers.wait_for_complete()
            except WorkerCancelled:  # exclusive işçi yenisiyle değişti: yeniden bekle
                continue
            await pilot.pause()
            kez -= 1
            if kez <= 0:
                break

    def ekran(self, app) -> "GitEkrani":
        self.assertIsInstance(app.screen, GitEkrani)
        return app.screen

    def satirlar(self, ekran, kimlik):
        t = ekran.query_one(f"#{kimlik}")
        return [[str(h) for h in t.get_row_at(i)] for i in range(t.row_count)]

    async def test_hazirla_commit_ve_geri_don(self):
        yaz(self.kok / "a.txt", "iki\n")
        yaz(self.kok / "yeni.txt", "y\n")
        app = GitUygulamasi(str(self.kok))
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            ekran = self.ekran(app)
            self.assertEqual(2, len(self.satirlar(ekran, "git-calisma")))
            self.assertIn("main", str(ekran.query_one("#git-baslik").render()))
            self.assertIn("commit bekliyor", str(ekran.query_one("#git-baslik").render()))  # Ne yapmalı?
            ekran.query_one("#git-calisma").focus()
            await pilot.press("space")  # ilk dosya hazırlanır
            await self.bekle(app, pilot)
            self.assertEqual(1, len(self.satirlar(ekran, "git-hazir")))
            self.assertIn("+", ekran.son_fark)  # odak listede: sıradaki dosyanın farkı
            await pilot.press("a")  # hepsi
            await self.bekle(app, pilot)
            self.assertEqual(0, len(self.satirlar(ekran, "git-calisma")))
            self.assertEqual(2, len(self.satirlar(ekran, "git-hazir")))
            ekran.query_one("#git-hazir").focus()
            await pilot.press("space")  # birini geri al
            await self.bekle(app, pilot)
            self.assertEqual(1, len(self.satirlar(ekran, "git-hazir")))
            await pilot.press("c")
            await pilot.pause()
            self.assertEqual("git-mesaj", app.focused.id)
            await pilot.press(*"deneme commit")
            await pilot.press("enter")
            await self.bekle(app, pilot)
            self.assertIn("✓", str(ekran.query_one("#git-durum").render()))
            self.assertEqual("", ekran.query_one("#git-mesaj").value)
            await pilot.press("escape")
            await pilot.pause()
        self.assertEqual("deneme commit", git(self.kok, "log", "-1", "--format=%s").strip())
        self.assertEqual(1, len(git(self.kok, "status", "--porcelain").splitlines()))  # hazırlanmayan kaldı

    async def test_bos_mesajla_commit_olmaz_hatalar_gosterilir(self):
        yaz(self.kok / "a.txt", "iki\n")
        app = GitUygulamasi(str(self.kok))
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            ekran = self.ekran(app)
            ekran.query_one("#git-mesaj").focus()
            await pilot.press(*"hazırlıksız")
            await pilot.press("enter")  # hazırlanmış dosya yok
            await self.bekle(app, pilot)
            self.assertIn("hazırlanmış dosya yok", str(ekran.query_one("#git-durum").render()))
            await pilot.press("escape")  # mesaj kutusundan listeye döner, ekran kapanmaz
            await pilot.pause()
            self.assertIs(ekran, app.screen)
        self.assertEqual("ilk", git(self.kok, "log", "-1", "--format=%s").strip())

    async def test_dal_olustur_degistir_ve_onayla_sil(self):
        app = GitUygulamasi(str(self.kok), panel="branch")
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            ekran = self.ekran(app)
            self.assertEqual("git-dal", ekran.aktif_sekme())
            await pilot.press("n")
            await pilot.pause()
            self.assertIsInstance(app.screen, GirdiEkrani)
            await pilot.press(*"yan")
            await pilot.press("enter")
            await self.bekle(app, pilot)
            self.assertEqual("yan", git(self.kok, "branch", "--show-current").strip())
            tablo = ekran.query_one("#git-dallar")
            tablo.focus()
            satir = next(i for i, s in enumerate(self.satirlar(ekran, "git-dallar")) if s[0].strip() == "main")
            tablo.move_cursor(row=satir)
            await pilot.press("enter")  # main'e geç
            await self.bekle(app, pilot)
            self.assertEqual("main", git(self.kok, "branch", "--show-current").strip())
            satir = next(i for i, s in enumerate(self.satirlar(ekran, "git-dallar")) if s[0].strip() == "yan")
            tablo.move_cursor(row=satir)
            await pilot.press("D")
            await pilot.pause()
            self.assertIsInstance(app.screen, OnayEkrani)
            await pilot.press("escape")  # vazgeç: silinmez
            await pilot.pause()
            self.assertIn("yan", git(self.kok, "branch", "--format=%(refname:short)").split())
            await pilot.press("D")
            await pilot.pause()
            await pilot.press("e")
            await self.bekle(app, pilot)
        self.assertNotIn("yan", git(self.kok, "branch", "--format=%(refname:short)").split())

    async def test_birlestirme_cakismasi_gosterilir_ve_iptal(self):
        git(self.kok, "switch", "-q", "-c", "yan")
        yaz(self.kok / "a.txt", "yan\n")
        git(self.kok, "commit", "-q", "-am", "yan")
        git(self.kok, "switch", "-q", "main")
        yaz(self.kok / "a.txt", "ana\n")
        git(self.kok, "commit", "-q", "-am", "ana")
        app = GitUygulamasi(str(self.kok), panel="branch")
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            ekran = self.ekran(app)
            tablo = ekran.query_one("#git-dallar")
            tablo.focus()
            tablo.move_cursor(row=next(i for i, s in enumerate(self.satirlar(ekran, "git-dallar"))
                                       if s[0].strip() == "yan"))
            await pilot.press("m")
            await pilot.pause()
            self.assertIsInstance(app.screen, OnayEkrani)
            await pilot.press("e")
            await self.bekle(app, pilot, 3)
            self.assertIn("çakışma", str(ekran.query_one("#git-durum").render()))
            self.assertIn("BİRLEŞTİRME SÜRÜYOR", str(ekran.query_one("#git-baslik").render()))
            calisma = self.satirlar(ekran, "git-calisma")
            self.assertEqual("a.txt", calisma[0][1])
            self.assertEqual("çakışma", calisma[0][2])
            ekran.query_one("#git-calisma").focus()
            await pilot.press("space")  # işaretler duruyor: hazırlanmaz
            await self.bekle(app, pilot)
            self.assertIn("işaret", str(ekran.query_one("#git-durum").render()))
            await pilot.press("x")
            await pilot.pause()
            await pilot.press("e")
            await self.bekle(app, pilot)
            self.assertNotIn("SÜRÜYOR", str(ekran.query_one("#git-baslik").render()))
        self.assertEqual("ana\n", (self.kok / "a.txt").read_text("utf-8"))

    async def test_stash_kaydet_ve_pop(self):
        yaz(self.kok / "a.txt", "iki\n")
        app = GitUygulamasi(str(self.kok))
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            ekran = self.ekran(app)
            await pilot.press("s")
            await pilot.pause()
            await pilot.press(*"ara")
            await pilot.press("enter")
            await self.bekle(app, pilot)
            self.assertEqual("bir\n", (self.kok / "a.txt").read_text("utf-8"))
            await pilot.press("3")
            await self.bekle(app, pilot)
            self.assertEqual(1, len(self.satirlar(ekran, "git-stashler")))
            await pilot.press("g")
            await self.bekle(app, pilot)
            self.assertEqual(0, len(self.satirlar(ekran, "git-stashler")))
        self.assertEqual("iki\n", (self.kok / "a.txt").read_text("utf-8"))

    async def test_pano_G_git_ekranini_acar_lazygit_akisi_degismez(self):
        app = PanoUygulamasi(ayar=self.ayar, aralik=0, baslat=lambda argv: None,
                             lazygit_calistir=lambda argv, kok, ortam: self.calistirilan.append(argv))
        with mock.patch.object(c, "lazygit_yolu", return_value="lazygit-var"), \
                mock.patch.dict("os.environ", {"LG_CONFIG_FILE": ""}):
            async with app.run_test(size=(160, 45)) as pilot:
                await self.bekle(app, pilot)
                await pilot.press("g")  # varsayılan: lazygit
                await self.bekle(app, pilot)
                self.assertEqual(1, len(self.calistirilan))
                self.assertNotIsInstance(app.screen, GitEkrani)
                await pilot.press("G")
                await self.bekle(app, pilot)
                ekran = self.ekran(app)
                self.assertIn("proje", ekran.baslik)
                await pilot.press("k")  # panonun temizlik tuşu git ekranında çalışmaz
                await pilot.pause()
                self.assertIs(ekran, app.screen)
                await pilot.press("escape")
                await self.bekle(app, pilot)
                self.assertNotIsInstance(app.screen, GitEkrani)
                self.assertIn("G: pano git", str(app.query_one("#durum").render()))

    async def test_lazygit_yoksa_ya_da_tercih_panoysa_git_ekrani(self):
        for tercih, lazygit in ((None, None), ("pano", "lazygit-var")):
            with self.subTest(tercih=tercih, lazygit=lazygit):
                self.calistirilan.clear()
                app = PanoUygulamasi(ayar=self.ayar, aralik=0, baslat=lambda argv: None, git_arayuzu=tercih,
                                     lazygit_calistir=lambda argv, kok, ortam: self.calistirilan.append(argv))
                with mock.patch.object(c, "lazygit_yolu", return_value=lazygit):
                    async with app.run_test(size=(160, 45)) as pilot:
                        await self.bekle(app, pilot)
                        await pilot.press("enter")  # proje satırı
                        await self.bekle(app, pilot)
                        self.assertIsInstance(app.screen, GitEkrani)
                self.assertEqual([], self.calistirilan)

    async def test_sekme_tuslari(self):
        app = PanoUygulamasi(ayar=self.ayar, aralik=0, baslat=lambda argv: None)
        async with app.run_test(size=(160, 45)) as pilot:
            await self.bekle(app, pilot)
            await pilot.press("right_square_bracket")
            await pilot.pause()
            self.assertEqual("sekme-dal", app.query_one("#ayrinti").active)
            await pilot.press("left_square_bracket", "left_square_bracket")
            await pilot.pause()
            self.assertEqual("sekme-skills", app.query_one("#ayrinti").active)
            await pilot.press("left_square_bracket")
            await pilot.pause()
            self.assertEqual("sekme-gecmis", app.query_one("#ayrinti").active)


if __name__ == "__main__":
    unittest.main()
