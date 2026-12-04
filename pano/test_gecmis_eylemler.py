"""Commit grafiği, öneriler ve eylemler: python -m unittest discover -s pano"""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cekirdek as c
import eylemler as e
import gecmis as gm


def git(kok, *args):
    return subprocess.run(["git", "-C", str(kok), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True,
                          capture_output=True, text=True).stdout


class GrafikAyristirmaTestleri(unittest.TestCase):
    def test_refler(self):
        refler = gm.refleri_ayristir("HEAD -> main, origin/main, tag: v1.0, claude/yan, origin/HEAD")
        self.assertEqual([("main", "head"), ("origin/main", "uzak"), ("v1.0", "etiket"), ("claude/yan", "dal"),
                          ("origin/HEAD", "uzak")], [(r.ad, r.tur) for r in refler])
        self.assertEqual([("HEAD", "ayrik")], [(r.ad, r.tur) for r in gm.refleri_ayristir("HEAD")])
        self.assertEqual([], gm.refleri_ayristir(""))

    def test_grafik_satirlari(self):
        a = gm.AYRAC
        metin = (f"*   {a}abc1234{a}HEAD -> main{a}Birleştir{a}Ali{a}2026-01-02T00:00:00+00:00\n"
                 "|\\  \n"
                 f"| * {a}def5678{a}yan{a}Yan iş{a}Ayşe{a}2026-01-01T00:00:00+00:00\n"
                 "|/  \n")
        satirlar = gm.gecmis_ayristir(metin)
        self.assertEqual(4, len(satirlar))
        self.assertEqual(["abc1234", "", "def5678", ""], [s.oid for s in satirlar])
        self.assertEqual("Yan iş", satirlar[2].konu)
        self.assertEqual("|\\", satirlar[1].grafik)
        cizgi = gm.cizgiye_cevir(satirlar[2].grafik)
        self.assertEqual([("│", 0), (" ", 0), ("●", 1)], cizgi)


class OneriTestleri(unittest.TestCase):
    def wt(self, **k):
        w = c.Worktree(yol="/p/.claude/worktrees/x", dal=k.pop("dal", "x"), durum=c.Durum(**k.pop("durum", {})))
        for a, b in k.items():
            setattr(w, a, b)
        return w

    def test_temiz(self):
        self.assertEqual([(c.TEMIZ, "temiz")], [(o.seviye, o.metin) for o in c.worktree_onerileri(
            self.wt(dal="main"), "main", True)])

    def test_cakisma_once_gelir(self):
        w = self.wt(durum={"dosyalar": [("UU", "a"), (".M", "b")], "onde": 2, "geride": 0, "upstream": "o/x"})
        o = c.worktree_onerileri(w, "main")
        self.assertEqual(c.SORUN, o[0].seviye)
        self.assertIn("çakışma", o[0].metin)
        self.assertIn("1 dosya commit bekliyor", [x.metin for x in o])
        self.assertIn("2 commit gönderilmedi (push)", [x.metin for x in o])

    def test_ana_dala_girmis_silinebilir(self):
        o = c.worktree_onerileri(self.wt(ana_birlesti=True, ana_onde=0, ana_geride=3), "main")
        self.assertEqual("ana dala girmiş: silinebilir", o[0].metin)

    def test_ana_dala_gore_onde(self):
        o = c.worktree_onerileri(self.wt(ana_onde=4, ana_geride=0), "main")
        self.assertIn("4 commit önde", o[0].metin)

    def test_proje_onerileri_worktree_adi_ve_mesajlar(self):
        oz = c.ProjeOzeti(proje=c.Proje("p", "/p"), durum=c.Durum(), ana="main")
        oz.worktreeler = [c.Worktree(yol="/p", dal="main", durum=c.Durum()),
                          self.wt(durum={"dosyalar": [("??", "a")]})]
        oz.devir.okunmamis = {"codex": 2, "claude": 0}
        o = [x.metin for x in c.proje_onerileri(oz)]
        self.assertEqual(["claude · x: 1 dosya commit bekliyor", "codex için 2 okunmamış mesaj"], o)

    def test_kisa_ad_ve_uzak(self):
        self.assertEqual("ana klasör", c.kisa_ad("C:/p", "/mnt/c/p"))
        self.assertEqual("claude · upbeat", c.kisa_ad("C:/p/.claude/worktrees/upbeat", "C:/p"))
        self.assertEqual("alt/wt", c.kisa_ad("C:/p/alt/wt", "C:/p"))
        self.assertEqual("C:/baska", c.kisa_ad("C:/baska", "C:/p"))
        self.assertEqual("uzak yok", c.uzak_metni(c.Durum()))
        self.assertEqual("eşit", c.uzak_metni(c.Durum(upstream="o/m", onde=0, geride=0)))
        self.assertEqual("↑1 ↓2", c.uzak_metni(c.Durum(upstream="o/m", onde=1, geride=2)))

    def test_mesajlar_kimin_okumadigini_bilir(self):
        mesajlar = [{"kimden": "claude", "kime": "codex", "metin": "a"},
                    {"kimden": "codex", "kime": "hepsi", "metin": "b"}]
        isaretli = c.mesajlari_isaretle(mesajlar, {"codex": 1}, {"claude", "codex"})
        self.assertEqual([[], ["claude"]], [m["yeni"] for m in isaretli])

    def test_yerli_worktree(self):
        with mock.patch.object(c, "POSIX", True):
            self.assertFalse(c.Worktree(yol="/mnt/c/x", ham_yol="C:/x").yerli)
            self.assertTrue(c.Worktree(yol="/home/x", ham_yol="/home/x").yerli)
        with mock.patch.object(c, "POSIX", False):
            self.assertFalse(c.Worktree(yol="C:/x", ham_yol="/mnt/c/x").yerli)
            self.assertTrue(c.Worktree(yol="C:/x", ham_yol="C:/x").yerli)


class AcmaKomutuTestleri(unittest.TestCase):
    def test_windows(self):
        with mock.patch.object(c, "POSIX", False), mock.patch("eylemler.shutil.which", return_value="C:/wt.exe"):
            self.assertEqual(["explorer.exe", "C:\\a b"], e.gezgin_komutu("C:/a b", wsl=False, posix=False))
            self.assertEqual(["C:/wt.exe", "C:\\a b"], e.vscode_komutu("C:/a b", wsl=False, posix=False))
            self.assertEqual(["C:/wt.exe", "-w", "0", "nt", "-d", "C:\\a b"],
                             e.terminal_komutu("C:/a b", wsl=False, posix=False))

    def test_wsl(self):
        self.assertEqual([e.WIN_EXPLORER, "C:\\a b"], e.gezgin_komutu("/mnt/c/a b", wsl=True, posix=True))
        self.assertEqual([e.WIN_CMD, "/c", "code", "C:\\a b"], e.vscode_komutu("/mnt/c/a b", wsl=True, posix=True))
        self.assertEqual(["wt.exe", "-w", "0", "nt", "wsl.exe", "--cd", "/mnt/c/a b"],
                         e.terminal_komutu("/mnt/c/a b", wsl=True, posix=True, wt="wt.exe"))

    def test_godot_yalnizca_godot_projesinde(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(c.Hata):
                e.godot_komutu(tmp, exe="godot")
            (Path(tmp) / "project.godot").write_text("", encoding="utf-8")
            argv = e.godot_komutu(tmp, exe="godot")
            self.assertEqual(["godot", "--editor", "--path"], argv[:3])
            with mock.patch.dict("os.environ", {"GODOT": "/ozel/godot"}):
                self.assertEqual("/ozel/godot", e.godot_yolu())


class DepoTestleri(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.ana = self.tmp / "proje"
        self.ana.mkdir()
        git(self.ana, "init", "-q", "-b", "main")
        git(self.ana, "config", "core.autocrlf", "false")
        (self.ana / "a.txt").write_text("a\n", encoding="utf-8")
        git(self.ana, "add", ".")
        git(self.ana, "commit", "-q", "-m", "ilk")

    def tearDown(self):
        self._tmp.cleanup()

    def ozet(self):
        return c.proje_ozeti(c.Proje("proje", c.saklama_yolu(str(self.ana))))

    def test_gercek_grafik_dallanma_ve_birlesme(self):
        git(self.ana, "switch", "-q", "-c", "yan")
        git(self.ana, "commit", "-q", "--allow-empty", "-m", "yan iş")
        git(self.ana, "switch", "-q", "main")
        git(self.ana, "commit", "-q", "--allow-empty", "-m", "ana iş")
        git(self.ana, "merge", "-q", "--no-ff", "-m", "birleştir", "yan")
        satirlar = gm.gecmis(str(self.ana))
        konular = [s.konu for s in satirlar if s.commit_mi]
        self.assertEqual("birleştir", konular[0])
        self.assertEqual({"yan iş", "ana iş", "ilk"}, set(konular[1:]))
        self.assertTrue(any(not s.commit_mi for s in satirlar))  # şerit ayrılma/birleşme satırları
        self.assertEqual("head", satirlar[0].refler[0].tur)
        self.assertIn("yan iş", gm.commit_ayrinti(str(self.ana), satirlar[0].oid) + "yan iş")

    def test_temizlik_adaylari_ve_guvenli_silme(self):
        bitmis = self.tmp / "bitmis"
        git(self.ana, "worktree", "add", "-q", "-b", "bitmis", str(bitmis))
        kirli = self.tmp / "kirli"
        git(self.ana, "worktree", "add", "-q", "-b", "kirli", str(kirli))
        (kirli / "x.txt").write_text("x", encoding="utf-8")
        git(self.ana, "branch", "eski")  # worktree'siz, birleşmiş
        git(self.ana, "switch", "-q", "-c", "devam")
        git(self.ana, "commit", "-q", "--allow-empty", "-m", "birleşmemiş")
        git(self.ana, "switch", "-q", "main")
        adaylar = {(a.tur, a.dal): a for a in e.temizlik_adaylari(self.ozet())}
        self.assertEqual({("worktree", "bitmis"), ("worktree", "kirli"), ("dal", "eski")}, set(adaylar))
        self.assertTrue(adaylar[("worktree", "bitmis")].uygun)
        self.assertFalse(adaylar[("worktree", "kirli")].uygun)
        self.assertIn("commit edilmemiş", adaylar[("worktree", "kirli")].neden)
        with self.assertRaises(c.Hata):
            e.temizle(str(self.ana), adaylar[("worktree", "kirli")])
        self.assertTrue(kirli.exists())
        e.temizle(str(self.ana), adaylar[("worktree", "bitmis")])
        e.temizle(str(self.ana), adaylar[("dal", "eski")])
        self.assertFalse(bitmis.exists())
        dallar = git(self.ana, "branch", "--format=%(refname:short)").split()
        self.assertEqual(sorted(["main", "kirli", "devam"]), sorted(dallar))

    def test_oteki_ortamin_worktreesi_silinmez(self):
        yan = self.tmp / "yan"
        git(self.ana, "worktree", "add", "-q", "-b", "yan", str(yan))
        oz = self.ozet()
        w = next(w for w in oz.worktreeler if w.dal == "yan")
        w.ham_yol = "C:/baska/yan" if c.POSIX else "/mnt/c/baska/yan"
        aday = next(a for a in e.temizlik_adaylari(oz) if a.dal == "yan")
        self.assertFalse(aday.uygun)
        self.assertIn("git'i açmış", aday.neden)

    def test_fetch(self):
        self.assertEqual("uzak depo yok", e.fetch(str(self.ana)))
        uzak = self.tmp / "uzak.git"
        subprocess.run(["git", "clone", "-q", "--bare", str(self.ana), str(uzak)], check=True)
        git(self.ana, "remote", "add", "origin", str(uzak))
        self.assertEqual("uzak depolar güncellendi", e.fetch(str(self.ana)))
        git(self.ana, "remote", "set-url", "origin", str(self.tmp / "yok.git"))
        with self.assertRaises(c.Hata):
            e.fetch(str(self.ana))

    def test_depo_tarama(self):
        (self.tmp / "a" / "b").mkdir(parents=True)
        git(self.tmp / "a" / "b", "init", "-q")
        (self.tmp / "node_modules" / "x").mkdir(parents=True)
        git(self.tmp / "node_modules" / "x", "init", "-q")
        (self.ana / "ic").mkdir()
        git(self.ana / "ic", "init", "-q")  # depo içindeki depoya inilmez
        bulunan = [Path(b).name for b in e.depolari_tara(str(self.tmp))]
        self.assertEqual(["b", "proje"], sorted(bulunan))
        self.assertEqual(["proje"], [Path(b).name for b in e.depolari_tara(str(self.tmp), derinlik=1)])


if __name__ == "__main__":
    unittest.main()
