"""pano çekirdeği birim testleri (saf mantık): python -m unittest discover -s pano"""
import json
import tempfile
import unittest
from pathlib import Path

import cekirdek as c


class YolTestleri(unittest.TestCase):
    def test_wsl_yolu_windows_yoluna_doner(self):
        self.assertEqual("C:/Users/x/proje", c.windows_yolu("/mnt/c/Users/x/proje"))
        self.assertEqual("D:/", c.windows_yolu("/mnt/d"))
        self.assertIsNone(c.windows_yolu("/home/x"))
        self.assertIsNone(c.windows_yolu("/mnt/cc/x"))

    def test_saklama_bicimi_tek(self):
        for girdi in ("C:\\Users\\x\\proje", "c:/Users/x/proje/", "/mnt/c/Users/x/proje"):
            self.assertEqual("C:/Users/x/proje", c.saklama_yolu(girdi))
        self.assertEqual("/home/x/proje", c.saklama_yolu("/home/x/proje/"))

    @unittest.skipIf(c.POSIX, "Windows kısa adları")
    def test_kisa_ad_uzun_adla_ayni_klasor(self):
        import ctypes
        with tempfile.TemporaryDirectory() as gecici:
            uzun = Path(gecici).resolve() / "uzun klasor adi"
            uzun.mkdir()
            tampon = ctypes.create_unicode_buffer(1024)
            ctypes.windll.kernel32.GetShortPathNameW(str(uzun), tampon, len(tampon))
            if "~" not in Path(tampon.value).name:
                self.skipTest("Bu sürücüde kısa ad kapalı")
            self.assertTrue(c.ayni_yol(tampon.value, str(uzun)))
            self.assertEqual(uzun.as_posix() + "/yok", c.saklama_yolu(tampon.value + "\\yok"))
        self.assertEqual("C:/yok~1/x", c.saklama_yolu("C:/yok~1/x"))

    def test_yerel_yol_ortama_gore(self):
        self.assertEqual("/mnt/c/Users/x/p q", c.yerel_yol("C:/Users/x/p q", posix=True))
        self.assertEqual("C:/Users/x/p q", c.yerel_yol("/mnt/c/Users/x/p q", posix=False))
        self.assertEqual("/home/x", c.yerel_yol("/home/x", posix=True))
        self.assertIsNone(c.yerel_yol("/home/x", posix=False))

    def test_ayni_yol(self):
        self.assertTrue(c.ayni_yol("C:\\Users\\X\\p", "/mnt/c/users/x/p"))
        self.assertFalse(c.ayni_yol("/home/a", "/home/A"))


