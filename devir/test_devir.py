"""devir.py testleri: python -m unittest devir/test_devir.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ARAC = Path(__file__).with_name("devir.py")


def git(kok, *args):
    subprocess.run(["git", "-C", str(kok), *args], check=True, capture_output=True)


def devir(kok, *args):
    r = subprocess.run([sys.executable, str(ARAC), "--kok", str(kok), *args],
                       capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


class DevirTestleri(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.ana = self.tmp / "proje"
        self.ana.mkdir()
        git(self.ana, "init", "-q", "-b", "main")
        git(self.ana, "config", "user.email", "t@t")
        git(self.ana, "config", "user.name", "t")
        (self.ana / "a.txt").write_text("x")
        git(self.ana, "add", ".")
        git(self.ana, "commit", "-q", "-m", "ilk")
        self.yan = self.tmp / "yan"
        git(self.ana, "worktree", "add", "-q", "-b", "yan-dal", str(self.yan))

    def tearDown(self):
        self._tmp.cleanup()

    def test_calisma_klasorleri_ayni_kaydi_gorur(self):
        kod, _ = devir(self.yan, "kaydet", "--ajan", "claude", "--gorev", "Kalıcılık", "--alan", "addons/core/**")
        self.assertEqual(0, kod)
        kod, cikti = devir(self.ana, "durum")
        self.assertEqual(0, kod)
        self.assertIn("claude", cikti)
        self.assertIn("Kalıcılık", cikti)
        self.assertIn("yan-dal", cikti)

    def test_baska_proje_kaydi_gormez(self):
        devir(self.ana, "kaydet", "--ajan", "claude", "--gorev", "gizli")
        baska = self.tmp / "baska"
        baska.mkdir()
        git(baska, "init", "-q")
        _, cikti = devir(baska, "durum")
        self.assertNotIn("gizli", cikti)

    def test_kayit_git_klasorunde_durur_ve_calisma_agacini_kirletmez(self):
        devir(self.yan, "kaydet", "--ajan", "codex", "--gorev", "x")
        self.assertTrue((self.ana / ".git" / "devir" / "kartlar" / "codex.json").exists())
        durum = subprocess.run(["git", "-C", str(self.ana), "status", "--porcelain"],
                               capture_output=True, text=True).stdout
        self.assertEqual("", durum.strip())

    def test_git_bilgisi_kendiliginden_dolar(self):
        (self.yan / "b.txt").write_text("y")
        devir(self.yan, "kaydet", "--ajan", "claude", "--gorev", "x")
        kart = json.loads((self.ana / ".git" / "devir" / "kartlar" / "claude.json").read_text("utf-8"))
        self.assertEqual("yan-dal", kart["dal"])
        self.assertEqual(Path(kart["klasor"]).resolve(), self.yan.resolve())
        self.assertIn("b.txt", kart["degisen"])
        self.assertTrue(kart["head"])

    def test_verilmeyen_alan_onceki_degeri_korur(self):
        devir(self.ana, "kaydet", "--ajan", "claude", "--gorev", "Kalıcılık", "--sonraki", "test yaz")
        devir(self.ana, "kaydet", "--ajan", "claude", "--test", "257 geçti")
        kart = json.loads((self.ana / ".git" / "devir" / "kartlar" / "claude.json").read_text("utf-8"))
        self.assertEqual("Kalıcılık", kart["gorev"])
        self.assertEqual("test yaz", kart["sonraki"])
        self.assertEqual("257 geçti", kart["test"])

    def test_mesaj_alicida_bir_kez_gorunur(self):
        devir(self.yan, "mesaj", "--ajan", "claude", "--kime", "codex", "Kalıcılık bitti")
        _, ilk = devir(self.ana, "durum", "--ajan", "codex")
        self.assertIn("Kalıcılık bitti", ilk)
        _, ikinci = devir(self.ana, "durum", "--ajan", "codex")
        self.assertNotIn("Kalıcılık bitti", ikinci)
        _, gonderen = devir(self.ana, "durum", "--ajan", "claude")
        self.assertNotIn("Kalıcılık bitti", gonderen)

    def test_isaretlemeden_bakmak_mesaji_okundu_saymaz(self):
        devir(self.ana, "mesaj", "--ajan", "claude", "--kime", "codex", "bekleyen")
        _, bakis = devir(self.ana, "durum", "--ajan", "codex", "--isaretleme")
        self.assertIn("bekleyen", bakis)
        _, gercek = devir(self.ana, "durum", "--ajan", "codex")
        self.assertIn("bekleyen", gercek)

    def test_herkese_mesaj_herkese_gider(self):
        devir(self.ana, "mesaj", "--ajan", "claude", "--kime", "hepsi", "toplantı")
        _, cikti = devir(self.ana, "durum", "--ajan", "codex")
        self.assertIn("toplantı", cikti)

    def test_kota_kesintisi_mesajsiz_zincirleme_devral(self):
        devir(self.ana, "kaydet", "--ajan", "claude", "--gorev", "Pano", "--alan", "a.txt",
              "--sonraki", "Test et", "--karar", "Renk", "--test", "İlk test geçti")
        kaynak = self.ana / ".git/devir/kartlar/claude.json"
        once = kaynak.read_bytes()
        (self.ana / "a.txt").write_text("yarım", encoding="utf-8")
        for ajan in ("codex", "antigravity"):
            kod, cikti = devir(self.ana, "devral", "--ajan", ajan)
            self.assertEqual(0, kod, cikti)
            for metin in ("Pano", "Test et", "Renk", "İlk test geçti", "commit edilmemiş (1): a.txt"):
                self.assertIn(metin, cikti)
            self.assertNotIn("ÇAKIŞMA", devir(self.ana, "durum")[1])
        self.assertEqual(once, kaynak.read_bytes())
        self.assertEqual("yarım", (self.ana / "a.txt").read_text("utf-8"))
        self.assertNotEqual(0, devir(self.ana, "kaydet", "--ajan", "claude", "--test", "eski oturum")[0])
        kod, cikti = devir(self.ana, "kaydet", "--ajan", "claude", "--gorev", "yeni",
                           "--durum", "aktif", "--alan", "a.txt")
        self.assertEqual(0, kod, cikti)
        self.assertIn("ÇAKIŞMA: antigravity", cikti)

    def test_devral_belirsiz_veya_cakisan_isi_ezmez(self):
        for ajan in ("claude", "antigravity"):
            devir(self.ana, "kaydet", "--ajan", ajan, "--alan", "a.txt")
        komut = ("devral", "--ajan", "codex")
        self.assertIn("--kimden", devir(self.ana, *komut)[1])
        sec = (*komut, "--kimden", "claude")
        self.assertIn("Kaynak çalışma", devir(self.yan, *sec)[1])
        self.assertIn("ÇAKIŞMA: antigravity", devir(self.ana, *sec)[1])
        self.assertFalse((self.ana / ".git/devir/kartlar/codex.json").exists())
        devir(self.ana, "birak", "--ajan", "antigravity")
        self.assertEqual(0, devir(self.ana, *sec)[0])
        self.assertNotEqual(0, devir(self.ana, *sec)[0])

    def test_devret_alici_isi_alaniyla_devralir(self):
        kart = lambda: json.loads((self.ana / ".git/devir/kartlar/claude.json").read_text("utf-8"))
        devir(self.yan, "kaydet", "--ajan", "gemini", "--gorev", "başka iş")
        devir(self.ana, "kaydet", "--ajan", "claude", "--gorev", "Pano", "--alan", "pano/**", "--test", "12 geçti")
        kod, cikti = devir(self.ana, "devret", "--ajan", "claude", "--kime", "codex", "--sonraki", "arayüzü bitir")
        self.assertEqual(0, kod, cikti)
        self.assertEqual(("beklemede", "codex", ["pano/**"]),
                         tuple(kart()[a] for a in ("durum", "devredilen", "alan")))
        self.assertNotIn("DEVİR:", devir(self.ana, "durum", "--ajan", "antigravity")[1])
        gelen = devir(self.ana, "durum", "--ajan", "codex")[1]
        for parca in ("DEVİR: Pano", "pano/**", "12 geçti", "arayüzü bitir", "devredilen: codex"):
            self.assertIn(parca, gelen)
        self.assertIn("--kimden", devir(self.ana, "devral", "--ajan", "antigravity")[1])
        kod, cikti = devir(self.ana, "devral", "--ajan", "codex")
        self.assertEqual(0, kod, cikti)
        self.assertIn("alan: pano/**", cikti)
        self.assertIn("codex devraldı", devir(self.ana, "devret", "--ajan", "claude", "--kime", "antigravity")[1])

    def test_devret_gecersiz_istekleri_reddeder_ve_isaret_kalkar(self):
        devret = ("devret", "--ajan", "claude", "--kime")
        self.assertNotEqual(0, devir(self.ana, *devret, "codex")[0])
        devir(self.ana, "kaydet", "--ajan", "claude", "--gorev", "x")
        for kime in ("claude", "hepsi", "../kotu"):
            self.assertNotEqual(0, devir(self.ana, *devret, kime)[0])
        self.assertEqual(0, devir(self.ana, *devret, "codex")[0])
        devir(self.ana, "kaydet", "--ajan", "claude", "--durum", "aktif")
        self.assertNotIn("devredilen", (self.ana / ".git/devir/kartlar/claude.json").read_text("utf-8"))
        devir(self.ana, "kaydet", "--ajan", "claude", "--durum", "bitti")
        self.assertNotEqual(0, devir(self.ana, *devret, "codex")[0])

    def test_uc_asistan_sirali_devir_ve_eszamanli_calisma(self):
        ucuncu = self.tmp / "ucuncu"
        git(self.ana, "worktree", "add", "-q", "-b", "ucuncu", str(ucuncu))

        def calistir(kok, *args):
            kod, cikti = devir(kok, *args)
            self.assertEqual(0, kod, cikti)
            return cikti

        calistir(self.ana, "kaydet", "--ajan", "claude", "--durum", "beklemede",
                 "--alan", "pano/**", "--sonraki", "pano testlerini çalıştır")
        calistir(self.ana, "mesaj", "--ajan", "claude", "--kime", "codex", "Pano hazır")
        self.assertNotIn("Pano hazır", calistir(ucuncu, "durum", "--ajan", "antigravity"))
        self.assertIn("Pano hazır", calistir(self.ana, "durum", "--ajan", "codex"))
        self.assertNotIn("ÇAKIŞMA", calistir(self.ana, "kaydet", "--ajan", "codex", "--alan", "pano/**"))
        self.assertNotIn("ÇAKIŞMA", calistir(ucuncu, "kaydet", "--ajan", "antigravity", "--alan", "bakim/**"))
        self.assertNotIn("ÇAKIŞMA", calistir(self.yan, "kaydet", "--ajan", "claude",
                                              "--durum", "aktif", "--alan", "devir/**"))
        uyari = calistir(ucuncu, "kaydet", "--ajan", "antigravity", "--alan", "pano/cekirdek.py")
        self.assertIn("ÇAKIŞMA: codex", uyari)
        calistir(self.ana, "kaydet", "--ajan", "codex", "--durum", "beklemede")
        calistir(self.ana, "mesaj", "--ajan", "codex", "--kime", "antigravity", "Kontrol sende")
        durum = calistir(ucuncu, "durum", "--ajan", "antigravity")
        self.assertIn("Kontrol sende", durum)
        self.assertNotIn("ÇAKIŞMA", durum)
        self.assertNotIn("ÇAKIŞMA", calistir(self.ana, "durum"))

    def test_ayni_alan_uyari_verir(self):
        devir(self.ana, "kaydet", "--ajan", "codex", "--gorev", "kamera", "--alan", "addons/core/**")
        _, cikti = devir(self.yan, "kaydet", "--ajan", "claude", "--gorev", "ağ", "--alan", "addons/core/rules/MessageCodec.cs")
        self.assertIn("ÇAKIŞMA", cikti)
        self.assertIn("codex", cikti)

    def test_farkli_alan_uyari_vermez(self):
        devir(self.ana, "kaydet", "--ajan", "codex", "--gorev", "kamera", "--alan", "addons/core/**")
        _, cikti = devir(self.yan, "kaydet", "--ajan", "claude", "--gorev", "devkit", "--alan", "addons/devkit/**")
        self.assertNotIn("ÇAKIŞMA", cikti)

    def test_biten_isin_alani_cakismaz(self):
        devir(self.ana, "kaydet", "--ajan", "codex", "--gorev", "kamera", "--alan", "addons/core/**", "--durum", "bitti")
        _, cikti = devir(self.yan, "kaydet", "--ajan", "claude", "--gorev", "ağ", "--alan", "addons/core/**")
        self.assertNotIn("ÇAKIŞMA", cikti)

    def test_birak_alani_bosaltir(self):
        devir(self.ana, "kaydet", "--ajan", "codex", "--gorev", "kamera", "--alan", "addons/core/**")
        devir(self.ana, "birak", "--ajan", "codex")
        _, cikti = devir(self.yan, "kaydet", "--ajan", "claude", "--gorev", "ağ", "--alan", "addons/core/**")
        self.assertNotIn("ÇAKIŞMA", cikti)

    def test_gecersiz_ajan_adi_reddedilir(self):
        kod, _ = devir(self.ana, "kaydet", "--ajan", "../kotu", "--gorev", "x")
        self.assertNotEqual(0, kod)

    def test_git_deposu_disinda_hata_verir(self):
        bos = self.tmp / "bos"
        bos.mkdir()
        kod, cikti = devir(bos, "durum")
        self.assertNotEqual(0, kod)
        self.assertIn("git", cikti.lower())

    def test_dinamik_proje_belgeleri_ve_tekrar_kurulum(self):
        (self.ana / "api").mkdir()
        (self.ana / "api/package.json").write_text("{}")
        (self.ana / ".env").write_text("ornek")
        git(self.ana, "add", "api")
        kod, cikti = devir(self.ana, "kur", "--yerel")
        self.assertEqual(kod, 0, cikti)
        gunluk = self.ana / "PROJECT_LOG.md"
        mimari = self.ana / "PROJECT_ARCHITECTURE.md"
        self.assertIn("Node.js", mimari.read_text("utf-8"))
        self.assertIn("api/", gunluk.read_text("utf-8"))
        self.assertNotIn(".env", gunluk.read_text("utf-8"))
        self.assertIn("Activity Log", gunluk.read_text("utf-8"))
        self.assertIn("PROJECT_LOG.md", (self.ana / "AGENTS.md").read_text("utf-8"))
        for yol in (gunluk, mimari):
            git(self.ana, "check-ignore", yol.name)
            yol.write_bytes(b"notlar\r\n")
        self.assertEqual(devir(self.ana, "kur", "--yerel")[0], 0)
        for yol in (gunluk, mimari):
            self.assertEqual(yol.read_bytes(), b"notlar\r\n")
            git(self.ana, "check-ignore", yol.name)

    def test_kur_baska_projeye_arac_skill_ve_yonerge_yazar(self):
        hedef = self.tmp / "yeni"
        hedef.mkdir()
        git(hedef, "init", "-q")
        (hedef / "CLAUDE.md").write_text("# Proje\n\nEski içerik.\n", encoding="utf-8")
        kod, cikti = devir(self.ana, "kur", str(hedef))
        self.assertEqual(0, kod, cikti)
        self.assertTrue((hedef / "tools" / "devir" / "devir.py").exists())
        self.assertTrue((hedef / ".claude" / "skills" / "devir" / "SKILL.md").exists())
        self.assertTrue((hedef / ".agents" / "skills" / "devir" / "SKILL.md").exists())
        claude = (hedef / "CLAUDE.md").read_text("utf-8")
        self.assertIn("Eski içerik.", claude)
        self.assertIn("devir:basla", claude)
        self.assertTrue((hedef / "AGENTS.md").exists())
        self.assertNotIn("Timucin", (hedef / ".claude" / "skills" / "devir" / "SKILL.md").read_text("utf-8"))
        # İkinci kurulum bloğu çoğaltmaz
        devir(self.ana, "kur", str(hedef))
        self.assertEqual(1, (hedef / "CLAUDE.md").read_text("utf-8").count("devir:basla"))
        # Kurulan araç hedefte kendi başına çalışır
        r = subprocess.run([sys.executable, str(hedef / "tools" / "devir" / "devir.py"), "--kok", str(hedef), "durum"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(0, r.returncode, r.stdout + r.stderr)

    def test_kur_agents_md_aktaran_claude_mdye_blok_yazmaz(self):
        """CLAUDE.md '@AGENTS.md' ile ortak talimatları alıyorsa blok yalnızca AGENTS.md'de (Codex, Antigravity, Claude)."""
        hedef = self.tmp / "ortak-talimat"
        hedef.mkdir()
        git(hedef, "init", "-q")
        (hedef / "CLAUDE.md").write_text("# CLAUDE.md\n\n@AGENTS.md\n\nClaude'a özel not.\n", encoding="utf-8")
        kod, cikti = devir(self.ana, "kur", str(hedef))
        self.assertEqual(0, kod, cikti)
        self.assertIn("devir:basla", (hedef / "AGENTS.md").read_text("utf-8"))
        self.assertEqual("# CLAUDE.md\n\n@AGENTS.md\n\nClaude'a özel not.\n", (hedef / "CLAUDE.md").read_text("utf-8"))
        self.assertIn("Antigravity", (hedef / "AGENTS.md").read_text("utf-8"))

    def test_yerel_kur_ortak_yonergeyi_iki_kez_yuklemez(self):
        (self.ana / "CLAUDE.md").write_text("@./AGENTS.md\n", encoding="utf-8")
        git(self.ana, "add", "CLAUDE.md")
        git(self.ana, "commit", "-q", "-m", "ortak talimat")
        kod, cikti = devir(self.ana, "kur", "--yerel")
        self.assertEqual(0, kod, cikti)
        self.assertIn("devir:basla", (self.ana / "AGENTS.md").read_text("utf-8"))
        self.assertFalse((self.ana / "CLAUDE.local.md").exists())
        self.assertEqual("", self.durum(self.ana))

    def test_kur_aktarima_gecince_eski_claude_blogunu_cikarir(self):
        hedef = self.tmp / "gecis"
        hedef.mkdir()
        git(hedef, "init", "-q")
        devir(self.ana, "kur", str(hedef))
        self.assertIn("devir:basla", (hedef / "CLAUDE.md").read_text("utf-8"))
        with open(hedef / "CLAUDE.md", "a", encoding="utf-8") as f:
            f.write("\n@AGENTS.md\n")
        devir(self.ana, "kur", str(hedef))
        claude = (hedef / "CLAUDE.md").read_text("utf-8")
        self.assertNotIn("devir:basla", claude)
        self.assertIn("@AGENTS.md", claude)
        self.assertEqual(1, (hedef / "AGENTS.md").read_text("utf-8").count("devir:basla"))

    def paylasilan_depo(self):
        """Arkadaşlarla ortak depo: CLAUDE.md ve .gitignore commit'li, exclude'da kullanıcının kendi satırı var."""
        hedef = self.tmp / "ortak"
        hedef.mkdir()
        git(hedef, "init", "-q", "-b", "main")
        for k, v in (("user.email", "t@t"), ("user.name", "t"), ("core.autocrlf", "false")):
            git(hedef, "config", k, v)
        (hedef / "CLAUDE.md").write_text("# Ekip kuralları\n", encoding="utf-8")
        (hedef / ".gitignore").write_text("node_modules/\n.env\n", encoding="utf-8")
        git(hedef, "add", ".")
        git(hedef, "commit", "-q", "-m", "ilk")
        with open(hedef / ".git" / "info" / "exclude", "a", encoding="utf-8") as f:
            f.write("benim-notlarim.txt\n")
        return hedef

    def durum(self, hedef):
        r = subprocess.run(["git", "-C", str(hedef), "status", "--porcelain", "--untracked-files=all"],
                           capture_output=True, text=True, check=True)
        return r.stdout.strip()

    def test_yerel_kurulum_git_disi_kalir_paylasilan_dosyalara_dokunmaz(self):
        hedef = self.paylasilan_depo()
        kod, cikti = devir(self.ana, "kur", str(hedef), "--yerel")
        self.assertEqual(0, kod, cikti)
        self.assertEqual("", self.durum(hedef))  # push'lanacak bir şey yok
        self.assertEqual("# Ekip kuralları\n", (hedef / "CLAUDE.md").read_text("utf-8"))
        self.assertEqual("node_modules/\n.env\n", (hedef / ".gitignore").read_text("utf-8"))
        self.assertIn("devir:basla", (hedef / "CLAUDE.local.md").read_text("utf-8"))
        self.assertIn("devir:basla", (hedef / "AGENTS.md").read_text("utf-8"))  # izlenmiyordu
        self.assertTrue((hedef / "tools" / "devir" / "devir.py").is_file())
        dislama = (hedef / ".git" / "info" / "exclude").read_text("utf-8")
        self.assertIn("benim-notlarim.txt", dislama)  # önceki satırlar korunur
        self.assertIn("/tools/devir/", dislama)
        # tekrar kurulum bloğu çoğaltmaz
        devir(self.ana, "kur", str(hedef), "--yerel")
        dislama2 = (hedef / ".git" / "info" / "exclude").read_text("utf-8")
        self.assertEqual(dislama, dislama2)
        self.assertEqual(1, (hedef / "CLAUDE.local.md").read_text("utf-8").count("devir:basla"))
        self.assertEqual("", self.durum(hedef))

    def test_yerel_kurulum_paylasilan_dosyadaki_commitlenmemis_blogu_tasir(self):
        hedef = self.paylasilan_depo()
        devir(self.ana, "kur", str(hedef))  # önce eski (paylaşılan) kurulum
        self.assertIn("CLAUDE.md", self.durum(hedef))
        kod, cikti = devir(self.ana, "kur", str(hedef), "--yerel")
        self.assertEqual(0, kod, cikti)
        self.assertIn("çıkarıldı", cikti)
        self.assertEqual("# Ekip kuralları\n", (hedef / "CLAUDE.md").read_text("utf-8"))
        self.assertEqual("", self.durum(hedef))


