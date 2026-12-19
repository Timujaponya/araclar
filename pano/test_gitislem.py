"""pano'nun kendi git işlemleri (gitislem.py), geçici depolarla: python -m unittest discover -s pano"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cekirdek as c
import gitislem as gi

KIMLIK = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def git(kok, *args):
    return subprocess.run(["git", "-C", str(kok), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout


def yaz(yol: Path, metin: str) -> None:
    yol.write_text(metin, encoding="utf-8", newline="\n")


class GitIslemTemeli(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.kok = self.tmp / "depo"
        self.kok.mkdir()
        git(self.kok, "init", "-q", "-b", "main")
        git(self.kok, "config", "core.autocrlf", "false")
        yaz(self.kok / "a.txt", "bir\n")
        git(self.kok, "add", ".")
        git(self.kok, "commit", "-q", "-m", "ilk")
        self._ortam = mock.patch.dict(os.environ, KIMLIK)
        self._ortam.start()

    def tearDown(self):
        self._ortam.stop()
        self._tmp.cleanup()

    def dallar(self, kok=None):
        return git(kok or self.kok, "branch", "--format=%(refname:short)").split()


class DegisiklikTestleri(GitIslemTemeli):
    def test_ayirma_hazir_calisma_ve_yeni(self):
        yaz(self.kok / "a.txt", "iki\n")
        git(self.kok, "add", "a.txt")
        yaz(self.kok / "a.txt", "üç\n")  # hazırlandıktan sonra yine değişti: iki listede
        yaz(self.kok / "yeni.txt", "x\n")
        _, d = gi.degisiklikler(self.kok)
        self.assertEqual(["a.txt"], [x.yol for x in d.hazir])
        self.assertEqual({"a.txt", "yeni.txt"}, {x.yol for x in d.calisma})
        self.assertEqual("M", d.hazir[0].harf)
        self.assertEqual("yeni", next(x for x in d.calisma if x.yol == "yeni.txt").aciklama)
        self.assertEqual([], d.cakisma)

    def test_ayristirici_cakisma_kodlari(self):
        durum = c.Durum(dosyalar=[("UU", "x"), ("AA", "y"), (".M", "z"), ("A.", "w"), ("??", "v")])
        d = gi.degisiklikleri_ayir(durum)
        self.assertEqual(["x", "y"], [f.yol for f in d.cakisma])
        self.assertEqual(["w"], [f.yol for f in d.hazir])
        self.assertEqual(["z", "v"], [f.yol for f in d.calisma])

    def test_hazirla_geri_al_ve_commit(self):
        yaz(self.kok / "a.txt", "iki\n")
        yaz(self.kok / "b.txt", "b\n")
        with self.assertRaises(c.Hata):
            gi.commit(self.kok, "boş")  # hazırlanmış dosya yok
        gi.hazirla(self.kok, ["a.txt", "b.txt"])
        _, d = gi.degisiklikler(self.kok)
        self.assertEqual({"a.txt", "b.txt"}, {x.yol for x in d.hazir})
        self.assertIn("+iki", gi.dosya_farki(self.kok, d.hazir[0]) if d.hazir[0].yol == "a.txt"
                      else gi.dosya_farki(self.kok, d.hazir[1]))
        gi.geri_al_hazirligi(self.kok, ["b.txt"])
        _, d = gi.degisiklikler(self.kok)
        self.assertEqual(["a.txt"], [x.yol for x in d.hazir])
        with self.assertRaises(c.Hata):
            gi.commit(self.kok, "   ")
        sonuc = gi.commit(self.kok, "a değişti")
        self.assertIn("a değişti", sonuc)
        self.assertEqual("a değişti", git(self.kok, "log", "-1", "--format=%s").strip())
        _, d = gi.degisiklikler(self.kok)
        self.assertEqual(["b.txt"], [x.yol for x in d.calisma])  # hazırlanmayan commit'e girmedi

    def test_commit_degistir_amend(self):
        yaz(self.kok / "a.txt", "iki\n")
        gi.hazirla(self.kok, ["a.txt"])
        gi.commit(self.kok, "yanlış")
        gi.commit(self.kok, "doğru", degistir=True)
        self.assertEqual(["doğru", "ilk"], git(self.kok, "log", "--format=%s").split("\n")[:2])

    def test_ilk_commit_oncesi_geri_al(self):
        bos = self.tmp / "bos"
        bos.mkdir()
        git(bos, "init", "-q", "-b", "main")
        yaz(bos / "x.txt", "x\n")
        gi.hazirla(bos, ["x.txt"])
        self.assertFalse(gi.head_var(bos))
        gi.geri_al_hazirligi(bos, ["x.txt"])
        _, d = gi.degisiklikler(bos)
        self.assertEqual([], d.hazir)
        self.assertTrue((bos / "x.txt").exists())
        gi.hazirla(bos, ["x.txt"])
        gi.commit(bos, "ilk commit")
        self.assertTrue(gi.head_var(bos))

    def test_silinen_dosya_hazirlanir(self):
        (self.kok / "a.txt").unlink()
        gi.hazirla(self.kok, ["a.txt"])
        _, d = gi.degisiklikler(self.kok)
        self.assertEqual("D", d.hazir[0].harf)


class DalTestleri(GitIslemTemeli):
    def test_olustur_degistir_sil(self):
        gi.dal_olustur(self.kok, "ozellik")
        self.assertEqual("ozellik", gi.gecerli_dal(self.kok))
        with self.assertRaises(c.Hata):
            gi.dal_sil(self.kok, "ozellik")  # açık dal
        gi.dal_degistir(self.kok, "main")
        gi.dal_sil(self.kok, "ozellik")  # commit yok: birleşmiş sayılır
        self.assertEqual(["main"], self.dallar())

    def test_gecersiz_ad_reddedilir(self):
        for ad in ("", "a b", "..x", "-x", "x~1"):
            with self.subTest(ad=ad), self.assertRaises(c.Hata):
                gi.dal_olustur(self.kok, ad)

    def test_gecmeden_olustur(self):
        gi.dal_olustur(self.kok, "sonra", gec=False)
        self.assertEqual("main", gi.gecerli_dal(self.kok))
        self.assertIn("sonra", self.dallar())

    def test_birlesmemis_dal_zorla_silinmez(self):
        gi.dal_olustur(self.kok, "yan")
        yaz(self.kok / "yan.txt", "y\n")
        gi.hazirla(self.kok, ["yan.txt"])
        gi.commit(self.kok, "yan commit")
        gi.dal_degistir(self.kok, "main")
        with self.assertRaises(c.Hata) as hata:
            gi.dal_sil(self.kok, "yan")
        self.assertIn("birleştirilmemiş", str(hata.exception))
        self.assertIn("yan", self.dallar())

    def test_baska_worktreede_acik_dal_silinmez(self):
        git(self.kok, "branch", "wt-dal")
        git(self.kok, "worktree", "add", "-q", str(self.tmp / "wt"), "wt-dal")
        with self.assertRaises(c.Hata):
            gi.dal_sil(self.kok, "wt-dal")
        self.assertIn("wt-dal", self.dallar())

    def test_kirli_klasorde_dal_degistirme_reddedilirse_hata(self):
        gi.dal_olustur(self.kok, "yan")
        yaz(self.kok / "a.txt", "yan\n")
        gi.hazirla(self.kok, ["a.txt"])
        gi.commit(self.kok, "yan")
        gi.dal_degistir(self.kok, "main")
        yaz(self.kok / "a.txt", "kirli\n")
        with self.assertRaises(c.Hata):
            gi.dal_degistir(self.kok, "yan")
        self.assertEqual("main", gi.gecerli_dal(self.kok))
        self.assertEqual("kirli\n", (self.kok / "a.txt").read_text("utf-8"))


class BirlestirmeTestleri(GitIslemTemeli):
    def cakisan_dallar(self):
        gi.dal_olustur(self.kok, "yan")
        yaz(self.kok / "a.txt", "yan\n")
        gi.hazirla(self.kok, ["a.txt"])
        gi.commit(self.kok, "yan")
        gi.dal_degistir(self.kok, "main")
        yaz(self.kok / "a.txt", "ana\n")
        gi.hazirla(self.kok, ["a.txt"])
        gi.commit(self.kok, "ana")

    def test_fast_forward(self):
        gi.dal_olustur(self.kok, "yan")
        yaz(self.kok / "b.txt", "b\n")
        gi.hazirla(self.kok, ["b.txt"])
        gi.commit(self.kok, "b")
        gi.dal_degistir(self.kok, "main")
        self.assertIn("fast-forward", gi.birlestir(self.kok, "yan"))
        self.assertTrue((self.kok / "b.txt").exists())
        self.assertIn("zaten", gi.birlestir(self.kok, "yan"))
        with self.assertRaises(c.Hata):
            gi.birlestir(self.kok, "main")

    def test_cakisma_goster_cozmeden_hazirlama_cozup_commit(self):
        self.cakisan_dallar()
        with self.assertRaises(gi.Cakisma) as hata:
            gi.birlestir(self.kok, "yan")
        self.assertEqual(["a.txt"], hata.exception.dosyalar)
        self.assertTrue(gi.birlesme_suruyor(self.kok))
        self.assertEqual("birleştirme", gi.suren_islem(self.kok))
        _, d = gi.degisiklikler(self.kok)
        self.assertEqual(["a.txt"], [x.yol for x in d.cakisma])
        self.assertIn("<<<<<<<", gi.dosya_farki(self.kok, d.cakisma[0]))
        with self.assertRaises(c.Hata):
            gi.hazirla(self.kok, ["a.txt"])  # işaretler duruyor
        with self.assertRaises(c.Hata):
            gi.commit(self.kok, "birleştir")  # çakışma çözülmedi
        with self.assertRaises(c.Hata):
            gi.birlestir(self.kok, "yan")  # yarım birleştirme varken yenisi yok
        yaz(self.kok / "a.txt", "ikisi\n")
        gi.hazirla(self.kok, ["a.txt"])
        gi.commit(self.kok, "birleştir: yan")
        self.assertFalse(gi.birlesme_suruyor(self.kok))
        self.assertEqual(2, len(git(self.kok, "log", "-1", "--format=%P").split()))

    def test_iptal(self):
        self.cakisan_dallar()
        with self.assertRaises(gi.Cakisma):
            gi.birlestir(self.kok, "yan")
        gi.birlesmeyi_iptal_et(self.kok)
        self.assertFalse(gi.birlesme_suruyor(self.kok))
        self.assertEqual("ana\n", (self.kok / "a.txt").read_text("utf-8"))
        with self.assertRaises(c.Hata):
            gi.birlesmeyi_iptal_et(self.kok)


class StashTestleri(GitIslemTemeli):
    def test_kaydet_listele_uygula_al_sil(self):
        with self.assertRaises(c.Hata):
            gi.stash_kaydet(self.kok)  # değişiklik yok
        yaz(self.kok / "a.txt", "iki\n")
        yaz(self.kok / "yeni.txt", "y\n")
        gi.stash_kaydet(self.kok, "deneme")
        self.assertFalse((self.kok / "yeni.txt").exists())  # izlenmeyen de saklandı
        liste = gi.stash_listesi(self.kok)
        self.assertEqual(1, len(liste))
        self.assertEqual("stash@{0}", liste[0].ref)
        self.assertIn("deneme", liste[0].mesaj)
        gi.stash_uygula(self.kok, "stash@{0}")
        self.assertTrue((self.kok / "yeni.txt").exists())
        self.assertEqual(1, len(gi.stash_listesi(self.kok)))  # apply listede bırakır
        git(self.kok, "checkout", "--", "a.txt")
        (self.kok / "yeni.txt").unlink()
        gi.stash_al(self.kok, "stash@{0}")
        self.assertEqual([], gi.stash_listesi(self.kok))
        gi.stash_kaydet(self.kok, "ikinci")
        gi.stash_sil(self.kok, "stash@{0}")
        self.assertEqual([], gi.stash_listesi(self.kok))
        with self.assertRaises(c.Hata):
            gi.stash_sil(self.kok, "stash@{0}; rm -rf /")

    def test_cakisan_pop_listede_kalir(self):
        yaz(self.kok / "a.txt", "saklanan\n")
        gi.stash_kaydet(self.kok)
        yaz(self.kok / "a.txt", "başka\n")
        gi.hazirla(self.kok, ["a.txt"])
        gi.commit(self.kok, "başka")
        with self.assertRaises(gi.Cakisma):
            gi.stash_al(self.kok, "stash@{0}")
        self.assertEqual(1, len(gi.stash_listesi(self.kok)))

    def test_ayristirici(self):
        liste = gi.stash_ayristir("stash@{0}\0On main: x\0002026-01-01T00:00:00+03:00\n\n")
        self.assertEqual([gi.Saklama("stash@{0}", "On main: x", "2026-01-01T00:00:00+03:00")], liste)


class UzakTestleri(GitIslemTemeli):
    def setUp(self):
        super().setUp()
        self.uzak = self.tmp / "uzak.git"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.uzak))
        git(self.kok, "remote", "add", "origin", str(self.uzak))

    def test_ilk_push_upstream_kurar_sonra_pull(self):
        self.assertIn("izleniyor", gi.push(self.kok))
        self.assertEqual("origin/main", c.durum_oku(self.kok).upstream)
        ikinci = self.tmp / "ikinci"
        git(self.tmp, "clone", "-q", str(self.uzak), str(ikinci))
        yaz(ikinci / "b.txt", "b\n")
        gi.hazirla(ikinci, ["b.txt"])
        gi.commit(ikinci, "uzaktan")
        self.assertIn("gönderildi", gi.push(ikinci))
        self.assertIn("uzak depolar güncellendi", gi.fetch(self.kok))
        self.assertEqual(1, c.durum_oku(self.kok).geride)
        self.assertIn("güncellendi", gi.pull(self.kok))
        self.assertTrue((self.kok / "b.txt").exists())
        self.assertEqual("zaten güncel", gi.pull(self.kok))

    def test_ayrismis_dalda_pull_ve_push_reddedilir(self):
        gi.push(self.kok)
        ikinci = self.tmp / "ikinci"
        git(self.tmp, "clone", "-q", str(self.uzak), str(ikinci))
        yaz(ikinci / "b.txt", "b\n")
        gi.hazirla(ikinci, ["b.txt"])
        gi.commit(ikinci, "uzaktan")
        gi.push(ikinci)
        yaz(self.kok / "c.txt", "c\n")
        gi.hazirla(self.kok, ["c.txt"])
        gi.commit(self.kok, "yerel")
        with self.assertRaises(c.Hata) as hata:
            gi.push(self.kok)
        self.assertIn("zorla push yok", str(hata.exception))
        gi.fetch(self.kok)
        with self.assertRaises(c.Hata) as hata:
            gi.pull(self.kok)
        self.assertIn("ayrışmış", str(hata.exception))
        self.assertFalse((self.kok / "b.txt").exists())  # kendiliğinden birleştirmedi

    def test_upstream_yoksa_pull_ve_uzak_yoksa_push_hata(self):
        with self.assertRaises(c.Hata):
            gi.pull(self.kok)
        git(self.kok, "remote", "remove", "origin")
        with self.assertRaises(c.Hata):
            gi.push(self.kok)


class AyarTestleri(unittest.TestCase):
    def test_tercih(self):
        with mock.patch.dict(os.environ, {"PANO_GIT": ""}):
            self.assertEqual("lazygit", gi.tercih_edilen_arayuz())
        with mock.patch.dict(os.environ, {"PANO_GIT": "pano"}):
            self.assertEqual("pano", gi.tercih_edilen_arayuz())
        with mock.patch.dict(os.environ, {"PANO_GIT": "lazygit"}):
            self.assertEqual("lazygit", gi.tercih_edilen_arayuz())


if __name__ == "__main__":
    unittest.main()