class AyristiriciTestleri(unittest.TestCase):
    def test_durum_v2(self):
        metin = "\0".join([
            "# branch.oid 1234abcd", "# branch.head ozellik", "# branch.upstream origin/ozellik", "# branch.ab +2 -1",
            "1 .M N... 100644 100644 100644 aaa bbb dosya bosluklu.txt",
            "2 R. N... 100644 100644 100644 aaa bbb R100 yeni.txt", "eski.txt",
            "u UU N... 100644 100644 100644 100644 a b c cakisan.cs",
            "? izlenmeyen/a.txt", ""])
        d = c.durum_ayristir(metin)
        self.assertEqual("ozellik", d.dal)
        self.assertEqual("origin/ozellik", d.upstream)
        self.assertEqual((2, 1), (d.onde, d.geride))
        self.assertEqual([(".M", "dosya bosluklu.txt"), ("R.", "yeni.txt"), ("UU", "cakisan.cs"), ("??", "izlenmeyen/a.txt")],
                         d.dosyalar)
        self.assertEqual(1, d.cakisma)

    def test_durum_ayrik_ve_ilk(self):
        d = c.durum_ayristir("# branch.oid (initial)\0# branch.head (detached)\0")
        self.assertEqual(("", ""), (d.dal, d.oid))
        self.assertIsNone(d.onde)

    def test_worktree_listesi_yollari_cevrilir(self):
        metin = ("worktree C:/Users/x/proje\nHEAD aaa\nbranch refs/heads/master\n\n"
                 "worktree C:/Users/x/proje/.claude/worktrees/y\nHEAD bbb\nbranch refs/heads/claude/y\n"
                 "prunable gitdir file points to non-existent location\n\n"
                 "worktree /mnt/c/Users/x/z\nHEAD ccc\ndetached\nlocked\n")
        liste = c.worktree_ayristir(metin, posix=True)
        self.assertEqual(["/mnt/c/Users/x/proje", "/mnt/c/Users/x/proje/.claude/worktrees/y", "/mnt/c/Users/x/z"],
                         [w.yol for w in liste])
        self.assertEqual(["master", "claude/y", ""], [w.dal for w in liste])
        self.assertTrue(liste[1].budanabilir)
        self.assertTrue(liste[2].ayrik and liste[2].kilitli)
        self.assertEqual("C:/Users/x/z", c.worktree_ayristir(metin, posix=False)[2].yol)

    def test_dallar(self):
        metin = "main\0aaa\x002026-01-02T10:00:00+03:00\0origin/main\0*\0ilk\nyan\0bbb\x002026-01-01T09:00:00+03:00\0\0 \0konu: x\n"
        dallar = c.dallar_ayristir(metin)
        self.assertEqual(["main", "yan"], [d.ad for d in dallar])
        self.assertTrue(dallar[0].gecerli)
        self.assertEqual("origin/main", dallar[0].upstream)
        self.assertEqual("konu: x", dallar[1].konu)

    def test_onde_geride(self):
        self.assertEqual((3, 0), c.onde_geride_ayristir("3\t0\n"))
        with self.assertRaises(ValueError):
            c.onde_geride_ayristir("")

    def test_son_commit(self):
        k = c.son_commit_ayristir("abc1234\0Konu\0Yazar\x002 hours ago\x002026-01-01T00:00:00+00:00\n")
        self.assertEqual(("abc1234", "Konu", "Yazar"), (k.oid, k.konu, k.yazar))
        self.assertIsNone(c.son_commit_ayristir(""))

    def test_okunmamis_mesaj_sayisi(self):
        mesajlar = [{"kimden": "claude", "kime": "codex"}, {"kimden": "codex", "kime": "hepsi"},
                    {"kimden": "claude", "kime": "hepsi"}, {"kimden": "codex", "kime": "claude"}]
        self.assertEqual({"claude": 2, "codex": 2}, c.okunmamis_say(mesajlar, {}, {"claude", "codex"}))
        self.assertEqual({"claude": 1, "codex": 0}, c.okunmamis_say(mesajlar, {"claude": 3, "codex": 4}, {"claude", "codex"}))


class AyarTestleri(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dosya = Path(self._tmp.name) / "alt" / "projeler.json"

    def tearDown(self):
        self._tmp.cleanup()

    def test_yoksa_bos_liste(self):
        self.assertEqual([], c.projeleri_oku(self.dosya))

    def test_yaz_oku_ortak_bicimde(self):
        c.projeleri_yaz([c.Proje("p", "/mnt/c/Users/x/p")], self.dosya)
        veri = json.loads(self.dosya.read_text("utf-8"))
        self.assertEqual("C:/Users/x/p", veri["projeler"][0]["yol"])
        self.assertEqual([c.Proje("p", "C:/Users/x/p")], c.projeleri_oku(self.dosya))

    def test_bozuk_dosya_hata(self):
        self.dosya.parent.mkdir(parents=True)
        self.dosya.write_text("{bozuk", encoding="utf-8")
        with self.assertRaises(c.Hata):
            c.projeleri_oku(self.dosya)

    def test_cikar_ad_ya_da_yolla(self):
        c.projeleri_yaz([c.Proje("a", "C:/x/a"), c.Proje("b", "C:/x/b")], self.dosya)
        c.proje_cikar("/mnt/c/x/b", self.dosya)
        self.assertEqual(["a"], [p.ad for p in c.projeleri_oku(self.dosya)])
        c.proje_cikar("a", self.dosya)
        self.assertEqual([], c.projeleri_oku(self.dosya))
        with self.assertRaises(c.Hata):
            c.proje_cikar("yok", self.dosya)


if __name__ == "__main__":
    unittest.main()
