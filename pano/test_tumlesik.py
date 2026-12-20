"""Geçici git depolarıyla tümleşik testler: python -m unittest discover -s pano"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cekirdek as c

PANO = Path(__file__).resolve().parent
DEVIR = PANO.parent / "devir" / "devir.py"


def git(kok, *args):
    return subprocess.run(["git", "-C", str(kok), *args], check=True, capture_output=True, text=True).stdout


def depo_kur(kok: Path) -> None:
    kok.mkdir(parents=True)
    git(kok, "init", "-q", "-b", "main")
    git(kok, "config", "user.email", "t@t")
    git(kok, "config", "user.name", "t")
    git(kok, "config", "core.autocrlf", "false")
    (kok / "a.txt").write_text("bir\n", encoding="utf-8")
    git(kok, "add", ".")
    git(kok, "commit", "-q", "-m", "ilk")


class DepoTestleri(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.ana = self.tmp / "proje"
        depo_kur(self.ana)
        # birleşmiş dal, önde dal, worktree'deki dal
        git(self.ana, "branch", "eski")
        git(self.ana, "switch", "-q", "-c", "ozellik")
        (self.ana / "b.txt").write_text("b\n", encoding="utf-8")
        git(self.ana, "add", ".")
        git(self.ana, "commit", "-q", "-m", "özellik commit")
        git(self.ana, "switch", "-q", "main")
        self.yan = self.tmp / "yan klasor"
        git(self.ana, "worktree", "add", "-q", "-b", "yan-dal", str(self.yan))
        (self.yan / "a.txt").write_text("bir\niki\n", encoding="utf-8")
        (self.yan / "yeni.txt").write_text("yeni\n", encoding="utf-8")
        self.ayar = self.tmp / "ayar" / "projeler.json"

    def tearDown(self):
        self._tmp.cleanup()

    def test_ana_klasor_worktreeden_bulunur(self):
        self.assertTrue(c.ayni_yol(str(self.ana.resolve()), c.ana_klasor(str(self.yan))))

    def test_worktree_eklenince_ana_depo_kaydedilir_ve_tekrar_reddedilir(self):
        p = c.proje_ekle(str(self.yan), dosya=self.ayar)
        self.assertEqual("proje", p.ad)
        with self.assertRaises(c.Hata):
            c.proje_ekle(str(self.ana), dosya=self.ayar)
        with self.assertRaises(c.Hata):
            c.proje_ekle(str(self.tmp), dosya=self.ayar)  # git deposu değil

    def test_proje_ozeti(self):
        oz = c.proje_ozeti(c.Proje("proje", c.saklama_yolu(str(self.ana))))
        self.assertEqual("", oz.hata)
        self.assertEqual("main", oz.durum.dal)
        self.assertEqual(0, oz.durum.degisen)
        self.assertEqual("ilk", oz.son.konu)
        self.assertEqual(["main", "yan-dal"], [w.dal for w in oz.worktreeler])
        yan = oz.worktreeler[1]
        self.assertEqual([(".M", "a.txt"), ("??", "yeni.txt")], sorted(yan.durum.dosyalar))

    def test_erisilemeyen_proje_hatasi(self):
        oz = c.proje_ozeti(c.Proje("yok", c.saklama_yolu(str(self.tmp / "yok"))))
        self.assertIn("klasör yok", oz.hata)

    def test_dallar_ana_dala_gore(self):
        self.assertEqual("main", c.ana_dal(self.ana))
        dallar = {d.ad: d for d in c.dallar(self.ana)}
        self.assertTrue(dallar["main"].gecerli)
        self.assertEqual((1, 0, False), (dallar["ozellik"].onde, dallar["ozellik"].geride, dallar["ozellik"].birlesti))
        self.assertEqual((0, 0, True), (dallar["eski"].onde, dallar["eski"].geride, dallar["eski"].birlesti))

    def test_ana_dal_master_ise(self):
        baska = self.tmp / "baska"
        baska.mkdir()
        git(baska, "init", "-q", "-b", "master")
        git(baska, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "x")
        self.assertEqual("master", c.ana_dal(baska))

    def test_fark_onizlemesi(self):
        self.assertIn("+iki", c.fark(self.yan, "a.txt", ".M"))
        yeni = c.fark(self.yan, "yeni.txt", "??")
        self.assertIn("izlenmeyen", yeni)
        self.assertIn("+yeni", yeni)

    def test_pano_yazan_git_komutu_calistirmaz(self):
        once = git(self.ana, "for-each-ref")
        indeks = (self.ana / ".git" / "index").read_bytes()
        c.proje_ozeti(c.Proje("proje", c.saklama_yolu(str(self.ana))))
        c.dallar(self.ana)
        c.fark(self.yan, "a.txt", ".M")
        self.assertEqual(once, git(self.ana, "for-each-ref"))
        self.assertEqual(indeks, (self.ana / ".git" / "index").read_bytes())

    def test_devir_kartlari_ve_okunmamis_mesajlar(self):
        def devir(*args):
            subprocess.run([sys.executable, str(DEVIR), "--kok", str(self.yan), *args], check=True, capture_output=True)
        devir("kaydet", "--ajan", "claude", "--gorev", "Pano", "--alan", "src/**")
        devir("kaydet", "--ajan", "codex", "--gorev", "Başka", "--alan", "src/x/**")
        devir("mesaj", "--ajan", "claude", "--kime", "codex", "bitti")
        devir("mesaj", "--ajan", "codex", "--kime", "hepsi", "selam")
        devir("durum", "--ajan", "codex")  # codex okudu
        oz = c.proje_ozeti(c.Proje("proje", c.saklama_yolu(str(self.ana))))
        self.assertEqual({"claude", "codex"}, set(oz.devir.kartlar))
        self.assertEqual("Pano", oz.devir.kartlar["claude"]["gorev"])
        self.assertEqual({"claude": 1, "codex": 0}, oz.devir.okunmamis)
        self.assertTrue(any("ÇAKIŞMA" in u for u in oz.devir.uyarilar))

    def test_devir_kaydi_yoksa_bos(self):
        dv = c.devir_oku(self.ana)
        self.assertEqual(({}, {}), (dv.kartlar, dv.okunmamis))

    def test_lazygit_komutu_kullanici_ayarini_korur(self):
        sahte = self.tmp / "lg"
        kullanici = self.tmp / "kullanici.yml"
        os.environ["LG_CONFIG_FILE"] = str(kullanici)
        try:
            argv, ortam = c.lazygit_komutu(str(self.ana), exe=str(sahte))
        finally:
            del os.environ["LG_CONFIG_FILE"]
        self.assertEqual([str(sahte), "-p", str(self.ana)], argv)
        self.assertEqual([str(kullanici), str(c.LAZYGIT_AYARI)], ortam["LG_CONFIG_FILE"].split(","))

    def test_komut_satiri(self):
        ortam = {**os.environ, "PANO_AYAR": str(self.ayar)}

        def pano(*args):
            r = subprocess.run([sys.executable, str(PANO), *args], capture_output=True, text=True,
                               encoding="utf-8", env=ortam)
            return r.returncode, r.stdout + r.stderr
        kod, cikti = pano("ekle", str(self.yan), "--ad", "deneme")
        self.assertEqual(0, kod, cikti)
        kod, cikti = pano("liste")
        self.assertIn("deneme", cikti)
        kod, cikti = pano("ozet", str(self.yan))
        self.assertEqual(0, kod, cikti)
        self.assertIn("yan-dal", cikti)
        self.assertIn("değişen 2", cikti)
        kod, cikti = pano("dal", "ozellik", "--kok", str(self.ana))
        self.assertEqual(0, kod, cikti)
        self.assertIn("↑1 ↓0", cikti)
        kod, cikti = pano("rehber")
        self.assertEqual(0, kod, cikti)
        self.assertIn("# Kullanım rehberi", cikti)  # tty değilken olduğu gibi
        kod, cikti = pano("cikar", "deneme")
        self.assertEqual(0, kod, cikti)
        self.assertEqual([], c.projeleri_oku(self.ayar))

    def pano(self, *args):
        ortam = {**os.environ, "PANO_AYAR": str(self.ayar)}
        r = subprocess.run([sys.executable, str(PANO), *args], capture_output=True, text=True,
                           encoding="utf-8", env=ortam)
        return r.returncode, r.stdout + r.stderr

    def test_ekle_devir_dosyalarini_yazar_ve_tekrarda_bozmaz(self):
        (self.ana / "CLAUDE.md").write_text("# Kendi notlarım\n", encoding="utf-8")
        self.assertEqual([*c.DEVIR_PARCALARI, ".git/info/exclude"], c.devir_eksikleri(str(self.ana)))
        kod, cikti = self.pano("ekle", str(self.yan))  # worktree verilir, ana klasöre yazılır
        self.assertEqual(0, kod, cikti)
        self.assertIn("devir kuruldu", cikti)
        self.assertEqual([], c.devir_eksikleri(str(self.ana)))
        for parca in c.DEVIR_PARCALARI:
            self.assertTrue((self.ana / parca).is_file(), parca)
        self.assertFalse((self.yan / "CLAUDE.md").exists())
        claude = (self.ana / "CLAUDE.md").read_text("utf-8")
        self.assertTrue(claude.startswith("# Kendi notlarım"))
        # zaten kayıtlıyken hata vermez, bloğu ikinci kez yazmaz
        kod, cikti = self.pano("ekle", "proje")
        self.assertEqual(0, kod, cikti)
        self.assertIn("zaten kayıtlı", cikti)
        self.assertIn("zaten kurulu", cikti)
        self.assertEqual(claude, (self.ana / "CLAUDE.md").read_text("utf-8"))
        self.assertEqual(1, claude.count("devir:basla"))
        self.assertEqual(1, len(c.projeleri_oku(self.ayar)))

    def test_eski_kuruluma_yalnizca_eksik_mimariyi_ekler(self):
        kod, cikti = self.pano("ekle", str(self.ana))
        self.assertEqual(kod, 0, cikti)
        gunluk = self.ana / "PROJECT_LOG.md"
        gunluk.write_bytes("Özel günlük\r\n".encode())
        mimari = self.ana / "PROJECT_ARCHITECTURE.md"
        mimari.unlink()
        self.assertEqual(c.devir_eksikleri(self.ana), [mimari.name])
        kod, cikti = self.pano("ekle", str(self.ana))
        self.assertEqual(kod, 0, cikti)
        self.assertTrue(mimari.is_file())
        self.assertEqual(gunluk.read_bytes(), "Özel günlük\r\n".encode())
        self.assertEqual(c.devir_eksikleri(self.ana), [])

    def test_ekle_varsayilan_yerel_paylasilan_ile_commitlenecek(self):
        git(self.ana, "config", "core.autocrlf", "false")
        (self.ana / "CLAUDE.md").write_text("# Ekip\n", encoding="utf-8")
        git(self.ana, "add", "CLAUDE.md")
        git(self.ana, "commit", "-q", "-m", "ekip notu")
        kod, cikti = self.pano("ekle", str(self.ana))
        self.assertEqual(0, kod, cikti)
        self.assertIn("yalnızca bu bilgisayar", cikti)
        durum = git(self.ana, "status", "--porcelain", "--untracked-files=all")
        self.assertEqual("", durum.strip())  # ana klasörde push'lanacak devir dosyası yok
        self.assertEqual("# Ekip\n", (self.ana / "CLAUDE.md").read_text("utf-8"))
        self.assertEqual([], c.devir_eksikleri(str(self.ana)))
        # paylaşılan kurulum: commit'lenmek üzere yazar
        ikinci = self.tmp / "ikinci"
        depo_kur(ikinci)
        kod, cikti = self.pano("ekle", str(ikinci), "--paylasilan")
        self.assertEqual(0, kod, cikti)
        self.assertIn("commit'lemeyi unutma", cikti)
        self.assertIn("CLAUDE.md", git(ikinci, "status", "--porcelain"))
        self.assertTrue(c.devir_eksikleri(str(ikinci)))  # commit'lenene kadar push'lanmaya açık sayılır
        git(ikinci, "add", ".")
        git(ikinci, "commit", "-q", "-m", "devir")
        self.assertEqual([], c.devir_eksikleri(str(ikinci)))

    def test_depo_olmayan_klasor_uyari_ve_depo_yap(self):
        bos = self.tmp / "hackathon"
        bos.mkdir()
        (bos / "not.txt").write_text("x\n", encoding="utf-8")
        with self.assertRaises(c.DepoDegil):
            c.ana_klasor(str(bos))
        r = subprocess.run([sys.executable, str(PANO), "ekle", str(bos)], capture_output=True, text=True,
                           encoding="utf-8", env={**os.environ, "PANO_AYAR": str(self.ayar)}, stdin=subprocess.DEVNULL)
        self.assertEqual(1, r.returncode)
        self.assertIn("git deposu değil", r.stderr)
        self.assertIn("--depo-yap", r.stderr)
        self.assertFalse((bos / ".git").exists())
        kod, cikti = self.pano("ekle", str(bos), "--depo-yap")
        self.assertEqual(0, kod, cikti)
        self.assertIn("git deposu oluşturuldu", cikti)
        self.assertTrue((bos / ".git").is_dir())
        self.assertEqual("main", git(bos, "symbolic-ref", "--short", "HEAD").strip())
        self.assertEqual("x\n", (bos / "not.txt").read_text("utf-8"))  # dosyaya dokunulmaz
        self.assertEqual([], c.devir_eksikleri(str(bos)))
        oz = c.proje_ozeti(c.projeleri_oku(self.ayar)[0])  # commit'siz depo da okunur
        self.assertFalse(oz.hata)
        self.assertEqual("main", oz.durum.dal)

    def test_depo_yap_ev_klasorunu_ve_var_olan_depoyu_reddeder(self):
        with self.assertRaises(c.Hata):
            c.depo_yap(str(Path.home()))
        with self.assertRaises(c.Hata):
            c.depo_yap(str(self.ana))
        ayri = self.tmp / "ayri"
        ayri.mkdir()
        kod, cikti = self.pano("depo", str(ayri))
        self.assertEqual(0, kod, cikti)
        self.assertTrue((ayri / ".git").is_dir())
        self.assertEqual([], c.projeleri_oku(self.ayar))  # pano depo listeye eklemez

    def test_ekle_devirsiz_dosya_yazmaz_sonra_tamamlanir(self):
        kod, cikti = self.pano("ekle", str(self.ana), "--devirsiz")
        self.assertEqual(0, kod, cikti)
        self.assertFalse((self.ana / "CLAUDE.md").exists())
        self.assertFalse((self.ana / "tools").exists())
        oz = c.proje_ozeti(c.projeleri_oku(self.ayar)[0])
        self.assertTrue(oz.devir_eksik)
        self.assertIn("devir dosyaları eksik", " ".join(o.metin for o in c.proje_onerileri(oz)))
        kod, cikti = self.pano("ekle", str(self.ana))  # kayıtlı projede eksikleri tamamlar
        self.assertEqual(0, kod, cikti)
        self.assertEqual([], c.devir_eksikleri(str(self.ana)))


@unittest.skipUnless(os.name != "nt" and Path("/mnt/c/Users").is_dir(), "yalnızca WSL")
class WslWindowsWorktreeTesti(unittest.TestCase):
    """Windows git'in açtığı worktree: .git dosyası ve worktree listesi 'C:/..' yolları içerir."""

    def test_windows_yollu_worktree_okunur(self):
        kok = Path("/mnt/c/Users") / os.environ.get("PANO_TEST_WIN_KULLANICI", "Public")
        if not os.access(kok, os.W_OK):
            self.skipTest(f"{kok} yazılamıyor")
        with tempfile.TemporaryDirectory(dir=kok, prefix="pano-test-") as tmp:
            ana = Path(tmp) / "proje"
            depo_kur(ana)
            yan = Path(tmp) / "yan"
            git(ana, "worktree", "add", "-q", "-b", "yan-dal", str(yan))
            # Windows git'in yazacağı biçime çevir
            win = c.windows_yolu
            (yan / ".git").write_text(f"gitdir: {win(str(ana / '.git' / 'worktrees' / 'yan'))}\n", encoding="utf-8")
            (ana / ".git" / "worktrees" / "yan" / "gitdir").write_text(win(str(yan / ".git")) + "\n", encoding="utf-8")
            (yan / "yeni.txt").write_text("x\n", encoding="utf-8")
            oz = c.proje_ozeti(c.Proje("proje", c.saklama_yolu(str(ana))))
            self.assertEqual("", oz.hata)
            w = oz.worktreeler[1]
            self.assertEqual((str(yan), "yan-dal", False), (w.yol, w.dal, w.budanabilir))
            self.assertEqual([("??", "yeni.txt")], w.durum.dosyalar)
            self.assertEqual("yan-dal", c.durum_oku(yan).dal)