class WslYoluTestleri(unittest.TestCase):
    """Windows git'in açtığı worktree'nin .git dosyası 'gitdir: C:/...' içerir; WSL git bunu çözemez."""

    def setUp(self):
        # Dosya yolundan yükle: depo kökünden çalışınca `import devir` aynı adlı klasörü bulur.
        import importlib.util
        spec = importlib.util.spec_from_file_location("devir_arac", ARAC)
        self.arac = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.arac)

    def test_windows_yolu_wsl_yoluna_cevrilir(self):
        self.assertEqual("/mnt/c/Users/x/proje/.git/worktrees/y", self.arac.wsl_yolu("C:/Users/x/proje/.git/worktrees/y"))
        self.assertEqual("/mnt/d/a b", self.arac.wsl_yolu("D:\\a b"))
        self.assertIsNone(self.arac.wsl_yolu("/home/x/proje"))
        self.assertIsNone(self.arac.wsl_yolu("../.git/worktrees/y"))

    def test_windows_yollu_worktree_git_ortami_bulunur(self):
        with tempfile.TemporaryDirectory() as tmp:
            kok = Path(tmp) / "yan"
            (kok / "alt").mkdir(parents=True)
            (kok / ".git").write_text("gitdir: C:/Users/x/proje/.git/worktrees/yan\n", encoding="utf-8")
            ortam = self.arac.git_ortami(kok / "alt", posix=True)
            self.assertEqual("/mnt/c/Users/x/proje/.git/worktrees/yan", ortam["GIT_DIR"])
            self.assertEqual(str(kok), ortam["GIT_WORK_TREE"])
            self.assertEqual({}, self.arac.git_ortami(kok / "alt", posix=False))


