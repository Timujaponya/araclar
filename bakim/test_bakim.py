"""bakim testleri: python -m unittest discover -s bakim"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

BURASI = Path(__file__).resolve().parent
sys.path.insert(0, str(BURASI))

import merkez as m  # noqa: E402


def calistir(*argv: str) -> tuple[int, str]:
    tampon = io.StringIO()
    with redirect_stdout(tampon):
        kod = m.main(list(argv))
    return kod, tampon.getvalue()


class GeciciAyar(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self._eski = {k: os.environ.get(k) for k in ("BAKIM_AYAR", "PANO_AYAR")}
        os.environ["BAKIM_AYAR"] = str(self.tmp / "ayar")
        os.environ["PANO_AYAR"] = str(self.tmp / "projeler.json")

    def tearDown(self):
        for k, v in self._eski.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self._tmp.cleanup()


class BoyutTestleri(GeciciAyar):
    def test_sabit_baglantilar(self):
        ic = self.tmp / "onbellek"
        ic.mkdir()
        (ic / "tek").write_bytes(b"x" * 100)
        (ic / "ic1").write_bytes(b"y" * 1000)
        os.link(ic / "ic1", ic / "ic2")  # iki bağlantı da içeride: bir kez sayılır
        (ic / "dis").write_bytes(b"z" * 10000)
        dis = self.tmp / "venv"
        dis.mkdir()
        os.link(ic / "dis", dis / "dis")  # dışarıda da bağlantısı var: silmek yer açmaz
        self.assertEqual(1100, m.boyut(ic))


class SecimTestleri(unittest.TestCase):
    def test_secim(self):
        self.assertEqual([0, 2], m.secimi_ayristir("1 3", 5))
        self.assertEqual([0, 1, 2], m.secimi_ayristir("h", 3))
        self.assertEqual([1, 2, 3], m.secimi_ayristir("2-4, 9", 5))
        self.assertEqual([], m.secimi_ayristir("", 5))

    def test_etkilesimsiz_sec_ve_onay_bir_sey_yapmaz(self):
        b = m.Baglam(etkilesimli=False)
        with redirect_stdout(io.StringIO()):
            self.assertEqual([], b.sec(["a", "b"]))
            self.assertFalse(b.onay("?"))
        b = m.Baglam(evet=True, etkilesimli=False)
        with redirect_stdout(io.StringIO()):
            self.assertEqual([0, 1], b.sec(["a", "b"]))
            self.assertTrue(b.onay("?"))

    def test_secenek(self):
        b = m.Baglam(args=["--gun", "7", "--proje=x"])
        self.assertEqual("7", b.secenek("gun"))
        self.assertEqual("x", b.secenek("proje"))
        self.assertEqual("v", b.secenek("yok", "v"))


ORNEK = '''
from merkez import Arac, Eylem
def d(b):
    print("{ad}-durum")
def t(b):
    print("{ad}-temizle")
ARAC = Arac(ad="{ad}", baslik="{ad} aracı", eylemler=[Eylem("durum", "", d, False), Eylem("temizle", "", t),
            Eylem("{ozel}", "", t)], sira={sira})
'''


class MerkezTestleri(GeciciAyar):
    def eklenti(self, klasor: Path, ad: str, ozel: str = "ozel", sira: int = 50) -> None:
        klasor.mkdir(parents=True, exist_ok=True)
        (klasor / f"{ad}.py").write_text(ORNEK.format(ad=ad, ozel=ozel, sira=sira), encoding="utf-8")

    def test_yerlesik_eklentiler_yuklenir(self):
        k = m.kesfet()
        self.assertEqual([], k.hatalar)
        self.assertTrue({"pano", "devir", "sistem", "kurulum"} <= set(k.araclar))

    def test_kesif_bozuk_eklenti_ve_ezme(self):
        a, b = self.tmp / "a", self.tmp / "b"
        self.eklenti(a, "bir", sira=2)
        self.eklenti(a, "iki", sira=1)
        (a / "bozuk.py").write_text("raise RuntimeError('bozuk')\n", encoding="utf-8")
        (a / "_yardimci.py").write_text("raise RuntimeError('yüklenmemeli')\n", encoding="utf-8")
        b.mkdir()
        (b / "bir.py").write_text(ORNEK.format(ad="bir", ozel="yeni", sira=3), encoding="utf-8")
        k = m.kesfet([a, b])
        self.assertEqual(["iki", "bir"], [x.ad for x in k.sirali()])
        self.assertIsNotNone(k.araclar["bir"].eylem("yeni"))  # sonraki klasör kazanır
        self.assertEqual(1, len(k.hatalar))
        self.assertIn("bozuk", k.hatalar[0])

    def test_yeni_kapat_ac_ve_eylem_yonlendirme(self):
        kod, cikti = calistir("yeni", "deneme")
        self.assertEqual(0, kod, cikti)
        dosya = self.tmp / "ayar" / "eklentiler" / "deneme.py"
        self.assertTrue(dosya.exists())
        kod, cikti = calistir("deneme", "durum")
        self.assertEqual(0, kod)
        self.assertIn("her şey yolunda", cikti)
        kod, cikti = calistir("deneme", "temizle")  # etkileşimsiz: seçim yapılmaz
        self.assertNotIn("silinecekti", cikti)
        kod, cikti = calistir("deneme", "temizle", "--evet")
        self.assertIn("silinecekti: örnek aday 2", cikti)

        self.eklenti(self.tmp / "ayar" / "eklentiler", "tekil", ozel="sadece-bende")
        kod, cikti = calistir("sadece-bende")
        self.assertEqual(0, kod)
        self.assertIn("tekil-temizle", cikti)

        kod, cikti = calistir("kapat", "tekil")
        self.assertEqual(0, kod)
        self.assertEqual(["tekil"], json.loads((self.tmp / "ayar" / "ayar.json").read_text("utf-8"))["kapali"])
        self.assertEqual(1, calistir("sadece-bende")[0])  # kapalı aracın eylemi yönlendirilmez
        self.assertIn("kapalı", calistir("liste")[1])
        calistir("ac", "tekil")
        self.assertEqual(0, calistir("sadece-bende")[0])

    def test_ortak_eylem_butun_araclarda(self):
        k = m.Kesif()
        klasor = self.tmp / "k"
        self.eklenti(klasor, "bir")
        self.eklenti(klasor, "iki")
        k = m.kesfet([klasor])
        tampon = io.StringIO()
        with redirect_stdout(tampon):
            m.hepsinde_calistir(k, "durum", m.Baglam(etkilesimli=False))
        self.assertIn("bir-durum", tampon.getvalue())
        self.assertIn("iki-durum", tampon.getvalue())

    def test_bilinmeyen(self):
        self.assertEqual(1, calistir("boyle-bir-sey-yok")[0])
        self.assertEqual(1, calistir("pano", "boyle-eylem-yok")[0])

    def test_eklenti_hatasi_merkezi_dusurmez(self):
        klasor = self.tmp / "k"
        klasor.mkdir()
        (klasor / "patlak.py").write_text(
            "from merkez import Arac, Eylem\n"
            "def p(b):\n    raise ValueError('patladı')\n"
            "ARAC = Arac(ad='patlak', baslik='', eylemler=[Eylem('durum', '', p)])\n", encoding="utf-8")
        k = m.kesfet([klasor])
        with redirect_stdout(io.StringIO()), redirect_stdout(io.StringIO()):
            import contextlib
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(1, m.eylem_calistir(k.araclar["patlak"], k.araclar["patlak"].eylemler[0],
                                                     m.Baglam(etkilesimli=False)))


def git(kok, *args):
    subprocess.run(["git", "-C", str(kok), *args], check=True, capture_output=True, text=True)


def depo_kur(kok: Path) -> None:
    kok.mkdir(parents=True)
    git(kok, "init", "-q", "-b", "main")
    git(kok, "config", "user.email", "t@t")
    git(kok, "config", "user.name", "t")
    (kok / "a.txt").write_text("a", encoding="utf-8")
    git(kok, "add", ".")
    git(kok, "commit", "-qm", "ilk")


class PanoEklentisiTestleri(GeciciAyar):
    def test_birlesmis_worktree_ve_dal_temizlenir(self):
        kok = self.tmp / "proje"
        depo_kur(kok)
        git(kok, "branch", "birlesmis")
        git(kok, "worktree", "add", "-q", str(self.tmp / "wt"), "-b", "wt-dal")
        git(kok, "branch", "kopuk-dal")
        git(kok, "worktree", "add", "-q", str(self.tmp / "kopuk"), "kopuk-dal")
        import shutil
        shutil.rmtree(self.tmp / "kopuk")
        Path(os.environ["PANO_AYAR"]).write_text(json.dumps(
            {"surum": 1, "projeler": [{"ad": "proje", "yol": str(kok).replace("\\", "/")}]}), encoding="utf-8")

        k = m.kesfet()
        pano = k.araclar["pano"]
        tampon = io.StringIO()
        with redirect_stdout(tampon):
            kod = m.eylem_calistir(pano, pano.eylem("temizle"), m.Baglam(evet=True, etkilesimli=False))
        self.assertEqual(0, kod, tampon.getvalue())
        self.assertFalse((self.tmp / "wt").exists())
        dallar = subprocess.run(["git", "-C", str(kok), "branch", "--format=%(refname:short)"],
                                capture_output=True, text=True).stdout.split()
        self.assertNotIn("birlesmis", dallar)
        self.assertNotIn("wt-dal", dallar)
        self.assertIn("budandı", tampon.getvalue())
        wt = subprocess.run(["git", "-C", str(kok), "worktree", "list"], capture_output=True, text=True).stdout
        self.assertNotIn("kopuk", wt)

    def test_degisiklikli_worktree_silinmez(self):
        kok = self.tmp / "proje"
        depo_kur(kok)
        git(kok, "worktree", "add", "-q", str(self.tmp / "wt"), "-b", "wt-dal")
        (self.tmp / "wt" / "yeni.txt").write_text("x", encoding="utf-8")
        Path(os.environ["PANO_AYAR"]).write_text(json.dumps(
            {"surum": 1, "projeler": [{"ad": "proje", "yol": str(kok).replace("\\", "/")}]}), encoding="utf-8")
        k = m.kesfet()
        pano = k.araclar["pano"]
        tampon = io.StringIO()
        with redirect_stdout(tampon):
            m.eylem_calistir(pano, pano.eylem("temizle"), m.Baglam(evet=True, etkilesimli=False))
        self.assertTrue((self.tmp / "wt" / "yeni.txt").exists())
        self.assertIn("atlanacak", tampon.getvalue())


class DevirEklentisiTestleri(GeciciAyar):
    def setUp(self):
        super().setUp()
        self.devir = m.kesfet().araclar["devir"]
        import importlib
        self.mod = sys.modules[next(n for n, v in sys.modules.items()
                                    if getattr(v, "ARAC", None) is self.devir)]
        self.kayit = self.tmp / "devir"
        (self.kayit / "kartlar").mkdir(parents=True)
        (self.kayit / "okundu").mkdir()
        importlib.invalidate_caches()

    def kart(self, ajan, durum, klasor, gun_once=0):
        z = (datetime.now(timezone.utc) - timedelta(days=gun_once)).isoformat(timespec="seconds")
        (self.kayit / "kartlar" / f"{ajan}.json").write_text(json.dumps(
            {"durum": durum, "klasor": str(klasor).replace("\\", "/"), "zaman": z, "alan": ["x/**"]}),
            encoding="utf-8")

    def test_kart_isleri(self):
        var = self.tmp
        yok = self.tmp / "silinmis"
        self.kart("aktifyok", "aktif", yok)
        self.kart("bittiyok", "bitti", yok)
        self.kart("bittieski", "bitti", var, gun_once=40)
        self.kart("bittiyeni", "bitti", var, gun_once=2)
        self.kart("aktifvar", "aktif", var, gun_once=90)
        isler = {i.ajan: i.tur for i in self.mod.kayit_isleri("p", self.kayit, 30)}
        self.assertEqual({"aktifyok": "bosta", "bittiyok": "arsivle", "bittieski": "arsivle"}, isler)

        for i in self.mod.kayit_isleri("p", self.kayit, 30):
            self.mod.uygula(i)
        kalan = sorted(p.stem for p in (self.kayit / "kartlar").glob("*.json"))
        self.assertEqual(["aktifvar", "aktifyok", "bittiyeni"], kalan)
        k = json.loads((self.kayit / "kartlar" / "aktifyok.json").read_text("utf-8"))
        self.assertEqual(("boşta", []), (k["durum"], k["alan"]))
        self.assertEqual(2, len(list((self.kayit / "arsiv").glob("kart-*.json"))))

    def test_eski_mesajlar_herkes_okuduysa_arsivlenir(self):
        eski = (datetime.now(timezone.utc) - timedelta(days=60)).isoformat(timespec="seconds")
        yeni = datetime.now(timezone.utc).isoformat(timespec="seconds")
        mesajlar = [{"kimden": "claude", "kime": "codex", "metin": str(i), "zaman": eski} for i in range(3)]
        mesajlar.append({"kimden": "codex", "kime": "claude", "metin": "son", "zaman": yeni})
        (self.kayit / "mesajlar.jsonl").write_text(
            "".join(json.dumps(x) + "\n" for x in mesajlar), encoding="utf-8")
        (self.kayit / "okundu" / "codex.txt").write_text("2", encoding="utf-8")  # 3. eski mesajı okumadı
        (self.kayit / "okundu" / "claude.txt").write_text("4", encoding="utf-8")
        isler = self.mod.kayit_isleri("p", self.kayit, 30)
        self.assertEqual([("mesaj", 2)], [(i.tur, i.adet) for i in isler])
        self.mod.uygula(isler[0])
        kalan = [json.loads(s)["metin"] for s in (self.kayit / "mesajlar.jsonl").read_text("utf-8").splitlines()]
        self.assertEqual(["2", "son"], kalan)
        self.assertEqual("0", (self.kayit / "okundu" / "codex.txt").read_text("utf-8"))
        self.assertEqual("2", (self.kayit / "okundu" / "claude.txt").read_text("utf-8"))
        self.assertEqual(2, len((self.kayit / "arsiv" / "mesajlar-arsiv.jsonl").read_text("utf-8").splitlines()))


class SistemEklentisiTestleri(GeciciAyar):
    def setUp(self):
        super().setUp()
        arac = m.kesfet().araclar["sistem"]
        self.mod = sys.modules[next(n for n, v in sys.modules.items() if getattr(v, "ARAC", None) is arac)]

    def test_path_ayristir(self):
        varlar = {"C:\\a", "C:\\b"}
        olu, tekrar, temiz = self.mod.path_ayristir("C:\\a;C:\\yok;C:\\A\\;;C:\\b", var_mi=lambda p: p.rstrip("\\") in
                                                     {"C:\\a", "C:\\A", "C:\\b"})
        self.assertEqual(["C:\\yok"], olu)
        self.assertEqual(["C:\\A\\"] if os.name == "nt" else [], tekrar)
        self.assertIn("C:\\b", temiz)
        del varlar

    def test_indirme_adaylari(self):
        d = self.tmp / "Downloads"
        d.mkdir()
        (d / "yarim.crdownload").write_bytes(b"x")
        (d / "arsiv.zip").write_bytes(b"x")
        (d / "arsiv").mkdir()
        (d / "tek.zip").write_bytes(b"x")
        eski = d / "foo-setup.exe"
        eski.write_bytes(b"x")
        os.utime(eski, (0, 0))
        (d / "yeni-setup.exe").write_bytes(b"x")
        turler = {a.yol.name: a.tur for a in self.mod.indirme_adaylari(d)}
        self.assertEqual({"yarim.crdownload": "yarım indirme", "arsiv.zip": "açılmış zip",
                          "foo-setup.exe": "eski yükleyici"}, turler)

    def test_baslangic_onay_degeri(self):
        self.assertTrue(self.mod.onay_acik_mi(None))
        self.assertTrue(self.mod.onay_acik_mi(bytes([2] + [0] * 11)))
        self.assertFalse(self.mod.onay_acik_mi(bytes([3] + [0] * 11)))


class GelistiriciEklentisiTestleri(GeciciAyar):
    def setUp(self):
        super().setUp()
        arac = m.kesfet().araclar["gelistirici"]
        self.mod = sys.modules[next(n for n, v in sys.modules.items() if getattr(v, "ARAC", None) is arac)]

    def dosya(self, yol: Path, icerik: str = "x") -> Path:
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(icerik, encoding="utf-8")
        return yol

    def test_proje_taramasi_kurallari(self):
        kok = self.tmp / "kok"
        unity = kok / "oyun"
        self.dosya(unity / "ProjectSettings" / "ProjectVersion.txt")
        self.dosya(unity / "Oyun.csproj")
        self.dosya(unity / "Library" / "a.bin", "x" * 100)
        self.dosya(unity / "obj" / "b.bin")
        node = kok / "web"
        self.dosya(node / "package.json", "{}")
        self.dosya(node / "node_modules" / "paket" / "package.json", "{}")  # içine inilmez
        self.dosya(node / "node_modules" / "paket" / "node_modules" / "x.js")
        isaretsiz = kok / "duz"
        self.dosya(isaretsiz / "build" / "c.bin")  # işaret dosyası yok: dokunulmaz
        self.dosya(kok / "godot" / "project.godot")  # .godot yok: aday değil

        sonuc = {a.ad.split(":")[0]: a for a in self.mod.projeleri_tara([kok])}
        self.assertEqual({"Unity · oyun", "Node · web"}, set(sonuc))
        self.assertEqual(["Library", "obj"], sorted(h.name for h in sonuc["Unity · oyun"].yollar))
        self.assertEqual(["node_modules"], [h.name for h in sonuc["Node · web"].yollar])

    def test_acik_program_adayi_engeller(self):
        kok = self.tmp / "kok"
        self.dosya(kok / "g" / "project.godot")
        self.dosya(kok / "g" / ".godot" / "x")
        unity = kok / "u"
        self.dosya(unity / "ProjectSettings" / "ProjectVersion.txt")
        self.dosya(unity / "Library" / "x")
        a = {x.ad.split(" ·")[0]: x for x in self.mod.projeleri_tara([kok], surecler={"godot_v4.7", "unity"})}
        self.assertIn("açık", a["Godot"].engel)
        self.assertEqual("", a["Unity"].engel)  # Unity açık ama bu proje değil (kilit dosyası yok)
        self.dosya(unity / "Temp" / "UnityLockfile")
        a = {x.ad.split(" ·")[0]: x for x in self.mod.projeleri_tara([kok], surecler={"unity"})}
        self.assertIn("açık", a["Unity"].engel)

    def test_uygula_salt_okunur_dosyalari_da_siler(self):
        hedef = self.tmp / "p" / "node_modules"
        f = self.dosya(hedef / "a" / "kilitli.js")
        os.chmod(f, 0o444)
        a = self.mod.Aday("proje", "deneme", [hedef], 1)
        with redirect_stdout(io.StringIO()):
            self.mod.uygula(a)
        self.assertFalse(hedef.exists())
        self.assertTrue((self.tmp / "p").exists())

    def test_gun_secenegi_yeni_projeleri_ayiklar(self):
        kok = self.tmp / "kok"
        self.dosya(kok / "eski" / "package.json", "{}")
        self.dosya(kok / "eski" / "node_modules" / "x")
        os.utime(kok / "eski" / "package.json", (0, 0))
        self.dosya(kok / "yeni" / "package.json", "{}")
        self.dosya(kok / "yeni" / "node_modules" / "x")
        b = m.Baglam(args=["--sadece", "proje", "--gun", "30", "--kok", str(kok)], etkilesimli=False)
        os.environ["PANO_AYAR"] = str(self.tmp / "yok.json")
        adlar = [a.ad for a in self.mod.adaylar(b) if str(kok) in a.not_]
        self.assertEqual(1, len(adlar))
        self.assertIn("eski", adlar[0])

    def test_izlenen_aktif_ve_haric_klasorler_korunur(self):
        kok = self.tmp / "kok"
        for ad in ("izlenen", "aktif", "bos"):
            self.dosya(kok / ad / "package.json", "{}")
            self.dosya(kok / ad / "node_modules" / "x.js")
        for ad in ("izlenen", "aktif"):
            for k in (["init", "-q"], ["add", "-f", "." if ad == "izlenen" else "package.json"],
                      ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "ilk"]):
                subprocess.run(["git", "-C", str(kok / ad), *k], check=True, capture_output=True)
        d = self.mod._devir()
        d.kart_yaz(d.kayit_klasoru(kok / "aktif"), "codex", {"durum": "aktif", "zaman": d.simdi(), "klasor": str(kok / "aktif")})
        a = {Path(x.not_).name: x for x in self.mod.projeleri_tara([kok])}
        self.assertIn("izlediği", a["izlenen"].engel)
        self.assertIn("codex", a["aktif"].engel)
        self.assertEqual("", a["bos"].engel)
        d.kart_yaz(d.kayit_klasoru(kok / "aktif"), "codex", {"durum": "aktif", "zaman": "2020-01-01T00:00:00+00:00", "klasor": str(kok / "aktif")})
        self.assertEqual("", self.mod.koruma(kok / "aktif" / "node_modules"))
        m.ayar_yaz({"gelistirici": {"haric": ["node_modules"]}})
        self.assertFalse(self.mod.projeleri_tara([kok]))

    def test_degisen_aday_silinmez_ve_yalniz_basarisizlar_yeniden_denenir(self):
        kok = self.tmp / "kok"
        for ad in ("a", "b"):
            self.dosya(kok / ad / "package.json", "{}")
            self.dosya(kok / ad / "node_modules" / "x.js")
        adaylar = self.mod.projeleri_tara([kok])
        self.dosya(kok / "b" / "node_modules" / "yeni.js")
        os.utime(kok / "b" / "node_modules", (1, 1))
        with self.assertRaises(RuntimeError):
            self.mod.uygula(next(a for a in adaylar if Path(a.not_).name == "b"))
        self.assertTrue((kok / "b" / "node_modules").exists())
        asil, sayac = self.mod.sil, []

        def sil(yol):
            sayac.append(yol.parent.name)
            if sayac == ["a"]:
                raise PermissionError("kilitli")
            asil(yol)
        b = m.Baglam(args=[], etkilesimli=True)
        b.sec = lambda ogeler, soru="": list(range(len(ogeler)))
        b.onay = lambda soru: True
        with patch.object(self.mod, "sil", sil), patch.object(self.mod, "adaylar", lambda b: sorted(self.mod.projeleri_tara([kok]), key=lambda a: a.not_)), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(0, self.mod.temizle(b))
        self.assertEqual(["a", "b", "a"], sayac)

    def test_maliyet_haric_alan_ve_yeniden_deneme(self):
        # Y74
        sirali = m.maliyet_sirala([{"ad": "node_modules", "boyut": 100}, {"ad": "cache", "boyut": 10}, {"ad": "dist", "boyut": 50}])
        self.assertEqual([x["ad"] for x in sirali], ["cache", "dist", "node_modules"])
        # Y76
        nedenler = m.haric_nedenleri(self.tmp, [".git", "src", "ozel"])
        self.assertIn("Git", nedenler[0]["neden"])
        self.assertIn("Kaynak", nedenler[1]["neden"])
        # Y79
        k = m.alan_karsilastir(1000, 800)
        self.assertEqual((k["fark"], k["oran"]), (-200, 80.0))
        # Y80
        denenen = []
        guncel = m.basarisizlari_yeniden_dene(
            [{"ad": "a", "basarili": True}, {"ad": "b", "basarili": False}],
            lambda x: (denenen.append(x["ad"]), True)[1],
        )
        self.assertEqual(denenen, ["b"])
        self.assertTrue(all(x["basarili"] for x in guncel))

        # Y75, Y77, Y78
        aktif_p = self.tmp / "calisan"
        aktif_p.mkdir()
        uygun, korunan = m.aktif_klasorleri_koru(
            [{"yol": str(aktif_p / "dist")}, {"yol": str(self.tmp / "baska" / "dist")}], [aktif_p])
        self.assertEqual(len(korunan), 1)
        self.assertEqual(len(uygun), 1)
        dosya = self.tmp / "temp.txt"
        dosya.write_text("merhaba", encoding="utf-8")
        st = dosya.stat()
        self.assertTrue(m.aday_dogrula(dosya, st.st_mtime, st.st_size)["gecerli"])
        self.assertFalse(m.aday_dogrula(dosya, st.st_mtime, st.st_size + 5)["gecerli"])
        cop = m.geri_donusume_tasi(dosya)
        self.assertFalse(dosya.exists())
        self.assertTrue(cop.exists())


if __name__ == "__main__":
    unittest.main()