class OrtaGrupPanoSkillTestleri(unittest.TestCase):
    def test_arsiv_sohbet_tarama_profil_skill_ve_60_sutun(self):
        import json
        import eylemler as e
        import skill
        import araclar as kok_araclar

        with tempfile.TemporaryDirectory() as tmp:
            kok = Path(tmp)
            ayar = kok / "projeler.json"
            proje = kok / "ornek"
            depo_kur(proje)
            (proje / "package.json").write_text(json.dumps({"main": "index.js", "scripts": {"test": "jest", "build": "vite build"}}), encoding="utf-8")
            (proje / "main.py").write_text("print(1)\n", encoding="utf-8")

            # Y44: arşivleme
            c.proje_ekle(str(proje), dosya=ayar)
            self.assertEqual(len(c.projeleri_oku(ayar)), 1)
            c.proje_arsivle(str(proje), arsiv=True, dosya=ayar)
            self.assertEqual(len(c.projeleri_oku(ayar)), 0)
            self.assertEqual(len(c.projeleri_oku(ayar, arsivli=True)), 1)
            diger = kok / "diger"
            depo_kur(diger)
            c.proje_ekle(str(diger), dosya=ayar)  # başka proje eklemek arşivi silmez
            c.proje_cikar("diger", dosya=ayar)
            self.assertEqual([p.ad for p in c.projeleri_oku(ayar, arsivli=True)], ["ornek"])
            c.proje_ekle(str(proje), dosya=ayar)
            self.assertEqual([p.ad for p in c.projeleri_oku(ayar)], ["ornek"])

            # Y47: dal değiştirmeden önce çalışan sohbetler
            kart_dizini = c.devir.kayit_klasoru(proje) / "kartlar"
            kart_dizini.mkdir(parents=True, exist_ok=True)
            (kart_dizini / "claude.json").write_text(json.dumps({"durum": "aktif", "klasor": str(proje), "gorev": "İş"}), encoding="utf-8")
            self.assertEqual(len(c.calisan_sohbetler(proje, sohbet_db=kok / "yok.sqlite3")), 1)

            # Y50: yavaş klasör atlama
            yavas = kok / "yavas" / "gizli"
            depo_kur(yavas)
            self.assertNotIn(str(yavas), e.depolari_tara(str(kok), atla={"yavas"}))

            # C61 · C62: proje profili
            profil = c.proje_profili(proje)
            self.assertIn("Python", profil["diller"])
            self.assertIn("JavaScript/TypeScript", profil["diller"])
            self.assertIn("npm test", profil["test_komutlari"])
            self.assertIn("npm run build", profil["derleme_komutlari"])

            # Y52, Y54, Y55·Y58, Y56, Y57: Skill araçları
            kars = skill.talimat_karsilastir("a\nb", "a\nc")
            self.assertTrue(kars[1]["farkli"])
            taslak = skill.taslak_olustur("deneme-skill", "Adım 1\nAdım 2")
            self.assertIn("name: deneme-skill", taslak)
            (proje / ".claude/skills/deneme-skill").mkdir(parents=True)
            (proje / ".claude/skills/deneme-skill/SKILL.md").write_text(taslak, encoding="utf-8")
            plan = skill.kurulum_plani("deneme-skill", proje_yolu=proje, kullanici_yolu=kok / "ev")
            self.assertTrue(any(p["kapsam"] == "proje" and p["cakisma"] for p in plan))
            self.assertTrue(any(p["kapsam"] == "kullanici" and not p["cakisma"] for p in plan))
            yeni_paketler = skill.paket_kopyala({"temel": ["a", "b"]}, "temel", "ozel", ekle=("c",), cikar=("a",))
            self.assertEqual(yeni_paketler["ozel"], ["b", "c"])
            etkilenen = skill.paket_etkilenen_projeler(["deneme-skill"], [proje])
            self.assertEqual(len(etkilenen), 1)

            # Y89: 60 sütunda ana işlemler taşmaz
            for _, (ad, aciklama, _) in kok_araclar.SECENEKLER.items():
                self.assertLessEqual(len(f"  1) {ad} · {aciklama}"), 60)

            # Yüksek Batch 5: Y48·Y49, Y51·Y53, Y59, Y60
            oz = c.proje_ozeti(c.Proje("ornek", c.saklama_yolu(str(proje))))
            gruplar = c.worktree_grupla([oz])
            self.assertEqual(gruplar[0]["proje"], "ornek")
            tablo = skill.kurulu_skill_tablosu(proje, ajan="claude")
            self.assertEqual(len(tablo), 1)
            denenen = []
            self.assertTrue(all(x["basarili"] for x in skill.kismi_kurulum_yeniden_dene(
                [{"hedef": "a", "basarili": True}, {"hedef": "b", "basarili": False}],
                lambda s: (denenen.append(s["hedef"]), True)[1])))
            self.assertEqual(denenen, ["b"])
            md = proje / ".claude/skills/deneme-skill/SKILL.md"
            eski = md.read_text("utf-8")
            skill.skill_yedekle(md)
            md.write_text("bozuk\n", encoding="utf-8")
            self.assertTrue(skill.skill_geri_al(md))
            self.assertEqual(md.read_text("utf-8"), eski)


if __name__ == "__main__":
    unittest.main()