class GenelKurulumTestleri(unittest.TestCase):
    """yukle/kaldir: aracı kullanıcı klasörüne kurar, her yerden çalışan `devir` komutu oluşturur."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.genel = self.tmp / "genel"
        self.proje = self.tmp / "proje"
        self.proje.mkdir()
        git(self.proje, "init", "-q")

    def tearDown(self):
        self._tmp.cleanup()

    def baslatici(self):
        bin_ = self.genel / "bin"
        return bin_ / ("devir.cmd" if os.name == "nt" else "devir")

    def calistir(self, *args):
        r = subprocess.run([str(self.baslatici()), *args], capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def test_yukle_her_yerden_calisan_komut_olusturur(self):
        kod, cikti = devir(self.proje, "yukle", "--klasor", str(self.genel), "--path-ekleme")
        self.assertEqual(0, kod, cikti)
        self.assertTrue((self.genel / "devir.py").exists())
        self.assertTrue((self.genel / "SKILL.md").exists())
        self.assertTrue(self.baslatici().exists())
        kod, cikti = self.calistir("--kok", str(self.proje), "durum")
        self.assertEqual(0, kod, cikti)
        self.assertIn("Devir kaydı", cikti)

    @unittest.skipUnless(os.name == "nt", "Git Bash başlatıcısı yalnızca Windows'ta")
    def test_windowsta_git_bash_baslaticisi_da_yazilir(self):
        devir(self.proje, "yukle", "--klasor", str(self.genel), "--path-ekleme")
        betik = (self.genel / "bin" / "devir").read_text("utf-8")
        self.assertTrue(betik.startswith("#!/bin/sh"))
        self.assertIn("devir.py", betik)

    def test_genel_komutla_kur_bulundugu_depoya_kurar(self):
        devir(self.proje, "yukle", "--klasor", str(self.genel), "--path-ekleme")
        alt = self.proje / "alt" / "klasor"
        alt.mkdir(parents=True)
        kod, cikti = self.calistir("--kok", str(alt), "kur")
        self.assertEqual(0, kod, cikti)
        self.assertTrue((self.proje / "tools" / "devir" / "devir.py").exists())
        self.assertTrue((self.proje / ".claude" / "skills" / "devir" / "SKILL.md").exists())
        self.assertIn("devir:basla", (self.proje / "AGENTS.md").read_text("utf-8"))

    def test_yeniden_yukle_gunceller(self):
        devir(self.proje, "yukle", "--klasor", str(self.genel), "--path-ekleme")
        (self.genel / "devir.py").write_text("# eski", encoding="utf-8")
        kod, _ = devir(self.proje, "yukle", "--klasor", str(self.genel), "--path-ekleme")
        self.assertEqual(0, kod)
        self.assertIn("def main", (self.genel / "devir.py").read_text("utf-8"))

    def test_kaldir_yalnizca_kendi_dosyalarini_siler(self):
        devir(self.proje, "yukle", "--klasor", str(self.genel), "--path-ekleme")
        yabanci = self.genel / "benim-notum.txt"
        yabanci.write_text("dokunma", encoding="utf-8")
        kod, cikti = devir(self.proje, "kaldir", "--klasor", str(self.genel), "--path-ekleme")
        self.assertEqual(0, kod, cikti)
        self.assertFalse((self.genel / "devir.py").exists())
        self.assertFalse(self.baslatici().exists())
        self.assertTrue(yabanci.exists())

    def test_surum_yazilir(self):
        kod, cikti = devir(self.proje, "--surum")
        self.assertEqual(0, kod)
        self.assertRegex(cikti, r"devir \d+\.\d+\.\d+")


if __name__ == "__main__":
    unittest.main()
